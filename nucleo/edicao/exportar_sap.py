"""Exportação para o SAP2000 (.$2k): seções, áreas, links e tabelas."""
from __future__ import annotations
from nucleo.sap import convencao_insercao as CI
from functools import lru_cache
from pathlib import Path
import numpy as np
from nucleo.conversor_sap import GDL, MODS, ModeloSAP
from nucleo.edicao.constantes import FORMAS, GEOMETRIA, REL_I, REL_J
from nucleo.edicao.secoes import catalogo, secao_parametrica
from nucleo.edicao.nos_barras import direcao_nome
from nucleo.edicao.links_cargas import tipo_padrao


def _v(x) -> str:
    """Campo do .$2k; float/int/str pelo tipo exato (mesmo texto do caminho geral; 1,4 milhão no modelo grande)."""
    t = type(x)
    if t is float:
        return f"{x:.10g}"
    if t is int:
        return str(x)
    if t is str:
        return f'"{x}"' if (" " in x or not x) else x
    if isinstance(x, (dict, list, tuple)):         # JSON compacto (sem espaço: o leitor separa campos por espaço)
        import json
        return json.dumps(x, separators=(",", ":"), ensure_ascii=True).replace(" ", "\\u0020")  # espaço em nome
    if isinstance(x, bool):
        return "Yes" if x else "No"
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    if isinstance(x, (float, np.floating)):
        return f"{float(x):.10g}"
    s = str(x)
    return f'"{s}"' if (" " in s or not s) else s


def _linha(**kw) -> str:
    return "   " + "   ".join(f"{k}={_v(v)}" for k, v in kw.items())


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
    return {n: str(arq) for n in re.findall(r"<LABEL>([^<]+)</LABEL>", arq.read_text(encoding="utf-8", errors="replace"))}


def secao_para_sap(nm: str, s: dict) -> dict:
    """Linha da seção como o SAP2000 deve recebê-la. O SAP2000 RECALCULA as propriedades de I/U/tubo pelas dimensões
    (sem raio de concordância), então: perfil AISC da biblioteca → FromFile (propriedades da AISC16M); demais
    perfis de catálogo → dimensões + modificadores de propriedade (AMod, I2Mod, I3Mod, JMod, WMod) que levam a
    análise do SAP2000 às propriedades tabeladas."""
    s = dict(s)
    for k in GEOMETRIA:                              # geometria do perfil (editado / lido do SOLIDWORKS): só do
        s.pop(k, None)                               # programa (vista 3D, edição, encaixe)
    base = s.pop("Perfil", nm)                       # W250X32.7-A572Gr50 → perfil W250X32.7 (não vai para o arquivo)
    if _sim_txt(s.get("FromFile")):
        return s
    cat = catalogo().get(base)
    if cat and str(cat.get("familia", "")).endswith("(AISC)"):
        lib = biblioteca_sap()
        if base in lib or not lib:
            s.update(FromFile=True, SectInFile=base, FileName=lib.get(base, "AISC16M.xml"))
            return s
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


PROPRIAS = "OPENSEES INTERFACE"         # prefixo das tabelas próprias do OpenFriM no .$2k


def _sim_txt(v) -> bool:
    return v is True or str(v).strip().lower() == "yes"


