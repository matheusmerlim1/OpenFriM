"""Exportação para o SAP2000 (.$2k): seções, áreas, links e tabelas."""
from __future__ import annotations
from nucleo.sap import convencao_insercao as CI
import os
from functools import lru_cache
from pathlib import Path
import numpy as np
from nucleo.conversor_sap import MODS, ModeloSAP
from nucleo.sap.constantes import MODS_BARRA_SAP
from nucleo.edicao.constantes import FORMAS, GEOMETRIA, REL_I, REL_J
from nucleo.edicao.secoes import catalogo, secao_parametrica
from nucleo.edicao.nos_barras import direcao_nome
from nucleo.edicao.links_cargas import tipo_padrao
from nucleo import carga_grupos_s2k as _GC                     # grupos de carga/fixação e cor do padrão (23/dez)
from nucleo.edicao.exportar_sap_tabelas import (  # reexportados (rodada 9)
    _dir_area, _linha, _v, tabelas_area, tabelas_link)

REEXPORTADOS = (_dir_area, _v)      # nomes de antes da rodada 9 (exportar_rapido, testes): usados por fora daqui


@lru_cache(maxsize=1)
def biblioteca_sap() -> dict:
    """Perfis da biblioteca AISC16M do SAP2000 instalado: nome → arquivo (vazio se o SAP2000 não estiver aqui)."""
    from nucleo.sap_api import pasta_sap
    d = pasta_sap()
    if not d:
        return {}
    arq = Path(d) / "Property Libraries" / "Sections" / "AISC16M.xml"
    if not arq.exists():
        return {}
    import re
    txt = arq.read_text(encoding="utf-8", errors="replace")
    return {n: str(arq) for n in re.findall(r"<LABEL>([^<]+)</LABEL>", txt)}


def secao_para_sap(nm: str, s: dict) -> dict:
    """Linha da seção como o SAP2000 deve recebê-la. O SAP2000 RECALCULA as propriedades de I/U/tubo pelas dimensões
    (sem raio de concordância), então: perfil AISC da biblioteca → FromFile (propriedades da AISC16M); demais
    perfis de catálogo → dimensões + modificadores de propriedade (AMod, I2Mod, I3Mod, JMod, WMod) que levam a
    análise do SAP2000 às propriedades tabeladas."""
    s = dict(s)
    for k in GEOMETRIA:                              # geometria do perfil (editado / lido do SOLIDWORKS): só do
        s.pop(k, None)                               # programa (vista 3D, edição, encaixe)
    base = s.pop("Perfil", nm)                       # W250X32.7-A572Gr50 → perfil W250X32.7 (não vai para o arquivo)
    if s.get("Shape") == "Double Angle" and s.get("t2") and "SngAngWid" not in s:
        # o SAP2000 26 lê a largura da 2L pela de UMA cantoneira (SngAngWid); sem ela, t2 = dis (8 mm): área pela
        # metade e I22 ÷ 29 no SAP2000 (treliça de 2L 52 % mais flexível, λ ÷ 3, razão × 8; erros-8, 25/dez)
        s["SngAngWid"] = (float(s["t2"]) - float(s.get("dis", 0.0) or 0.0)) / 2
    if _sim_txt(s.get("FromFile")):
        return s
    if s.get("Shape") == "Pipe" and 2 * float(s.get("tw") or 0) >= float(s.get("t3") or 0) > 0:
        # barra redonda MACIÇA (degrau de marinheiro, cabo, linga): o SAP2000 recusa Pipe com t3 ≤ 2·tw ("record
        # skipped") e as barras caíam na seção padrão dele — vai como Circle (t3 = Ø); os modificadores levam o
        # círculo do SAP2000 (AS = 0,9·A) às propriedades do programa (erros-10)
        s["Shape"] = "Circle"
        s.pop("tw", None)
    if da_biblioteca(base, s):
        lib = biblioteca_sap()
        s.update(FromFile=True, SectInFile=base, FileName=lib.get(base, "AISC16M.xml"))
        return s
    if s.get("Shape") == "Channel":                  # U fora da biblioteca: pelas dimensões, como ao ler (erros-10)
        from nucleo.sap.props_sap import u_pelas_dimensoes
        s = u_pelas_dimensoes(s, base)
    from nucleo.sap.props_sap import modificadores, props_sap      # tubo, cantoneira, chapa, círculo… (22/dez)
    sap = props_sap(s)
    if sap is None:
        return s
    s.update(modificadores(s, sap))
    s.update(sap)                                    # o que o SAP2000 calcula; × modificadores = as do programa
    par = {}
    forma = {v: k for k, v in FORMAS.items()}.get(s.get("Shape"))
    if forma is not None:                            # I/U/tubo: módulos resistentes e Cw coerentes com as dimensões
        try:
            par = secao_parametrica(nm, forma, s["Material"], s["t3"], s.get("t2", 0.0), s.get("tf", 0.0),
                                    s.get("tw", 0.0))
        except ValueError:
            par = {}
    for k in ("S33Top", "S33Bot", "S22Left", "S22Right", "Z33", "Z22", "Cw", "S33", "S22"):
        if k in par:
            s[k] = par[k]
    return s


