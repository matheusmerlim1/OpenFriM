"""Motor Code_Aster (EDF, licença GPL — https://code-aster.org): programa EXTERNO instalado pelo usuário, como o
OpenSees.

O OpenFriM só escreve os arquivos de entrada (malha .mail no formato ASTER, comandos .comm e o .export), chama o
`run_aster` e lê as tabelas que o .comm manda imprimir. Nada do Code_Aster vai junto com o programa.
Análises: "1a" MECA_STATIQUE; "2a" P-Δ como o solver interno ((KE + KG(N))·d = F iterado no .comm;
os esforços ganham KG·d em aster_leitura) — o STAT_NON_LINE GROT_GDEP divergia além da carga crítica e dava 11 %
na passarela (grandes deslocamentos); "flamb" CALC_MODES MODE_FLAMB (a rigidez
geométrica inclui os momentos → flambagem lateral com torção). Elemento POU_D_T se há área de cisalhamento, senão
POU_D_E.

Eixos locais: ORIENTATION VECT_Y = o y' do solver interno → IY/IZ e os esforços saem nos mesmos eixos. Os esforços do
Code_Aster são esforços INTERNOS (SIEF_ELNO: N VY VZ MT MFY MFZ, tração +); a força de extremidade sobre a barra é
−interno no nó i e +interno no nó j. Rótulas: nó duplicado + LIAISON_DDL (translações e rotações não liberadas iguais).
"""
from __future__ import annotations

import glob
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from .aster_leitura import DDL, _ligacoes, ler_tabela, nos_malha, resultados
from .modelo import Modelo, Resultados
from .motor_pynite import plano_xy
from .solver import eixos_locais

ANALISES = ("1a", "2a", "flamb")
FORCA = ("FX", "FY", "FZ", "MX", "MY", "MZ")
# NPREC=-1: sem o critério de pivô quase nulo do MUMPS, que barrava pórticos mal condicionados (piperack com
# rótulas; o solver interno resolve). Mecanismo de verdade continua parando: o MUMPS confere o resíduo (RESI_RELA).
SOLVEUR = "SOLVEUR=_F(METHODE='MUMPS', NPREC=-1)"
UNIDADES = {"desl": 31, "reac": 32, "esf": 33, "crit": 34, "modos": 35}
EXE: Path | None = Path(os.environ["CODE_ASTER_EXE"]) if os.environ.get("CODE_ASTER_EXE") else None
_LOCAL = os.environ.get("LOCALAPPDATA", "")
# pacote Windows (simulease/code-aster-windows.com): <raiz>/code_aster/v2025/17.4/bin/run_aster.bat — o instalador do
# OpenFriM extrai em %LOCALAPPDATA%/Programs/code_aster; o .msi deles instala em %LOCALAPPDATA%/code_aster
_PADROES = (os.path.join(_LOCAL, "Programs", "code_aster", "code_aster", "*", "*", "bin", "run_aster.bat"),
            os.path.join(_LOCAL, "code_aster", "*", "*", "bin", "run_aster.bat"),
            "C:/Program Files/code_aster/*/*/bin/run_aster.bat", "C:/code_aster/*/*/bin/run_aster.bat")


def _versao(p: str) -> tuple:
    """(17, 4) de .../17.4/bin/run_aster.bat — a mais nova ganha."""
    try:
        return tuple(int(x) for x in Path(p).parent.parent.name.split("."))
    except ValueError:
        return (0,)


_WHICH: dict = {}                  # (PATH, PATHEXT, pasta atual) → run_aster achado no PATH ou None (tempo r44)


def _no_path() -> str | None:
    """shutil.which dos três nomes (~11 ms: ~700 stat no PATH; cada janela nova perguntava). O PATH do processo não
    muda sozinho: a resposta fica guardada por (PATH, PATHEXT, pasta atual); achado que sumiu é procurado de novo."""
    chave = (os.environ.get("PATH", ""), os.environ.get("PATHEXT", ""), os.getcwd())
    p = _WHICH.get(chave, False)
    if p is False or (p and not os.path.exists(p)):
        p = _WHICH[chave] = next((q for q in map(shutil.which, ("run_aster", "run_aster.bat", "as_run")) if q), None)
    return p


def procurar() -> Path | None:
    """run_aster definido pelo usuário, no PATH ou nas pastas de instalação comuns (Windows)."""
    if EXE and Path(EXE).exists():
        return Path(EXE)
    p = _no_path()
    if p:
        return Path(p)
    for padrao in _PADROES:
        achados = glob.glob(padrao)
        if achados:
            return Path(max(achados, key=_versao))
    return None