def escrever_s2k(m: ModeloSAP, caminho: str | Path, limpo: bool = False) -> Path:
    """Grava o modelo no formato de texto do SAP2000 (N, mm) — abre no SAP2000 (File › Import ou Open) com perfis,
    padrões, casos, cargas e combinações; ler_sap() do arquivo devolve o mesmo modelo. Nós e barras voltam com o nome
    original do SAP2000; as propriedades exatas das seções ficam também na tabela própria OPENSEES INTERFACE - SECOES.
    limpo: arquivo só para o SAP2000 — sem as tabelas próprias do OpenFriM (OPENSEES INTERFACE - …: verificação,
    cores, seções exatas, esboço, tipos de área), que o SAP2000 não conhece; o arquivo do projeto não muda."""
    T: list[tuple[str, list[str]]] = []
    J, F = m.nome_junta, m.nome_barra
    if not limpo:                                   # gravado sobre o próprio documento de origem: sem vínculo com ele
        from nucleo.origem import desvincular_se_mesmo
        desvincular_se_mesmo(m, caminho)

    def tab(nome, linhas):
        if linhas:
            T.append((nome, linhas))

    tab("PROGRAM CONTROL", [_linha(ProgramName="SAP2000", Version="24.0.0", CurrUnits="N, mm, C",
                                   SteelCode="AISC 360-16")])
    tab("JOINT COORDINATES", [_linha(Joint=J(j), CoordSys="GLOBAL", CoordType="Cartesian", XorR=p[0], Y=p[1], Z=p[2],
                                     SpecialJt=True) for j, p in sorted(m.juntas.items())])
    tab("JOINT RESTRAINT ASSIGNMENTS", [_linha(Joint=J(j), **dict(zip(("U1", "U2", "U3", "R1", "R2", "R3"), r)))
                                        for j, r in sorted(m.restricoes.items()) if any(r)])
    tab("MATERIAL PROPERTIES 01 - GENERAL", [_linha(Material=k, Type="Steel" if "Fy" in d else "Other",
                                                    SymType="Isotropic") for k, d in m.materiais.items()])
    tab("MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES",
        [_linha(Material=k, UnitWeight=d.get("gama", 0.0), UnitMass=d.get("massa", d.get("gama", 0.0) / 9806.65), E1=d["E"],
                G12=d["E"] / (2 * (1 + d["nu"])), U12=d["nu"], A1=1.17e-5) for k, d in m.materiais.items()])
    tab("MATERIAL PROPERTIES 03A - STEEL DATA",
        [_linha(Material=k, Fy=d["Fy"], Fu=d["Fu"], EffFy=1.1 * d["Fy"], EffFu=1.1 * d["Fu"])
         for k, d in m.materiais.items() if "Fy" in d])
    tab("FRAME SECTION PROPERTIES 01 - GENERAL", [_linha(**secao_para_sap(nm, s)) for nm, s in m.secoes.items()])
    tab("CONNECTIVITY - FRAME", [_linha(Frame=F(f), JointI=J(b["i"]), JointJ=J(b["j"]), IsCurved=False)
                                 for f, b in sorted(m.barras.items())])
    tab("FRAME SECTION ASSIGNMENTS", [_linha(Frame=F(f), AutoSelect="N.A.", AnalSect=b["secao"], MatProp="Default")
                                      for f, b in sorted(m.barras.items())])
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
        [_linha(Frame=F(f), AutoMesh=b.get("malha_nos", True), AtJoints=b.get("malha_nos", True), AtFrames=False,
                NumSegments=0, MaxLength=0, MaxDegrees=0) for f, b in sorted(m.barras.items())])
    tab("FRAME PROPERTY MODIFIERS",
        [_linha(Frame=F(f), **{k: b["mod"].get(k, 1.0) for k in MODS}) for f, b in sorted(m.barras.items())
         if b.get("mod")])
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
    tab("LOAD CASE DEFINITIONS", [_linha(Case=c, Type=tipo_caso[c], InitialCond="Zero", DesTypeOpt="Prog Det",
                                         DesignType="Dead" if any(m.padroes[p].peso_proprio for p, _ in d["cargas"]
                                                                  if p in m.padroes) else "Other", RunCase=True)
                                  for c, d in casos.items()])
    from nucleo.conversor_sap import ACEL
    tab("CASE - STATIC 1 - LOAD ASSIGNMENTS",
        [_linha(Case=c, LoadType="Accel", LoadName="Accel " + p[len(ACEL):], TransAccSF=fc) if p.startswith(ACEL) else
         _linha(Case=c, LoadType="Load pattern", LoadName=p, LoadSF=fc) for c, d in casos.items() for p, fc in d["cargas"]])
    ms = getattr(m, "massa", None) or {"elementos": True, "cargas": []}
    regs = [dict(LoadPat=p, Multiplier=k) for p, k in ms["cargas"] if p in m.padroes] or [{}]
    tab("MASS SOURCE", [_linha(MassSource="MSSSRC1", **({"Elements": ms["elementos"], "Masses": False,
                                                         "Loads": bool(ms["cargas"]), "IsDefault": True} if k == 0 else {}),
                               **r) for k, r in enumerate(regs)])
    from nucleo.edicao.exportar_rapido import linhas_cargas_nos      # = _linha de cada carga, mais rápido (18/dez)
    tab("JOINT LOADS - FORCE", linhas_cargas_nos(m, J))
    dist, pont = [], []
    for p in m.padroes.values():
        for c in p.barras:
            b = m.barras[c.barra]
            L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
            for nome_d, fat in _componentes(c.direcao):
                for a, bb, qa, qb in c.trechos:
                    dist.append(_linha(Frame=F(c.barra), LoadPat=p.nome, CoordSys="GLOBAL", Type="Force", Dir=nome_d,
                                       DistType="AbsDist", RelDistA=a / L, RelDistB=bb / L, AbsDistA=float(a),
                                       AbsDistB=float(bb), FOverLA=float(qa) * fat, FOverLB=float(qb) * fat))
        for c in p.pontos:
            b = m.barras[c.barra]
            L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
            for nome_d, fat in _componentes(c.direcao):
                pont.append(_linha(Frame=F(c.barra), LoadPat=p.nome, CoordSys="GLOBAL", Type="Force", Dir=nome_d,
                                   DistType="AbsDist", RelDist=c.dist / L, AbsDist=float(c.dist), Force=c.P * fat))
    tab("FRAME LOADS - DISTRIBUTED", dist)
    tab("FRAME LOADS - POINT", pont)
    tab("JOINT LOADS - GROUND DISPLACEMENT",
        [_linha(Joint=J(j), LoadPat=p.nome, CoordSys="GLOBAL", **dict(zip(("U1", "U2", "U3", "R1", "R2", "R3"),
                                                                       map(float, U))))
         for p in m.padroes.values() for j, U in p.recalques])
    tab("FRAME LOADS - STRAIN", [_linha(Frame=F(f), LoadPat=p.nome, Component="Strain11", Strain=float(e), JtPattern="None")
                                 for p in m.padroes.values() for f, e in p.deformacoes])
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
    from nucleo.esboco import tabelas_s2k
    for nome, linhas in tabelas_s2k(m):
        if linhas:
            tab(nome, [_linha(**d) for d in linhas])
    from nucleo import atrito as _AT, chumbadores as _CH           # apoio com atrito; chumbador em concreto
    for _md in (_AT, _CH):
        tab(_md.TABELA, [_linha(**d) for d in _md.linhas_s2k(m, J)])
    from nucleo.cabos import TABELA as _T_CABOS, linhas_s2k as _cabos_s2k
    tab(_T_CABOS, [_linha(**d) for d in _cabos_s2k(m, F)])
    from nucleo import so_tracao as _ST                            # cabos e lingas: limite de compressão 0 (22/dez)
    tab(_ST.TABELA, [_linha(**d) for d in _ST.linhas_s2k(m, F)])
    from nucleo.cintas import TABELA as _T_CINTAS, linhas_s2k as _cintas_s2k
    tab(_T_CINTAS, [_linha(**d) for d in _cintas_s2k(m)])
    from nucleo.abracadeiras import TABELA_EXC as _T_EXC, linhas_s2k as _exc_s2k
    tab(_T_EXC, [_linha(**d) for d in _exc_s2k(m, F)])
    from nucleo.linha_tempo import TABELA as _T_TEMPO, linhas_s2k as _tempo_s2k
    tab(_T_TEMPO, [_linha(**d) for d in _tempo_s2k(m, F, J)])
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
    from nucleo.giro_barra import TABELA as _T_GIRO, linhas_s2k as _giro_s2k
    tab(_T_GIRO, [_linha(**d) for d in _giro_s2k(m, F)])              # giro barra a barra (19/dez)
    tab("OPENSEES INTERFACE - SECOES", [_linha(**s) for s in m.secoes.values()
                                         if secao_para_sap(s["SectionName"], s) != s])
    for nome, linhas in tabelas_area(m):
        tab(nome, linhas)

    if limpo:
        T = [(n, ls) for n, ls in T if not n.startswith(PROPRIAS)]
    caminho = Path(caminho)
    txt = [f"File {caminho.name} gravado pelo opensees-interface (N, mm)", ""]
    for nome, linhas in T:
        txt += [f'TABLE:  "{nome}"', *linhas, ""]
    txt.append("END TABLE DATA")
    caminho.write_text("\n".join(txt) + "\n", encoding="utf-8")
    if not limpo:
        m.arquivo = str(caminho)
    return caminho