def da_biblioteca(nm: str, s: dict) -> bool:
    """A seção vai para o SAP2000 como perfil da biblioteca AISC16M (FromFile): marcada assim ou perfil AISC do
    catálogo presente na biblioteca (sem SAP2000 instalado: todo perfil AISC). nm = perfil de origem."""
    if _sim_txt(s.get("FromFile")):
        return True
    cat = catalogo().get(s.get("Perfil") or nm)
    if not cat or not str(cat.get("familia", "")).endswith("(AISC)"):
        return False
    lib = biblioteca_sap()
    return (s.get("Perfil") or nm) in lib or not lib


PROPRIAS = "OPENSEES INTERFACE"         # prefixo das tabelas próprias do OpenFriM no .$2k


def _iguais(a: dict, b: dict) -> bool:
    """Seções iguais a menos do arredondamento do .$2k (10 algarismos): sem isto a 2ª gravação de um modelo lido
    de .$2k punha toda seção recalculada (tubo retangular, cantoneira…) na tabela própria (24/dez)."""
    if a.keys() != b.keys():
        return False
    for k, x in a.items():
        y = b[k]
        if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool):
            if abs(x - y) > 1e-9 * max(abs(x), abs(y)):
                return False
        elif x != y:
            return False
    return True


def _sim_txt(v) -> bool:
    return v is True or str(v).strip().lower() == "yes"