def disponivel() -> bool:
    return procurar() is not None


def definir(caminho: str | Path):
    global EXE
    EXE = Path(caminho)


def _f(v: float) -> str:
    return repr(float(v))


def malha(mod: Modelo) -> str:
    """Arquivo .mail (formato ASTER): nós N<id>, elementos E<id>, grupo G<id> por barra, TOUS (nós)."""
    ligs = _ligacoes(mod)
    pos = {no.id: (no.x, no.y, no.z) for no in mod.nos}
    lin = ["TITRE", "OpenFriM", "FINSF", "COOR_3D"]
    lin += [f"N{no.id} {_f(no.x)} {_f(no.y)} {_f(no.z)}" for no in mod.nos]
    lin += [f"N{n} {' '.join(_f(c) for c in pos[o])}" for _, _, o, n, _, _ in ligs]
    lin.append("FINSF")
    lin.append("SEG2")
    lin += [f"E{b} N{i} N{j}" for b, (i, j) in nos_malha(mod).items()]
    lin.append("FINSF")
    for b in mod.barras:
        lin += ["GROUP_MA", f"G{b.id}", f"E{b.id}", "FINSF"]
    ligadas = {n for b in mod.barras for n in (b.ni, b.nj)}
    todos = [f"N{no.id}" for no in mod.nos if no.id in ligadas] + [f"N{n}" for _, _, _, n, _, _ in ligs]
    for n in todos:                       # o Code_Aster 17 não acha nó pelo nome: cada um vira um grupo
        lin += ["GROUP_NO", n, n, "FINSF"]
    lin += ["GROUP_NO", "TOUS"] + todos
    lin += ["FINSF", "FIN", ""]
    return "\n".join(lin)


AY_MIN = 1e-3                                  # coeficiente de cortante de seção sem área de cisalhamento (POU_D_T)


def _elemento(mod: Modelo) -> str:
    """POU_D_T (Timoshenko) quando alguma seção tem área de cisalhamento — o solver interno conta a deformação por
    cortante; sem ela, POU_D_E (Euler-Bernoulli)."""
    return "POU_D_T" if any(np.isfinite(s.Ayy) or np.isfinite(s.Azz) for s in mod.secoes) else "POU_D_E"


def _tupla(vals) -> str:
    return "(" + ", ".join(vals) + ("," if len(vals) == 1 else "") + ")"


def _vinculos_rotula(mod: Modelo, plano: bool) -> list[str]:
    linhas = []
    for b, _, o, n, rz, ry in _ligacoes(mod):
        a, c = mod.no(b.ni), mod.no(b.nj)
        R = eixos_locais(np.array([a.x, a.y, a.z]), np.array([c.x, c.y, c.z]), b.beta)
        for g in (0, 1) if plano else (0, 1, 2):
            linhas.append(f"_F(GROUP_NO=('N{o}', 'N{n}'), DDL=('{DDL[g]}', '{DDL[g]}'), "
                          "COEF_MULT=(1.0, -1.0), COEF_IMPO=0.0),")
        eixos = [] if plano else [R[0]]
        if not ry and not plano:
            eixos.append(R[1])
        if not rz:
            eixos.append(R[2])
        for e in eixos:
            ks = [k for k in range(3) if abs(e[k]) > 1e-12 and not (plano and k < 2)]
            if not ks:
                continue
            nos = ", ".join(f"'N{o}', 'N{n}'" for _ in ks)
            ddl = ", ".join(f"'{DDL[3 + k]}', '{DDL[3 + k]}'" for k in ks)
            coef = ", ".join(f"{_f(e[k])}, {_f(-e[k])}" for k in ks)
            linhas.append(f"_F(GROUP_NO=({nos}), DDL=({ddl}), COEF_MULT=({coef}), COEF_IMPO=0.0),")
    return linhas


