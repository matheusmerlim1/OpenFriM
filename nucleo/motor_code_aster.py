"""Motor Code_Aster (EDF, licença GPL — https://code-aster.org): programa EXTERNO instalado pelo usuário, como o OpenSees.

O OpenFriM só escreve os arquivos de entrada (malha .mail no formato ASTER, comandos .comm e o .export), chama o
`run_aster` e lê as tabelas que o .comm manda imprimir. Nada do Code_Aster vai junto com o programa.

Análises: "1a" MECA_STATIQUE (POU_D_E, Euler-Bernoulli como o solver interno); "2a" STAT_NON_LINE com POU_D_T_GD e
DEFORMATION='GROT_GDEP' (grandes deslocamentos, 10 incrementos); "flamb" CALC_MODES TYPE_RESU='MODE_FLAMB' com a
rigidez geométrica dos esforços da 1ª ordem.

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

from .modelo import Modelo, Resultados
from .motor_pynite import plano_xy
from .solver import eixos_locais

ANALISES = ("1a", "2a", "flamb")
TIPO = {"1a": "1a-elastica", "2a": "2a-elastica", "flamb": "flambagem-elastica"}
DDL = ("DX", "DY", "DZ", "DRX", "DRY", "DRZ")
FORCA = ("FX", "FY", "FZ", "MX", "MY", "MZ")
ESF = ("N", "VY", "VZ", "MT", "MFY", "MFZ")
UNIDADES = {"desl": 31, "reac": 32, "esf": 33, "crit": 34, "modos": 35}
EXE: Path | None = Path(os.environ["CODE_ASTER_EXE"]) if os.environ.get("CODE_ASTER_EXE") else None
_PADROES = ("C:/Program Files/*aster*/**/run_aster*.bat", "C:/Program Files/*salome*meca*/**/run_aster*.bat",
            "C:/*salome*meca*/**/run_aster*.bat", "C:/*code*aster*/**/run_aster*.bat",
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "*aster*", "**", "run_aster*.bat"))


def procurar() -> Path | None:
    """run_aster definido pelo usuário, no PATH ou nas pastas de instalação comuns (Windows)."""
    if EXE and Path(EXE).exists():
        return Path(EXE)
    for nome in ("run_aster", "run_aster.bat", "as_run"):
        p = shutil.which(nome)
        if p:
            return Path(p)
    for padrao in _PADROES:
        achados = glob.glob(padrao, recursive=True)
        if achados:
            return Path(sorted(achados)[-1])
    return None


def disponivel() -> bool:
    return procurar() is not None


def definir(caminho: str | Path):
    global EXE
    EXE = Path(caminho)


def _f(v: float) -> str:
    return repr(float(v))


def _ligacoes(mod: Modelo):
    """[(barra, ponta 'i'/'j', nó original, nó novo, kz liberado, ky liberado)] — nós novos numerados após os da malha."""
    novo = len(mod.nos)
    out = []
    for b in mod.barras:
        for ponta, lig, no in (("i", b.lig_i, b.ni), ("j", b.lig_j, b.nj)):
            rz, ry = lig.kz == 0, lig.ky == 0
            if rz or ry:
                novo += 1
                out.append((b, ponta, no, novo, rz, ry))
    return out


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
    lin += ["GROUP_NO", "TOUS"] + [f"N{no.id}" for no in mod.nos] + [f"N{n}" for _, _, _, n, _, _ in ligs]
    lin += ["FINSF", "FIN", ""]
    return "\n".join(lin)


def nos_malha(mod: Modelo) -> dict[int, tuple[int, int]]:
    """{barra: (nó i, nó j) na malha do Code_Aster} — com rótula a ponta usa o nó duplicado."""
    troca = {(b.id, p): n for b, p, _, n, _, _ in _ligacoes(mod)}
    return {b.id: (troca.get((b.id, "i"), b.ni), troca.get((b.id, "j"), b.nj)) for b in mod.barras}


def _tupla(vals) -> str:
    return "(" + ", ".join(vals) + ("," if len(vals) == 1 else "") + ")"


def _vinculos_rotula(mod: Modelo, plano: bool) -> list[str]:
    linhas = []
    for b, _, o, n, rz, ry in _ligacoes(mod):
        a, c = mod.no(b.ni), mod.no(b.nj)
        R = eixos_locais(np.array([a.x, a.y, a.z]), np.array([c.x, c.y, c.z]), b.beta)
        for g in (0, 1) if plano else (0, 1, 2):
            linhas.append(f"_F(GROUP_NO=('N{o}', 'N{n}'), DDL=('{DDL[g]}', '{DDL[g]}'), COEF_MULT=(1.0, -1.0), COEF_IMPO=0.0),")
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
    for falta, txt in ((getattr(mod, "vinculos", None), "vínculos entre nós"), (getattr(mod, "cascas", None), "cascas"),
                       (getattr(mod, "restricoes_lin", None), "diafragma / corpo rígido")):
        if falta:
            raise ValueError(f"a exportação para o Code_Aster ainda não leva {txt} — use o solver interno ou o OpenSees")
    plano = plano_xy(mod)
    ligadas = {n for b in mod.barras for n in (b.ni, b.nj)}
    gd = analise == "2a"
    c = ["DEBUT(LANG='FR')", "MA = LIRE_MAILLAGE(FORMAT='ASTER', UNITE=20)",
         f"MO = AFFE_MODELE(MAILLAGE=MA, AFFE=_F(TOUT='OUI', PHENOMENE='MECANIQUE', "
         f"MODELISATION='{'POU_D_T_GD' if gd else 'POU_D_E'}'))"]
    for m in mod.materiais:
        c.append(f"M{m.id} = DEFI_MATERIAU(ELAS=_F(E={_f(m.E)}, NU={_f(m.nu)}, RHO={_f(m.peso or 0.0)}))")
    afe = []
    for m in mod.materiais:
        gs = [f"'G{b.id}'" for b in mod.barras if b.material == m.id]
        if gs:
            afe.append(f"_F(GROUP_MA={_tupla(gs)}, MATER=M{m.id}),")
    c.append("CM = AFFE_MATERIAU(MAILLAGE=MA, AFFE=(" + "\n    ".join(afe) + "))")
    pou, ori = [], []
    for b in mod.barras:
        s = mod.secoes[b.secao - 1]
        a, d = mod.no(b.ni), mod.no(b.nj)
        ey = eixos_locais(np.array([a.x, a.y, a.z]), np.array([d.x, d.y, d.z]), b.beta)[1]
        pou.append(f"_F(GROUP_MA='G{b.id}', SECTION='GENERALE', CARA=('A', 'IY', 'IZ', 'JX'), "
                   f"VALE=({_f(s.A)}, {_f(s.Iyy)}, {_f(s.Izz)}, {_f(s.J)})),")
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
            r = [True] * 6
        vals = [f"{DDL[g]}={_f(no.recalque[g] if no.restricao[g] else 0.0)}" for g in range(6) if r[g]]
        if vals:
            imp.append(f"_F(GROUP_NO='N{no.id}', {', '.join(vals)}),")
    if plano:
        imp += [f"_F(GROUP_NO='N{n}', DZ=0.0, DRX=0.0, DRY=0.0)," for n in sorted(extras)]
    rot = _vinculos_rotula(mod, plano)
    c.append("BLOQ = AFFE_CHAR_MECA(MODELE=MO" + (",\n  DDL_IMPO=(" + "\n    ".join(imp) + ")" if imp else "")
             + (",\n  LIAISON_DDL=(" + "\n    ".join(rot) + ")" if rot else "") + ")")
    fn = [f"_F(GROUP_NO='N{no.id}', {', '.join(f'{FORCA[g]}={_f(v)}' for g, v in enumerate(no.carga) if v)}),"
          for no in mod.nos if any(no.carga)]
    fp = [f"_F(GROUP_MA='G{b.id}', TYPE_CHARGE='FORCE', "
          f"{', '.join(f'{k}={_f(v)}' for k, v in zip(('FX', 'FY', 'FZ'), b.carga_unif) if v)}),"
          for b in mod.barras if any(b.carga_unif)]
    if fn or fp:
        c.append("CARGA = AFFE_CHAR_MECA(MODELE=MO" + (",\n  FORCE_NODALE=(" + "\n    ".join(fn) + ")" if fn else "")
                 + (",\n  FORCE_POUTRE=(" + "\n    ".join(fp) + ")" if fp else "") + ")")
        exc = "EXCIT=(_F(CHARGE=BLOQ), _F(CHARGE=CARGA, FONC_MULT=RAMPA))" if gd else \
              "EXCIT=(_F(CHARGE=BLOQ), _F(CHARGE=CARGA))"
    else:
        exc = "EXCIT=(_F(CHARGE=BLOQ),)"
    base = "MODELE=MO, CHAM_MATER=CM, CARA_ELEM=CE"
    if gd:
        c += ["RAMPA = DEFI_FONCTION(NOM_PARA='INST', VALE=(0.0, 0.0, 1.0, 1.0))",
              "LINST = DEFI_LIST_REEL(DEBUT=0.0, INTERVALLE=_F(JUSQU_A=1.0, NOMBRE=10))",
              f"RES = STAT_NON_LINE({base}, {exc}, COMPORTEMENT=_F(RELATION='ELAS', DEFORMATION='GROT_GDEP'),"
              " INCREMENT=_F(LIST_INST=LINST), NEWTON=_F(REAC_ITER=1), CONVERGENCE=_F(ITER_GLOB_MAXI=30))"]
        sel, campo = "INST=1.0", "SIEF_ELNO"
    else:
        c.append(f"RES = MECA_STATIQUE({base}, {exc})")
        sel, campo = "NUME_ORDRE=1", "EFGE_ELNO"       # EFGE_ELNO: esforços da barra com a carga distribuída
    c += ["RES = CALC_CHAMP(reuse=RES, RESULTAT=RES, " + sel + ", CONTRAINTE=('" + campo + "',), FORCE=('REAC_NODA',))",
          f"TD = POST_RELEVE_T(ACTION=_F(INTITULE='DESL', OPERATION='EXTRACTION', RESULTAT=RES, {sel}, NOM_CHAM='DEPL',"
          " NOM_CMP=('DX', 'DY', 'DZ', 'DRX', 'DRY', 'DRZ'), GROUP_NO='TOUS'))",
          f"TR = POST_RELEVE_T(ACTION=_F(INTITULE='REAC', OPERATION='EXTRACTION', RESULTAT=RES, {sel},"
          " NOM_CHAM='REAC_NODA', NOM_CMP=('DX', 'DY', 'DZ', 'DRX', 'DRY', 'DRZ'), GROUP_NO='TOUS'))",
          f"TE = POST_RELEVE_T(ACTION=_F(INTITULE='ESF', OPERATION='EXTRACTION', RESULTAT=RES, {sel},"
          f" NOM_CHAM='{campo}', NOM_CMP=('N', 'VY', 'VZ', 'MT', 'MFY', 'MFZ'), TOUT='OUI'))",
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
              " CALC_CHAR_CRIT=_F(NMAX_CHAR_CRIT=5))",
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


# ---------------------------------------------------------------- leitura das tabelas
def ler_tabela(texto: str) -> list[dict]:
    """IMPR_TABLE FORMAT='TABLEAU': linhas '#' = título; 1ª linha útil = nomes das colunas; '-' = vazio."""
    linhas = [ln for ln in texto.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    if not linhas:
        return []
    cab = linhas[0].split()
    out = []
    for ln in linhas[1:]:
        v = ln.split()
        if len(v) != len(cab) or v == cab:
            continue
        out.append({k: _valor(x) for k, x in zip(cab, v)})
    return out


def _valor(x: str):
    if x == "-":
        return None
    try:
        return float(x.replace("D", "E"))
    except ValueError:
        return x


def _no(v) -> int:
    """'N12' (nome da malha) ou 12 (número, versões que não guardam nomes) → nº do nó."""
    return int(str(v).lstrip("Nn").split(".")[0])


def resultados(mod: Modelo, analise: str, txt: dict[str, str]) -> Resultados:
    n = len(mod.nos)
    d, R = np.zeros((n, 6)), np.zeros((n, 6))
    for lin in ler_tabela(txt["desl"]):
        i = _no(lin["NOEUD"])
        if i <= n:
            d[i - 1] = [lin.get(k) or 0.0 for k in DDL]
    for lin in ler_tabela(txt["reac"]):
        i = _no(lin["NOEUD"])
        if i <= n and any(mod.nos[i - 1].restricao):
            R[i - 1] = [lin.get(k) or 0.0 for k in DDL]
    esf = np.zeros((len(mod.barras), 12))
    idx = {b.id: e for e, b in enumerate(mod.barras)}
    pontas = nos_malha(mod)
    for lin in ler_tabela(txt["esf"]):
        e = idx.get(_no(str(lin["MAILLE"]).lstrip("Ee")))
        if e is None:
            continue
        ponta = 0 if _no(lin["NOEUD"]) == pontas[mod.barras[e].id][0] else 1
        sinal = -1.0 if ponta == 0 else 1.0
        esf[e, 6 * ponta:6 * ponta + 6] = [sinal * (lin.get(k) or 0.0) for k in ESF]
    r = Resultados(tipo=TIPO[analise], fator_carga=1.0, desloc=d, reacoes=R, esforcos=esf)
    if analise == "flamb":
        r.modos = _modos(mod, txt)
        if not r.modos:
            raise RuntimeError("Code_Aster: nenhum modo de flambagem com fator positivo")
        r.fator_carga = r.modos[0][0]
    return r


def _modos(mod: Modelo, txt: dict) -> list[tuple[float, np.ndarray]]:
    """CHAR_CRIT do Code_Aster resolve (K + λ·KG)φ = 0 → fator de carga crítica = −CHAR_CRIT; só os positivos."""
    crit = [lin["CHAR_CRIT"] for lin in ler_tabela(txt["crit"]) if isinstance(lin.get("CHAR_CRIT"), float)]
    formas: dict[int, np.ndarray] = {}
    n = len(mod.nos)
    for lin in ler_tabela(txt["modos"]):
        k = int(lin["NUME_ORDRE"])
        i = _no(lin["NOEUD"])
        if i <= n:
            formas.setdefault(k, np.zeros((n, 6)))[i - 1] = [lin.get(c) or 0.0 for c in DDL]
    modos = []
    for k, cc in enumerate(crit, 1):
        lam = -cc
        if lam > 0 and k in formas:
            f = formas[k]
            modos.append((float(lam), f / (np.abs(f[:, :3]).max() or 1.0)))
    return sorted(modos, key=lambda m: m[0])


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
        p = subprocess.run([str(exe), str(trab / "calculo.export")], cwd=trab, capture_output=True, text=True,
                           timeout=timeout)
        mess = trab / "calculo.mess"
        log = (mess.read_text(encoding="utf-8", errors="replace") if mess.exists() else "") + p.stdout + p.stderr
        if pasta:
            pasta.mkdir(parents=True, exist_ok=True)
            for arq in trab.iterdir():
                shutil.copy2(arq, pasta / arq.name)
        txt = {k: (trab / f"{k}.txt").read_text(encoding="utf-8", errors="replace")
               for k in UNIDADES if (trab / f"{k}.txt").exists()}
        if "desl" not in txt or not ler_tabela(txt["desl"]):
            raise RuntimeError(f"Code_Aster não gravou resultados:\n{log[-2000:]}")
        return [resultados(mod, analise, txt)], log
    finally:
        shutil.rmtree(trab, ignore_errors=True)