def escrever_s2k(m: ModeloSAP, caminho: str | Path, limpo: bool = False) -> Path:
    """Grava o modelo no formato de texto do SAP2000 (N, mm) — abre no SAP2000 (File › Import ou Open) com perfis,
    padrões, casos, cargas e combinações; ler_sap() do arquivo devolve o mesmo modelo. Nós e barras voltam com o nome
    original do SAP2000; as propriedades exatas das seções ficam também na tabela própria OPENSEES INTERFACE - SECOES.
    limpo: só para o SAP2000 — sem as tabelas próprias (OPENSEES INTERFACE - …), que ele não conhece."""
    T: list[tuple[str, list[str]]] = []
    if limpo:                                       # abraçadeira que gira: partida e liberada (cópia; erros-10)
        from nucleo.abracadeira_sap import para_sap
        m = para_sap(m)
    J, F = m.nome_junta, m.nome_barra
    if not limpo:                                   # gravado sobre o próprio documento de origem: sem vínculo com ele
        from nucleo.origem import desvincular_se_mesmo
        desvincular_se_mesmo(m, caminho)

    def tab(nome, linhas):
        if linhas:
            T.append((nome, linhas))

    from nucleo.normas.sobrescritas import codigo_s2k as _codigo_aco       # erros-29: o das sobrescritas
    tab("PROGRAM CONTROL", [_linha(ProgramName="SAP2000", Version="24.0.0", CurrUnits="N, mm, C",
                                   SteelCode=_codigo_aco(m))])
    tab("JOINT COORDINATES", [_linha(Joint=J(j), CoordSys="GLOBAL", CoordType="Cartesian", XorR=p[0], Y=p[1], Z=p[2],
                                     SpecialJt=True) for j, p in sorted(m.juntas.items())])
    from nucleo import sapatas_s2k as _SPS                      # sapata com molas: GDL soltos + JOINT SPRINGS
    tab("JOINT RESTRAINT ASSIGNMENTS", [_linha(Joint=J(j), **dict(zip(("U1", "U2", "U3", "R1", "R2", "R3"),
                                                                      _SPS.restricao_exportada(m, j, r))))
                                        for j, r in sorted(m.restricoes.items()) if any(r)])
    from nucleo.apoio_local import TABELA as _T_EIXOS_NO, linhas_s2k as _eixos_no    # eixos de nó (erros-25)
    tab(_T_EIXOS_NO, [_linha(**d) for d in _eixos_no(m, J)])
    from nucleo.sap.aceleracao import TABELA as _T_MASSA_NO, linhas_s2k as _massas_no     # erros-41
    tab(_T_MASSA_NO, [_linha(**d) for d in _massas_no(m, J)])
    from nucleo.molas_no import linhas_s2k as _molas_no            # molas de nó do SAP2000 (erros-15)
    tab(_SPS.T_MOLAS, [_linha(**d) for d in _SPS.molas_s2k(m, J) + _molas_no(m, J)])
    from nucleo.concreto import s2k as _CO                         # aço, concreto e armadura (22/dez)
    for nome, linhas in _CO.tabelas_materiais(m, _linha):
        tab(nome, linhas)
    from nucleo.sap.nao_prismatica import TABELA as _T_NP, linhas_s2k as _np_s2k     # não prismáticas (erros-37)
    np_linhas, np_nomes = _np_s2k(m)
    from nucleo.sap.auto_select import TABELA as _T_AUTO, linhas_s2k as _auto_s2k    # listas Auto Select (erros-38)
    auto01, auto04 = _auto_s2k(m)
    tab("FRAME SECTION PROPERTIES 01 - GENERAL", [_linha(**(dict(SectionName=nm, Shape="Nonprismatic") if nm in np_nomes
                                                            else secao_para_sap(nm, s))) for nm, s in m.secoes.items()]
        + [_linha(**d) for d in auto01])
    tab(_T_NP, [_linha(**d) for d in np_linhas])
    tab(_T_AUTO, [_linha(**d) for d in auto04])
    for nome, linhas in _CO.tabelas_secoes(m, _linha):          # armadura (02/03 do SAP2000), lajes
        tab(nome, linhas)
    tab("CONNECTIVITY - FRAME", [_linha(Frame=F(f), JointI=J(b["i"]), JointJ=J(b["j"]), IsCurved=False)
                                 for f, b in sorted(m.barras.items())])
    tab("FRAME SECTION ASSIGNMENTS", [_linha(Frame=F(f), AutoSelect=b.get("auto", "N.A."), AnalSect=b["secao"],
                                             MatProp="Default",
                                             **({"SectionType": "Nonprismatic", "NPSectType": "Default"}
                                                if b["secao"] in np_nomes else {}))
                                      for f, b in sorted(m.barras.items())])
    from nucleo.sap.offsets_barra import TABELA as _T_OFF, linhas_s2k as _off_s2k     # end offsets (erros-37)
    tab(_T_OFF, [_linha(**d) for d in _off_s2k(m, F)])
    from nucleo.sap.molas_linha import TABELA as _T_ML, linhas_s2k as _ml_s2k          # mola de linha (erros-38)
    tab(_T_ML, [_linha(**d) for d in _ml_s2k(m, F)])
    tab("FRAME RELEASE ASSIGNMENTS 1 - GENERAL",
        [_linha(Frame=F(f), **{k: k in b["rel_i"] for k in REL_I}, **{k: k in b["rel_j"] for k in REL_J})
         for f, b in sorted(m.barras.items()) if b["rel_i"] or b["rel_j"]])
    tab("FRAME RELEASE ASSIGNMENTS 2 - PARTIAL FIXITY",          # molas das liberações (N·mm/rad, N/mm)
        [_linha(Frame=F(f), **{k: float(b["mola"].get(k, 0.0)) for k in REL_I + REL_J})
         for f, b in sorted(m.barras.items()) if b.get("mola")])
    def _jt(b):
        o = b.get("jt_off")
        return dict(CoordSys=o["sis"], **{f"JtOffset{k}I": v for k, v in zip("XYZ", o["i"])},
                    **{f"JtOffset{k}J": v for k, v in zip("XYZ", o["j"])}) if o else {}
    bs = CI.para_sap(m.barras, m.secoes)            # ponto de inserção/ângulo na convenção do SAP2000 (19/dez)
    tab(CI.MARCA, [_linha(Insercao="SAP2000")])
    tab("FRAME INSERTION POINT ASSIGNMENTS",
        [_linha(Frame=F(f), CardinalPt=b["cardinal"], **_jt(b), Mirror2=False, Mirror3=False, StiffTransform=True,
                Transform=True) for f, b in sorted(bs.items()) if b.get("cardinal", 10) != 10 or b.get("jt_off")])
    tab("FRAME LOCAL AXES ASSIGNMENTS 1 - TYPICAL",
        [_linha(Frame=F(f), Angle=float(b["ang"]), AdvanceAxes=False) for f, b in sorted(bs.items()) if b.get("ang")])
    tab("FRAME AUTO MESH ASSIGNMENTS",
        [_linha(Frame=F(f), AutoMesh=b.get("malha_nos", True) or bool(b.get("malha_div") or b.get("malha_cruz")),
                AtJoints=b.get("malha_nos", True), AtFrames=bool(b.get("malha_cruz")),     # erros-42: cruzamentos
                NumSegments=b.get("malha_div", (0, 0))[0], MaxLength=b.get("malha_div", (0, 0))[1], MaxDegrees=0)
         for f, b in sorted(m.barras.items())])
    tab("FRAME PROPERTY MODIFIERS",
        [_linha(Frame=F(f), **{ks: b["mod"].get(k, 1.0) for k, ks in zip(MODS, MODS_BARRA_SAP)})
         for f, b in sorted(m.barras.items()) if b.get("mod")])
    for nome, linhas in tabelas_link(m):
        tab(nome, linhas)
    tab("GROUPS 1 - DEFINITIONS", [_linha(GroupName=g, Selection=True) for g in m.grupos])
    tab("GROUPS 2 - ASSIGNMENTS", [_linha(GroupName=g, ObjectType="Frame", ObjectLabel=F(f))
                                   for g, fs in m.grupos.items() for f in fs if f in m.barras])
    tab("LOAD PATTERN DEFINITIONS", [_linha(LoadPat=p.nome, DesignType=tipo_padrao(p),
                                            SelfWtMult=p.peso_proprio) for p in m.padroes.values()])
    casos = {c: d for c, d in m.casos.items() if d.get("cargas")}
    for p in m.padroes.values():                     # todo padrão tem o seu caso linear (como o SAP2000 cria)
        if p.nome not in m.casos:
            casos[p.nome] = {"tipo": "LinStatic", "cargas": [(p.nome, 1.0)]}
    tipo_caso = {}
    for c, d in casos.items():
        t = d.get("tipo") or "LinStatic"
        tipo_caso[c] = t if t in ("LinStatic", "NonStatic") else "LinStatic"
    ini = {c: d["inicial"] if d.get("inicial") in casos else "Zero" for c, d in casos.items()}    # erros-39
    tab("LOAD CASE DEFINITIONS", [_linha(Case=c, Type=tipo_caso[c], InitialCond=ini[c], DesTypeOpt="Prog Det",
                                         DesignType="Dead" if any(m.padroes[p].peso_proprio for p, _ in d["cargas"]
                                                                  if p in m.padroes) else "Other", RunCase=True)
                                  for c, d in casos.items()])
    from nucleo.conversor_sap import ACEL
    tab("CASE - STATIC 1 - LOAD ASSIGNMENTS",
        [_linha(Case=c, LoadType="Accel", LoadName="Accel " + p[len(ACEL):], TransAccSF=fc) if p.startswith(ACEL) else
         _linha(Case=c, LoadType="Load pattern", LoadName=p, LoadSF=fc)
         for c, d in casos.items() for p, fc in d["cargas"]])
    tab("CASE - STATIC 4 - NONLINEAR PARAMETERS", [_linha(Case=c, GeoNonLin=d["geo"]) for c, d in casos.items()
                                                   if tipo_caso[c] == "NonStatic" and d.get("geo")])   # erros-39
    ms = getattr(m, "massa", None) or {"elementos": True, "cargas": []}
    regs = [dict(LoadPat=p, Multiplier=k) for p, k in ms["cargas"] if p in m.padroes] or [{}]
    ms0 = {"Elements": ms["elementos"], "Masses": ms["elementos"], "Loads": bool(ms["cargas"]),   # SAP2000 26: as
           "IsDefault": True}                                     # massas de nó seguem os elementos (erros-41)
    tab("MASS SOURCE", [_linha(MassSource="MSSSRC1", **(ms0 if k == 0 else {}), **r) for k, r in enumerate(regs)])
    from nucleo.edicao.exportar_rapido import linhas_cargas_nos      # = _linha de cada carga, mais rápido (18/dez)
    tab("JOINT LOADS - FORCE", linhas_cargas_nos(m, J))
    dist, pont = [], []
    from nucleo.sap.momento_distribuido import para_s2k as _mom_dist
    for p in m.padroes.values():
        md, fora = _mom_dist(m, p, F, _linha)                  # erros-38: momento distribuído (Type=Moment)
        dist += md
        for c in [c for c in p.barras if id(c) not in fora]:
            b = m.barras[c.barra]
            L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
            for nome_d, fat in _componentes(c.direcao):
                for a, bb, qa, qb in c.trechos:
                    dist.append(_linha(Frame=F(c.barra), LoadPat=p.nome, CoordSys="GLOBAL", Type="Force", Dir=nome_d,
                                       DistType="AbsDist", RelDistA=a / L, RelDistB=bb / L, AbsDistA=float(a),
                                       AbsDistB=float(bb), FOverLA=float(qa) * fat, FOverLB=float(qb) * fat))
        for c in [c for c in p.pontos if id(c) not in fora]:
            b = m.barras[c.barra]
            L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
            for nome_d, fat in _componentes(c.direcao):
                pont.append(_linha(Frame=F(c.barra), LoadPat=p.nome, CoordSys="GLOBAL", Type="Force", Dir=nome_d,
                                   DistType="AbsDist", RelDist=c.dist / L, AbsDist=float(c.dist), Force=c.P * fat))
        for c in [c for c in p.momentos if id(c) not in fora]:     # momento concentrado (erros-37)
            b = m.barras[c.barra]
            L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
            for nome_d, fat in _componentes(c.direcao):
                pont.append(_linha(Frame=F(c.barra), LoadPat=p.nome, CoordSys="GLOBAL", Type="Moment", Dir=nome_d,
                                   DistType="AbsDist", RelDist=c.dist / L, AbsDist=float(c.dist), Moment=c.P * fat))
    tab("FRAME LOADS - DISTRIBUTED", dist)
    tab("FRAME LOADS - POINT", pont)
    tab("JOINT LOADS - GROUND DISPLACEMENT",
        [_linha(Joint=J(j), LoadPat=p.nome, CoordSys="GLOBAL", **dict(zip(("U1", "U2", "U3", "R1", "R2", "R3"),
                                                                       map(float, U))))
         for p in m.padroes.values() for j, U in p.recalques])
    from nucleo.sap.curvatura_linear import linhas_s2k as _curv_var          # curvatura linear (erros-47)
    cv, jpd, jpa = _curv_var(m, F, J)
    tab("JOINT PATTERN DEFINITIONS", [_linha(**d) for d in jpd])
    tab("JOINT PATTERN ASSIGNMENTS", [_linha(**d) for d in jpa])
    tab("FRAME LOADS - STRAIN", [_linha(**d) for d in cv]
        + [_linha(Frame=F(f), LoadPat=p.nome, Component="Strain11", Strain=float(e), JtPattern="None")
           for p in m.padroes.values() for f, e in p.deformacoes]
        + [_linha(Frame=F(c[0]), LoadPat=p.nome, Component=nm, **{"Curvature" if k == 3 else "Strain": float(c[k])},
                  JtPattern="None") for p in m.padroes.values() for c in getattr(p, "distorcoes", [])
           for k, nm in ((1, "Strain12"), (2, "Strain13"), (3, "Curvature1")) if c[k]])     # erros-47
    from nucleo.sap.temperatura_sap import linhas_s2k as _gradientes      # gradiente de temperatura (erros-16)
    tab("FRAME LOADS - TEMPERATURE", [_linha(**d) for d in _gradientes(m, F)])
    comb = []
    for c, d in m.combos.items():
        for k, (caso, fc) in enumerate(d["casos"]):
            extra = {"ComboType": d.get("tipo") or "Linear Add", "AutoDesign": False} if k == 0 else {}
            if k == 0 and d.get("aco"):
                extra["SteelDesign"] = d["aco"]
            tipo = "Response Combo" if caso in m.combos else \
                ("Nonlinear Static" if tipo_caso.get(caso) == "NonStatic" else "Linear Static")
            comb.append(_linha(ComboName=c, **extra, CaseType=tipo, CaseName=caso, ScaleFactor=fc))
    tab("COMBINATION DEFINITIONS", comb)
    from nucleo.combos_descricao import TABELA as _T_DESC, linhas_s2k as _desc_s2k
    tab(_T_DESC, [_linha(**d) for d in _desc_s2k(m)])
    tab("PREFERENCES - STEEL DESIGN - AISC 360-16", [_linha(**m.preferencias_aco)] if m.preferencias_aco else [])
    from nucleo.normas.sobrescritas import linhas_s2k as _sobrescritas     # erros-28
    for nome, linhas in _sobrescritas(m, F):
        tab(nome, [_linha(**d) for d in linhas])
    from nucleo.esboco import tabelas_s2k
    for nome, linhas in tabelas_s2k(m):                          # tab() pula as vazias
        tab(nome, [_linha(**d) for d in linhas])
    from nucleo import atrito as _AT, chumbadores as _CH, sapatas as _SP   # atrito; chumbador; sapata
    for _md in (_AT, _CH, _SP):
        tab(_md.TABELA, [_linha(**d) for d in _md.linhas_s2k(m, J)])
    tab(_GC.TABELA, [_linha(**d) for d in _GC.linhas_s2k(m, J, F)])
    from nucleo import cabos as _CB, lingas as _LG, so_tracao as _ST   # lingas: elemento próprio; ST: compressão 0
    for _md in (_CB, _LG):
        tab(_md.TABELA, [_linha(**d) for d in _md.linhas_s2k(m, F)])
    tab(_ST.TABELA, [_linha(**d) for d in _ST.linhas_s2k(m, F)])
    from nucleo import abracadeiras as _ABR, cintas as _CIN, linha_tempo as _LT
    tab(_CIN.TABELA, [_linha(**d) for d in _CIN.linhas_s2k(m)])
    tab(_ABR.TABELA_EXC, [_linha(**d) for d in _ABR.linhas_s2k(m, F)])
    tab(_LT.TABELA, [_linha(**d) for d in _LT.linhas_s2k(m, F, J)])
    from nucleo.fadiga import TABELA as _T_FADIGA, linhas_s2k as _fadiga_s2k
    tab(_T_FADIGA, [_linha(**d) for d in _fadiga_s2k(m, F)])
    if getattr(m, "verificacao", None):
        tab("OPENSEES INTERFACE - VERIFICACAO", [_linha(**{k: v for k, v in m.verificacao.items() if v != ""})])
    from nucleo.origem import TABELA as _T_ORIGEM, linhas_s2k as _origem_s2k
    tab(_T_ORIGEM, [_linha(**d) for d in _origem_s2k(m)])
    from nucleo.cores_modelo import TABELA as _T_CORES, linhas_s2k as _cores_s2k
    tab(_T_CORES, [_linha(**d) for d in _cores_s2k(m)])                 # tab(): tabela vazia não entra
    from nucleo.titulos_vista import TABELA as _T_TIT, linhas_s2k as _tit_s2k
    tab(_T_TIT, [_linha(**d) for d in _tit_s2k(m)])
    from nucleo.detalhe import estado as _DET                 # edições do detalhamento (aba 9, 28/dez)
    tab(_DET.TABELA, [_linha(**d) for d in _DET.linhas_s2k(m)])
    from nucleo.visibilidade import TABELA as _T_VIS, linhas_s2k as _vis_s2k
    tab(_T_VIS, [_linha(**d) for d in _vis_s2k(m)])                 # olho da árvore (23/dez)
    from nucleo.giro_barra import TABELA as _T_GIRO, linhas_s2k as _giro_s2k
    tab(_T_GIRO, [_linha(**d) for d in _giro_s2k(m, F)])              # giro barra a barra (19/dez)
    tab("OPENSEES INTERFACE - SECOES", [_linha(**s) for s in m.secoes.values()
                                         if not s.get("np") and not _iguais(secao_para_sap(s["SectionName"], s), s)])
    from nucleo.sap.constraints_sap import linhas as _constraints        # Body/Diaphragm de terceiros (erros-31)
    extra = dict(zip(("CONSTRAINT DEFINITIONS - DIAPHRAGM", "CONSTRAINT DEFINITIONS - BODY",
                      "JOINT CONSTRAINT ASSIGNMENTS"), _constraints(m, _linha)))
    for nome, linhas in tabelas_area(m):
        tab(nome, linhas + extra.pop(nome, []))
    for nome, linhas in extra.items():
        if linhas:
            tab(nome, linhas)

    if limpo:
        T = [(n, ls) for n, ls in T if not n.startswith(PROPRIAS)]
    caminho = Path(caminho)
    txt = [f"File {caminho.name} gravado pelo opensees-interface (N, mm)", ""]
    for nome, linhas in T:
        txt += [f'TABLE:  "{nome}"', *linhas, ""]
    txt.append("END TABLE DATA")
    tmp = caminho.with_name(caminho.name + ".gravando")      # erros-46: falha no meio (disco cheio, rede caiu) não
    try:                                                    # trunca mais o projeto que já existia
        tmp.write_text("\n".join(txt) + "\n", encoding="utf-8")
        os.replace(tmp, caminho)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    if not limpo:
        m.arquivo = str(caminho)
    return caminho


def _componentes(v) -> list[tuple[str, float]]:
    """Direção global → [(Dir do SAP2000, fator)]: nome único quando dá; senão componentes X, Y, Z."""
    try:
        return [(direcao_nome(v), 1.0)]
    except ValueError:
        return [(k, float(c)) for k, c in zip(("X", "Y", "Z"), v) if abs(c) > 1e-12]


def exportar_sap(m: ModeloSAP, caminho: str | Path, limpo: bool = True) -> Path:
    """Arquivo para o SAP2000: .$2k / .s2k (texto) ou .sdb (o SAP2000 instalado abre o texto numa instância própria
    e oculta e salva o .sdb). limpo (padrão): sem as tabelas próprias do OpenFriM."""
    caminho = Path(caminho)
    if caminho.suffix.lower() != ".sdb":
        return escrever_s2k(m, caminho, limpo)
    import copy
    import tempfile
    from nucleo.sap_api import gravar_sdb
    with tempfile.TemporaryDirectory() as tmp:
        txt = Path(tmp) / (caminho.stem + ".$2k")
        escrever_s2k(copy.deepcopy(m), txt, limpo=True)
        gravar_sdb(txt, caminho)
    return caminho