def comandos(mod: Modelo, analise: str) -> str:
    """Arquivo .comm (Python do Code_Aster) para a análise."""
    if analise not in ANALISES:
        raise ValueError("o Code_Aster faz 1ª e 2ª ordem elástica e flambagem — a inelástica por fibras é do OpenSees")
    semirrigida = any(0 < k < np.inf for b in mod.barras for lg in (b.lig_i, b.lig_j) for k in (lg.kz, lg.ky))
    for falta, txt in ((getattr(mod, "vinculos", None), "vínculos entre nós"), (getattr(mod, "cascas", None), "cascas"),
                       (getattr(mod, "restricoes_lin", None), "diafragma / corpo rígido"),
                       (semirrigida, "ligações semirrígidas (mola na ponta da barra)")):
        if falta:
            sug = ("troque o motor para OpenSees (Analisar → Motor), que tem a mola" if "mola" in txt
                   else "use o solver interno ou o OpenSees")
            raise ValueError(f"a exportação para o Code_Aster ainda não leva {txt} — {sug}")
    plano = plano_xy(mod) and analise != "flamb"      # flambagem em todos os GDL, como o solver interno (eixo fraco)
    ligadas = {n for b in mod.barras for n in (b.ni, b.nj)}
    pdelta = analise == "2a"
    c = ["DEBUT(LANG='FR')", "MA = LIRE_MAILLAGE(FORMAT='ASTER', UNITE=20)",
         "MO = AFFE_MODELE(MAILLAGE=MA, AFFE=_F(TOUT='OUI', PHENOMENE='MECANIQUE', "
         f"MODELISATION='{_elemento(mod)}'))"]
    for m in mod.materiais:
        c.append(f"M{m.id} = DEFI_MATERIAU(ELAS=_F(E={_f(m.E)}, NU={_f(m.nu)}, RHO={_f(m.peso or 0.0)}))")
    afe = []
    for m in mod.materiais:
        gs = [f"'G{b.id}'" for b in mod.barras if b.material == m.id]
        if gs:
            afe.append(f"_F(GROUP_MA={_tupla(gs)}, MATER=M{m.id}),")
    c.append("CM = AFFE_MATERIAU(MAILLAGE=MA, AFFE=(" + "\n    ".join(afe) + "))")
    pou, ori = [], []
    cis = _elemento(mod) == "POU_D_T"              # POU_D_E não aceita AY/AZ (erro achado no pórtico, 14/dez)
    for b in mod.barras:
        s = mod.secoes[b.secao - 1]
        a, d = mod.no(b.ni), mod.no(b.nj)
        ey = eixos_locais(np.array([a.x, a.y, a.z]), np.array([d.x, d.y, d.z]), b.beta)[1]
        # AY/AZ = A / área de cisalhamento; sem área (Ayy = inf: trecho rígido, link) o Code_Aster recusa AY = 0
        # ("Mauvaise définition de 'AY'" — achado com link de comprimento, 16/dez): AY_MIN ≈ sem deformação por cortante
        cara, vale = ["A", "IY", "IZ", "JX"], [s.A, s.Iyy, s.Izz, s.J]
        if cis:
            cara += ["AY", "AZ"]
            vale += [s.A / x if np.isfinite(x) and x > 0 else AY_MIN for x in (s.Ayy, s.Azz)]
        pou.append(f"_F(GROUP_MA='G{b.id}', SECTION='GENERALE', CARA={_tupla([repr(x) for x in cara])}, "
                   f"VALE={_tupla([_f(v) for v in vale])}),")
        ori.append(f"_F(GROUP_MA='G{b.id}', CARA='VECT_Y', VALE=({_f(ey[0])}, {_f(ey[1])}, {_f(ey[2])})),")
    c.append("CE = AFFE_CARA_ELEM(MODELE=MO,\n  POUTRE=(" + "\n    ".join(pou) + "),\n  ORIENTATION=("
             + "\n    ".join(ori) + "))")
    imp = []
    extras = {n for _, _, _, n, _, _ in _ligacoes(mod)}
    for no in mod.nos:
        r = list(no.restricao)
        if plano:
            r[2] = r[3] = r[4] = True
        if no.id not in ligadas:
            continue                          # nó solto não tem GDL no Code_Aster (fica com deslocamento zero)
        vals = [f"{DDL[g]}={_f(no.recalque[g] if no.restricao[g] else 0.0)}" for g in range(6) if r[g]]
        if vals:
            imp.append(f"_F(GROUP_NO='N{no.id}', {', '.join(vals)}),")
    if plano:
        imp += [f"_F(GROUP_NO='N{n}', DZ=0.0, DRX=0.0, DRY=0.0)," for n in sorted(extras)]
    rot = _vinculos_rotula(mod, plano)
    c.append("BLOQ = AFFE_CHAR_MECA(MODELE=MO" + (",\n  DDL_IMPO=(" + "\n    ".join(imp) + ")" if imp else "")
             + (",\n  LIAISON_DDL=(" + "\n    ".join(rot) + ")" if rot else "") + ")")
    from . import carga_linear as CL                  # carga linear: a parte Δw vai nos nós (forças equivalentes)
    Feq = CL.nodais_equivalentes(mod)[0] if CL.tem(mod) else None
    cn = [no.carga if Feq is None else tuple((np.asarray(no.carga, float) + Feq[k]).tolist())
          for k, no in enumerate(mod.nos)]
    fn = [f"_F(GROUP_NO='N{no.id}', {', '.join(f'{FORCA[g]}={_f(v)}' for g, v in enumerate(c) if v)}),"
          for no, c in zip(mod.nos, cn) if any(c)]
    # FORCE_POUTRE: N/VY/VZ = eixos LOCAIS (FX/FY/FZ seriam globais — erro achado com a escada inclinada, 14/dez)
    fp = [f"_F(GROUP_MA='G{b.id}', TYPE_CHARGE='FORCE', "
          f"{', '.join(f'{k}={_f(v)}' for k, v in zip(('N', 'VY', 'VZ'), b.carga_unif) if v)}),"
          for b in mod.barras if any(b.carga_unif)]
    if fn or fp:
        c.append("CARGA = AFFE_CHAR_MECA(MODELE=MO" + (",\n  FORCE_NODALE=(" + "\n    ".join(fn) + ")" if fn else "")
                 + (",\n  FORCE_POUTRE=(" + "\n    ".join(fp) + ")" if fp else "") + ")")
    cargas = "(BLOQ, CARGA)" if fn or fp else "(BLOQ,)"
    exc = "EXCIT=(" + "".join(f"_F(CHARGE={x})," for x in cargas.strip("(,)").split(", ")) + ")"
    base = "MODELE=MO, CHAM_MATER=CM, CARA_ELEM=CE"
    c.append(f"RES = MECA_STATIQUE({base}, {exc}, {SOLVEUR})")
    if pdelta:  # 2ª ordem P-Δ como o solver interno: (KE + KG(N)) d = F, N da iteração anterior, até d parar de mudar
        c += [f"RIGEL = CALC_MATR_ELEM(OPTION='RIGI_MECA', {base}, CHARGE=BLOQ)", "NU = NUME_DDL(MATR_RIGI=RIGEL)",
              "KE = ASSE_MATRICE(MATR_ELEM=RIGEL, NUME_DDL=NU)",
              f"FV = ASSE_VECTEUR(VECT_ELEM=CALC_VECT_ELEM(OPTION='CHAR_MECA', CHARGE={cargas}, CARA_ELEM=CE,"
              " CHAM_MATER=CM), NUME_DDL=NU)", "U0 = None", "for _k in range(50):",
              "    SIG = CREA_CHAMP(TYPE_CHAM='ELGA_SIEF_R', OPERATION='EXTR', RESULTAT=RES, NOM_CHAM='SIEF_ELGA',"
              " NUME_ORDRE=1)",
              # só o N: a KG dos momentos (flambagem lateral com torção) não entra no P-Δ do interno/SAP2000
              "    SIGN = CREA_CHAMP(TYPE_CHAM='ELGA_SIEF_R', OPERATION='ASSE', MODELE=MO, PROL_ZERO='OUI',"
              " ASSE=_F(TOUT='OUI', CHAM_GD=SIG, NOM_CMP=('N',)))",
              "    KG = ASSE_MATRICE(MATR_ELEM=CALC_MATR_ELEM(OPTION='RIGI_GEOM', MODELE=MO, CARA_ELEM=CE,"
              " SIEF_ELGA=SIGN),"
              " NUME_DDL=NU)",
              "    KT = COMB_MATR_ASSE(COMB_R=(_F(MATR_ASSE=KE, COEF_R=1.0), _F(MATR_ASSE=KG, COEF_R=1.0)))",
              "    KT = FACTORISER(reuse=KT, MATR_ASSE=KT, METHODE='MUMPS', NPREC=-1)",
              "    U = RESOUDRE(MATR=KT, CHAM_NO=FV)",
              f"    RES = CREA_RESU(OPERATION='AFFE', TYPE_RESU='EVOL_ELAS', NOM_CHAM='DEPL', {exc},"
              " AFFE=_F(CHAM_GD=U, INST=0.0, MODELE=MO, CHAM_MATER=CM, CARA_ELEM=CE))",
              "    RES = CALC_CHAMP(reuse=RES, RESULTAT=RES, CONTRAINTE=('SIEF_ELGA',))",
              "    if U0 is not None and (U - U0).norm('NORM_INFINITY') <= 1e-8 * U.norm('NORM_INFINITY'):",
              "        break", "    U0 = U.copy()", "else:",
              "    print('OPENFRIM_PDELTA_' + 'NAO_CONVERGIU')"]   # em 2 pedaços: o .mess repete o .comm
    sel, campo = "NUME_ORDRE=1", "EFGE_ELNO"           # EFGE_ELNO: esforços da barra com a carga distribuída
    c += ["RES = CALC_CHAMP(reuse=RES, RESULTAT=RES, " + sel + ", CONTRAINTE=('" + campo + "',), FORCE=('REAC_NODA',))",
          f"TD = POST_RELEVE_T(ACTION=_F(INTITULE='DESL', OPERATION='EXTRACTION', RESULTAT=RES, {sel}, NOM_CHAM='DEPL',"
          " NOM_CMP=('DX', 'DY', 'DZ', 'DRX', 'DRY', 'DRZ'), GROUP_NO='TOUS'))",
          f"TR = POST_RELEVE_T(ACTION=_F(INTITULE='REAC', OPERATION='EXTRACTION', RESULTAT=RES, {sel},"
          " NOM_CHAM='REAC_NODA', NOM_CMP=('DX', 'DY', 'DZ', 'DRX', 'DRY', 'DRZ'), GROUP_NO='TOUS'))",
          # por elemento (MAILLE × NOEUD): o POST_RELEVE_T fazia a média das barras que chegam no nó
          f"TE = CREA_TABLE(RESU=_F(RESULTAT=RES, {sel}, NOM_CHAM='{campo}',"
          " NOM_CMP=('N', 'VY', 'VZ', 'MT', 'MFY', 'MFZ'), TOUT='OUI'))",
          f"IMPR_TABLE(TABLE=TD, UNITE={UNIDADES['desl']}, FORMAT='TABLEAU')",
          f"IMPR_TABLE(TABLE=TR, UNITE={UNIDADES['reac']}, FORMAT='TABLEAU')",
          f"IMPR_TABLE(TABLE=TE, UNITE={UNIDADES['esf']}, FORMAT='TABLEAU')"]
    if analise == "flamb":
        c += ["SIG = CREA_CHAMP(TYPE_CHAM='ELGA_SIEF_R', OPERATION='EXTR', RESULTAT=RES, NOM_CHAM='SIEF_ELGA',"
              " NUME_ORDRE=1)",
              f"RIGEL = CALC_MATR_ELEM(OPTION='RIGI_MECA', {base}, CHARGE=BLOQ)",
              "RIGGE = CALC_MATR_ELEM(OPTION='RIGI_GEOM', MODELE=MO, CARA_ELEM=CE, SIEF_ELGA=SIG)",
              "NU = NUME_DDL(MATR_RIGI=RIGEL)",
              "KE = ASSE_MATRICE(MATR_ELEM=RIGEL, NUME_DDL=NU)",
              "KG = ASSE_MATRICE(MATR_ELEM=RIGGE, NUME_DDL=NU)",
              "MOD = CALC_MODES(TYPE_RESU='MODE_FLAMB', MATR_RIGI=KE, MATR_RIGI_GEOM=KG, OPTION='PLUS_PETITE',"
              # DIM_SOUS_ESPACE=80: com o padrão não convergia
              " CALC_CHAR_CRIT=_F(NMAX_CHAR_CRIT=5), SOLVEUR_MODAL=_F(DIM_SOUS_ESPACE=80),"
              # NPREC=14: com o 8 padrão as diagonais esbeltas do piperack (K mal condicionada, não singular) davam
              # ALGELINE3_81; o -1 da estática não é aceito aqui (o MUMPS conta os modos) — 14/dez
              " VERI_MODE=_F(STOP_ERREUR='NON'), SOLVEUR=_F(METHODE='MUMPS', NPREC=14))",
              "TC = RECU_TABLE(CO=MOD, NOM_PARA='CHAR_CRIT')",
              "TM = POST_RELEVE_T(ACTION=_F(INTITULE='MODO', OPERATION='EXTRACTION', RESULTAT=MOD, TOUT_ORDRE='OUI',"
              " NOM_CHAM='DEPL', NOM_CMP=('DX', 'DY', 'DZ', 'DRX', 'DRY', 'DRZ'), GROUP_NO='TOUS'))",
              f"IMPR_TABLE(TABLE=TC, UNITE={UNIDADES['crit']}, FORMAT='TABLEAU')",
              f"IMPR_TABLE(TABLE=TM, UNITE={UNIDADES['modos']}, FORMAT='TABLEAU')"]
    c += ["FIN()", ""]
    return "\n".join(c)