def _dir_area(v) -> list[tuple[str, float]]:
    """Vetor unitário → [(Dir do SAP2000, fator)]: −Z = Gravity; senão componentes X, Y, Z."""
    v = np.asarray(v, float)
    if np.allclose(v, [0, 0, -1]):
        return [("Gravity", 1.0)]
    return [(e, float(c)) for e, c in zip("XYZ", v) if abs(c) > 1e-12]


def tabelas_area(m: ModeloSAP) -> list[tuple[str, list[str]]]:
    """Áreas no formato do SAP2000 (N, mm): conectividade, seções de casca (Shell/Membrane/Plate), atribuição
    (None nas de carga/diafragma/corpo), cargas (Uniform to Frame nas None, Uniform nas cascas), diafragma e corpo
    como constraints dos nós; o tipo de cada seção na tabela própria OPENSEES INTERFACE - SECOES DE AREA."""
    from nucleo import areas as AR
    if not m.areas and not m.secoes_area:
        return []
    A = lambda k: str(m.rotulos.get("areas", {}).get(k, k))     # noqa: E731
    J = m.nome_junta
    T = [("CONNECTIVITY - AREA", [_linha(Area=A(k), NumJoints=len(a["nos"]),
                                        **{f"Joint{i + 1}": J(j) for i, j in enumerate(a["nos"])})
                                  for k, a in sorted(m.areas.items())])]
    T.append(("AREA SECTION PROPERTIES", [_linha(Section=nm, Material=s["Material"], MatAngle=0, AreaType="Shell",
                                                 Type=AR.SAP_TIPO[s["tipo"]], DrillDOF="Yes",
                                                 Thickness=s["espessura"], BendThick=s["espessura"])
                                          for nm, s in m.secoes_area.items() if s["tipo"] in AR.COM_RIGIDEZ]))
    T.append(("AREA SECTION ASSIGNMENTS", [_linha(Area=A(k), Section=a["secao"] if (m.secoes_area.get(a["secao"]) or {})
                                                  .get("tipo") in AR.COM_RIGIDEZ else "None", MatProp="Default")
                                           for k, a in sorted(m.areas.items())]))
    frame, unif = [], []
    for p in m.padroes.values():
        for c in getattr(p, "areas", []):
            a = m.areas.get(c.area)
            if a is None:
                continue
            s = m.secoes_area.get(a["secao"]) or {}
            for d, f in _dir_area(c.direcao):
                if s.get("tipo") in AR.COM_RIGIDEZ:
                    unif.append(_linha(Area=A(c.area), LoadPat=p.nome, CoordSys="GLOBAL", Dir=d, UnifLoad=c.q * f))
                else:
                    frame.append(_linha(Area=A(c.area), LoadPat=p.nome, CoordSys="GLOBAL", Dir=d, UnifLoad=c.q * f,
                                        DistType=s.get("distribuicao", "Two way")))
    T.append(("AREA LOADS - UNIFORM TO FRAME", frame))
    T.append(("AREA LOADS - UNIFORM", unif))
    diaf, corpo, atrib = [], [], []
    for k, a in sorted(m.areas.items()):
        tipo = (m.secoes_area.get(a["secao"]) or {}).get("tipo")
        if tipo not in AR.RESTRICAO:
            continue
        nome = f"{'DIAPH' if tipo == 'diafragma' else 'BODY'}{A(k)}"
        if tipo == "diafragma":
            diaf.append(_linha(Name=nome, CoordSys="GLOBAL", Axis="Auto", MultiLevel="No"))
        else:
            corpo.append(_linha(Name=nome, CoordSys="GLOBAL", **{g: "Yes" for g in ("UX", "UY", "UZ", "RX", "RY", "RZ")}))
        atrib += [_linha(Joint=J(j), Constraint=nome, Type="Diaphragm" if tipo == "diafragma" else "Body")
                  for j in a["nos"]]
    T.append(("CONSTRAINT DEFINITIONS - DIAPHRAGM", diaf))
    T.append(("CONSTRAINT DEFINITIONS - BODY", corpo))
    T.append(("JOINT CONSTRAINT ASSIGNMENTS", atrib))
    T.append(("OPENSEES INTERFACE - SECOES DE AREA", [_linha(Secao=nm, Tipo=s["tipo"], Material=s.get("Material") or "-",
                                                             Espessura=s.get("espessura", 0.0),
                                                             Distribuicao=s.get("distribuicao", "Two way"))
                                                      for nm, s in m.secoes_area.items()]))
    T.append(("OPENSEES INTERFACE - AREAS", [_linha(Area=A(k), Secao=a["secao"], Chapa=a.get("chapa") or (f"reforco:{a['reforco']}" if a.get("reforco") else "-"),
                                                    Malha=float(a.get("malha") or 0.0))
                                             for k, a in sorted(m.areas.items())]
              + [_linha(Area="_malha", Secao=str(m.malha_area))]))
    return [(n, ls) for n, ls in T if ls]