def export(pasta: Path, analise: str) -> str:
    """Arquivo .export do run_aster (caminhos absolutos; a pasta não pode ter espaço — ver rodar())."""
    p = lambda n: str(pasta / n).replace("\\", "/")      # noqa: E731
    lin = ["P actions make_etude", "P mode interactif", "P ncpus 1", "P mpi_nbcpu 1", "P memory_limit 2048",
           "P time_limit 3600",
           f"F comm {p('calculo.comm')} D 1", f"F mail {p('calculo.mail')} D 20",
           f"F mess {p('calculo.mess')} R 6", f"F resu {p('calculo.resu')} R 8"]
    for k, u in UNIDADES.items():
        if analise == "flamb" or k not in ("crit", "modos"):
            lin.append(f"F libr {p(k + '.txt')} R {u}")
    return "\n".join(lin) + "\n"


def _erro(log: str) -> str:
    """O quadro <EXCEPTION>/<F> do .mess (o fim do log é só o rodapé do run_aster)."""
    linhas, ini = log.splitlines(), ("rigidez singular ou mal condicionada (mecanismo?) — confira vínculos e "
                                     "contraventamentos, ou use o solver interno\n" if "ALGELINE3_81" in log else "")
    for k, ln in enumerate(linhas):
        if "<EXCEPTION>" in ln or "<F>" in ln or "<S>" in ln:
            return ini + "\n".join(x for x in (y.strip(" ║╔╗╚╝═") for y in linhas[k:k + 25]) if x)[:1500]
    return ini + log[-1500:]


def rodar(mod: Modelo, analise: str, pasta: Path | None = None, timeout: float = 3600) -> tuple[list[Resultados], str]:
    """Escreve os arquivos, roda o run_aster e lê os resultados → ([Resultados], log). A pasta de cálculo é
    temporária e sem espaço no caminho (o .export separa por espaço); `pasta` recebe uma cópia dos arquivos."""
    exe = procurar()
    if exe is None:
        raise RuntimeError("Code_Aster não encontrado — instale (https://code-aster.org) e indique o run_aster em "
                           "⚙ › Code_Aster…, ou defina a variável CODE_ASTER_EXE")
    trab = Path(tempfile.mkdtemp(prefix="ofm_aster_"))
    try:
        (trab / "calculo.mail").write_text(malha(mod), encoding="utf-8")
        (trab / "calculo.comm").write_text(comandos(mod, analise), encoding="utf-8")
        (trab / "calculo.export").write_text(export(trab, analise), encoding="utf-8")
        from nucleo.blas_threads import ambiente_filho       # sem o limite de threads do OpenBLAS do OpenFriM
        p = subprocess.run([str(exe), str(trab / "calculo.export")], cwd=trab, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout,       # run_aster faz chcp 65001
                           env=ambiente_filho())
        mess = trab / "calculo.mess"
        log = (mess.read_text(encoding="utf-8", errors="replace") if mess.exists() else "") + p.stdout + p.stderr
        if pasta:
            pasta.mkdir(parents=True, exist_ok=True)
            for arq in trab.iterdir():
                shutil.copy2(arq, pasta / arq.name)
        txt = {k: (trab / f"{k}.txt").read_text(encoding="utf-8", errors="replace")
               for k in UNIDADES if (trab / f"{k}.txt").exists()}
        faltam = [k for k in UNIDADES if (analise == "flamb" or k not in ("crit", "modos")) and k not in txt]
        if "OPENFRIM_PDELTA_NAO_CONVERGIU" in log:
            raise RuntimeError("Code_Aster: a 2ª ordem (P-Δ) não convergiu em 50 iterações")
        if faltam or not ler_tabela(txt["desl"]):
            raise RuntimeError(f"Code_Aster não gravou resultados:\n{_erro(log)}")
        res = [resultados(mod, analise, txt)]
        from . import carga_linear as CL
        if CL.tem(mod):                                # esforços de ponta + engaste da parte Δw
            CL.corrigir_esforcos(res, CL.nodais_equivalentes(mod)[1])
        return res, log
    finally:
        shutil.rmtree(trab, ignore_errors=True)