def tabelas_link(m: ModeloSAP) -> list[tuple[str, list[str]]]:
    """Tabelas do SAP2000 dos links (N, mm): conectividade, propriedades (01 GENERAL, 02 LINEAR, 05 GAP, 06 HOOK),
    atribuição e eixos locais. Link-cinta (nucleo/cintas) sai com propriedade Hook própria (só tração, EA/L)."""
    if not m.links:
        return []
    from nucleo.cintas import tabelas_hook
    L, J = m.nome_link, m.nome_junta
    hook_de, hook = tabelas_hook(m)
    prop_de = {k: lk["prop"] for k, lk in m.links.items()} | dict(hook_de)
    usadas = [p for p in m.props_link if p in prop_de.values()]
    lin, gap = [], []
    for p in usadas:
        pr = m.props_link[p]
        for k, v in enumerate(pr["gdl"]):
            if v is None:
                continue                                   # GDL inativo (livre): sem linha, como no SAP2000
            kk = 0.0 if v is True else float(v)
            rig = {"TransKE": kk, "TransCE": 0.0} if k < 3 else {"RotKE": kk, "RotCE": 0.0}
            if pr.get("tipo") == "Gap" and v is not True:
                gap.append(_linha(Link=p, DOF=GDL[k], Fixed=False, NonLinear=True, TransKE=kk, TransCE=0.0, TransK=kk,
                                  TransOpen=float((pr.get("abertura") or [0.0] * 6)[k])))
            else:
                lin.append(_linha(Link=p, DOF=GDL[k], Fixed=v is True, **({} if v is True else rig)))
    return [
        ("CONNECTIVITY - LINK", [_linha(Link=L(k), JointI=J(lk["i"]), JointJ=J(lk["j"]))
                                 for k, lk in sorted(m.links.items())]),
        ("LINK PROPERTY DEFINITIONS 01 - GENERAL",
         [_linha(Link=p, LinkType=m.props_link[p].get("tipo", "Linear"), Mass=0.0, Weight=0.0, RotInert1=0.0,
                 RotInert2=0.0, RotInert3=0.0, DefLength=1.0, DefArea=1.0) for p in usadas]
         + [_linha(Link=d["Link"], LinkType="Hook", Mass=0.0, Weight=0.0, RotInert1=0.0, RotInert2=0.0,
                   RotInert3=0.0, DefLength=1.0, DefArea=1.0) for d in hook]),
        ("LINK PROPERTY DEFINITIONS 02 - LINEAR", lin),
        ("LINK PROPERTY DEFINITIONS 05 - GAP", gap),
        ("LINK PROPERTY DEFINITIONS 06 - HOOK", [_linha(**d) for d in hook]),
        ("LINK PROPERTY ASSIGNMENTS", [_linha(Link=L(k), LinkProp=prop_de[k], LinkFDProp="None")
                                       for k, lk in sorted(m.links.items())]),
        ("LINK LOCAL AXES ASSIGNMENTS 1 - TYPICAL", [_linha(Link=L(k), Angle=float(lk["ang"]), AdvanceAxes=False)
                                                     for k, lk in sorted(m.links.items()) if lk.get("ang")]),
    ]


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
