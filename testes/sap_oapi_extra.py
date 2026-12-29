"""Recursos criados pela OAPI no modelo já aberto pelo testes/sap_rodar_norma (erros-25) — nada disso vai no .$2k
(recurso que o SAP2000 ainda não aceitou pelo arquivo não pode abrir janela modal de log de importação).

JSON de operações (N, mm, graus):
  {"eixos_no": {"nó": [a, b, c]},                    PointObj.SetLocalAxes (a em 3, b em 2, c em 1)
   "restr": {"nó": [6 bool]},                         PointObj.SetRestraint (nos eixos locais do nó)
   "carga_no": [["nó", "padrão", [F1 F2 F3 M1 M2 M3], "Local"|"GLOBAL"]],   PointObj.SetLoadForce
   "links": [{"nome": "L1", "i": "nó", "j": "nó", "k": [6 rigidezes, null = livre], "ang": 0, "dj": [DJ2, DJ3]}],
                                                      PropLink.SetLinear + LinkObj.AddByPoint (2 nós, mesmo lugar)
   "matriz_no": ["nó"],                               PointObj.GetTransformationMatrix → T["MATRIZ_NO"]
   "mola_no": {"nó": [[6 k], local]},                PointObj.SetSpring (erros-26; local = eixos do nó)
   "mola_linha": [["barra", tipo 1–3, k (N/mm/mm), dir ±1–3]]   FrameObj.SetSpring simples (erros-38; tipo 1 =
                                                      tração e compressão) → T["TABELAS_MOLA"] (tabelas "…SPRING…")
   "recalque": [["nó", "padrão", [U1 U2 U3 R1 R2 R3], "Local"|"GLOBAL"]],   PointObj.SetLoadDispl (erros-26)
   "carga_barra": [["barra", "padrão", "dist"|"ponto", "X"|"Y Proj"|"1"|…, d1, d2, v1, v2, "sistema"(, 2)]],
                                                      FrameObj.SetLoadDistributed/SetLoadPoint (erros-27; 11º
                                                      campo 2 = momento, erros-37; "1"/"2"/"3" = eixos locais)
   "sistemas": {"nome": [X, Y, Z, RZ, RY, RX]},      CoordSys.SetCoordSys (antes das cargas) → T["MATRIZ_CS"],
                                                      T["COORD_SYS"] (a tabela como o SAP2000 a mostra) — erros-26
   "overwrite_aco": [["barra", item, valor]]}         DesignSteel.<código>.SetOverwrite depois do SetCode (erros-28;
                                                      overwrites(): T["OVERWRITES"] = a tabela como o SAP2000 a grava)
   "secoes_oapi": [["Tee"|"DblChannel"|…, "seção", "material", d1, …]]   PropFrame.Set<tipo> (erros-33)
   "nao_prismatica": [["seção", [início], [fim], [comprimento], [tipo 1/2], [EI33 1–3], [EI22 1–3]]]
                                                      PropFrame.SetNonPrismatic (erros-37), antes da secao_barra
   "auto_select": [["lista", ["seção", …], "início"]]  PropFrame.SetAutoSelectSteel (erros-38), antes da secao_barra
   "tabelas_com": ["TEXTO"]                           tabelas do modelo cujo nome contém o texto → T["TABELAS_COM"]
   "offsets": {"barra": [auto, L1, L2, rz]}         FrameObj.SetEndLengthOffset (erros-37)
   "tabelas_modelo": ["TABELA"]                       tabelas do modelo depois de tudo → T["TABELAS_MODELO"]
   "secao_barra": {"barra": "seção"}                  FrameObj.SetSection → T["SECAO_TAB"] (FRAME SECTION PROPERTIES
                                                      01 - GENERAL como o SAP2000 grava a seção criada)
   "props_secao": ["seção"]                            PropFrame.GetSectProps → T["PROPS_SECAO"] (erros-29)
   "ler_overwrite": [["barra", item]]                 DesignSteel.<código>.GetOverwrite → T["GET_OVERWRITE"] (erros-29:
                                                      sobrescrita que veio no .$2k gravado pelo programa)
   "pontos_area": ["área"]                           AreaObj.GetPoints → T["PONTOS_AREA"], T["AREA_TAB"] (erros-32)
   "area_oapi": [{"nome", "nos": ["nó", …]}]          AreaObj.AddByPoint (seção None) — antes de pontos_area
   "malha_area": [["área", tipo, n1, n2, max1, max2]]  AreaObj.SetAutoMesh (erros-33; tipo 1 = n1 × n2 objetos,
                                                      2 = tamanho máximo) → T["MALHA_AREA_TAB"] (AREA AUTO MESH
                                                      ASSIGNMENTS)
   "gravidade": [["barra"|"area", nome, padrão, x, y, z]]  FrameObj/AreaObj.SetLoadGravity (erros-33) → T["GRAV_TAB"]
                                                      (FRAME/AREA LOADS - GRAVITY como o SAP2000 as grava)
   "temp_area": [["área", padrão, ΔT]], "mod_area": {"área": [10 modificadores]}   AreaObj.SetLoadTemperature /
                                                      SetModifiers (erros-33) → T["TAB_AREA"]: tabelas "AREA …"
   "padrao_nos": {"padrão": {"nó": valor}}            PatternDef.SetPattern + PointObj.SetPatternByXYZ (D = valor;
                                                      erros-39: Joint Pattern)
   "pressao_area": [["área", "padrão", face, valor, "padrão de nós"|""]]   AreaObj.SetLoadSurfacePressure (erros-39;
                                                      face −1 base, −2 topo, 1… bordas) → T["PRESSAO_TAB"]
   "temp_barra": [["barra", "padrão", "temp"|"strain"|"strainN", valor, "padrão de nós"|""]]   SetLoadTemperature
                                                      / SetLoadStrain (DOF 1 ou N) com Joint Pattern (erros-39/46)
   "unif_area": [["área", "padrão", valor, dir 1–11, "Local"|"Global"]]   AreaObj.SetLoadUniform (erros-39) →
                                                      T["PRESSAO_TAB"] também
   "casos_nl": [{"nome", "tipo": "nl"|"lin"|"estagios", "cargas": [[padrão, fator]], "inicial": "caso"|"",
                 "pdelta": bool, "estagios": [[[op, "Group", "ALL", "Load"|"", padrão|"", fator], …], …]}]
                                                      LoadCases.StaticNonlinear(Staged)/StaticLinear (erros-39:
                                                      InitialCond e estágios) → T["CASOS_TAB"] (tabelas "CASE")
   "eixos_area": {"área": ângulo}                    AreaObj.SetLocalAxes (erros-36) → T["EIXOS_AREA_TAB"]
   "preferencia_aco": [[item, valor]], "ler_pref": [i0, i1]   DesignSteel.<código>.SetPreference/GetPreference
                                                      (erros-32) → T["GET_PREF"], T["PREF_TAB"]
   "restricoes": [{"nome", "tipo": "Body"|"Diaphragm", "gdl": [6 bool] (Body), "eixo": "Auto"|"X"|"Y"|"Z"
                   (Diaphragm), "nos": ["nó", …]}]   ConstraintDef.SetBody/SetDiaphragm + PointObj.SetConstraint
                                                      (erros-31) → T["RESTR_TAB"]: as tabelas como o SAP2000 grava
   "tabelas": {"TABELA": {"campo": [valores]}}       tabela de resultado depois da análise, só as linhas do caso e
                                                      com o campo num dos valores → T["TABELA"] (casca-2: ELEMENT
                                                      STRESSES - AREA SHELLS das áreas escolhidas)
"""
from __future__ import annotations

import json

DIR_BARRA = {"1": 1, "2": 2, "3": 3, "X": 4, "Y": 5, "Z": 6, "X Proj": 7, "Y Proj": 8, "Z Proj": 9,   # Dir da OAPI
             "Gravity": 10}


def aplicar(s, ops_json: str, T: dict) -> None:
    from System import Array, Boolean, Double, Int32, String
    ops = json.loads(ops_json) if ops_json.strip().startswith("{") else json.loads(open(ops_json).read())
    m = s.m
    T["MATRIZ_CS"] = {}
    for nome, (x, y, z, rz, ry, rx) in (ops.get("sistemas") or {}).items():
        _ok(m.CoordSys.SetCoordSys(str(nome), float(x), float(y), float(z), float(rz), float(ry), float(rx)),
            "SetCoordSys")
        r = m.CoordSys.GetTransformationMatrix(str(nome), Array[Double]([0.0] * 9))
        _ok(r[0], "CoordSys.GetTransformationMatrix")
        T["MATRIZ_CS"][str(nome)] = [float(v) for v in r[1]]
    if ops.get("sistemas"):
        s._mapa = None
        T["COORD_SYS"] = s.tabela("COORDINATE SYSTEMS")
    for no, (a, b, c) in (ops.get("eixos_no") or {}).items():
        _ok(m.PointObj.SetLocalAxes(str(no), float(a), float(b), float(c), s.S.eItemType.Objects), "SetLocalAxes")
    for no, r in (ops.get("restr") or {}).items():
        _ok(m.PointObj.SetRestraint(str(no), Array[Boolean]([bool(x) for x in r]), s.S.eItemType.Objects)[0],
            "SetRestraint")
    for no, pat, v, cs in ops.get("carga_no") or []:
        _ok(m.PointObj.SetLoadForce(str(no), str(pat), Array[Double]([float(x) for x in v]), False, str(cs),
                                    s.S.eItemType.Objects)[0], "SetLoadForce")
    for f, pat, tipo, d, d1, d2, v1, v2, cs, *mt in ops.get("carga_barra") or []:   # erros-27 (dist. relativas)
        mt = int(mt[0]) if mt else 1                       # erros-37: 2 = momento
        if tipo == "dist":
            r = m.FrameObj.SetLoadDistributed(str(f), str(pat), mt, DIR_BARRA[d], float(d1), float(d2), float(v1),
                                              float(v2), str(cs), True, False, s.S.eItemType.Objects)
        else:
            r = m.FrameObj.SetLoadPoint(str(f), str(pat), mt, DIR_BARRA[d], float(d1), float(v1), str(cs), True, False,
                                        s.S.eItemType.Objects)
        _ok(r[0] if isinstance(r, tuple) else r, "FrameObj.SetLoad")
    if ops.get("sistemas"):                                # como o SAP2000 grava as cargas no sistema (erros-26)
        s._mapa = None
        T["JOINT_LOADS"] = s.tabela("JOINT LOADS - FORCE")
    for no, (k, local) in (ops.get("mola_no") or {}).items():
        r = m.PointObj.SetSpring(str(no), Array[Double]([float(x) for x in k]), s.S.eItemType.Objects, bool(local),
                                 True)
        _ok(r[0] if isinstance(r, tuple) else r, "SetSpring")
    for f, tipo, k, d in ops.get("mola_linha") or []:        # erros-38: mola de linha (Line Spring)
        r = m.FrameObj.SetSpring(str(f), 1, float(k), int(tipo), "", 1, int(d), 0.0, Array[Double]([0.0] * 3), 0.0,
                                 True, "Local", s.S.eItemType.Objects)
        _ok(r[0] if isinstance(r, tuple) else r, "FrameObj.SetSpring")
    if ops.get("mola_linha"):
        s._mapa = None
        T["TABELAS_MOLA"] = {k: s.tabela(k) for k in s._chaves() if "SPRING" in k}
    for no, pat, v, cs in ops.get("recalque") or []:
        r = m.PointObj.SetLoadDispl(str(no), str(pat), Array[Double]([float(x) for x in v]), False, str(cs),
                                    s.S.eItemType.Objects)
        _ok(r[0] if isinstance(r, tuple) else r, "SetLoadDispl")
    for lk in ops.get("links") or []:
        k = lk["k"]
        dof = [x is not None for x in k]
        fixo = [x is True for x in k]
        ke = [float(x) if x not in (None, True) else 0.0 for x in k]
        prop = "OFP_" + lk["nome"]
        r = m.PropLink.SetLinear(prop, Array[Boolean](dof), Array[Boolean](fixo), Array[Double](ke),
                                 Array[Double]([0.0] * 6), *(float(x) for x in lk.get("dj") or (0.0, 0.0)),
                                 False, False, "", "")
        _ok(r[0] if isinstance(r, tuple) else r, "PropLink.SetLinear")
        r = m.LinkObj.AddByPoint(str(lk["i"]), str(lk["j"]), "", False, prop, str(lk["nome"]))
        _ok(r[0] if isinstance(r, tuple) else r, "LinkObj.AddByPoint")
        if lk.get("ang"):
            _ok(m.LinkObj.SetLocalAxes(str(lk["nome"]), float(lk["ang"]), s.S.eItemType.Objects), "Link.SetLocalAxes")
        r = m.PropLink.GetPDelta(prop, Array[Double]([0.0] * 4))      # erros-26: parâmetros de P-Δ do link
        T.setdefault("PDELTA_LINK", {})[prop] = [int(r[0])] + [float(x) for x in r[1]]
    if ops.get("links"):                                   # como o SAP2000 grava o link (erros-26: DJ2/DJ3)
        s._mapa = None
        T["LINK_TAB"] = {k: s.tabela(k) for k in ("LINK PROPERTY DEFINITIONS 01 - GENERAL",
                                                  "LINK PROPERTY DEFINITIONS 02 - LINEAR")}
    for tipo, nome, mat, *dims in ops.get("secoes_oapi") or []:     # erros-33: forma que o .$2k ainda não grava
        fn, a = getattr(m.PropFrame, "Set" + str(tipo)), [str(nome), str(mat)] + [float(x) for x in dims]
        try:
            r = fn(*a)
        except TypeError:                                  # pythonnet: opcionais (cor, notas, GUID) explícitos
            r = fn(*a, -1, "", "")
        _ok(r[0] if isinstance(r, tuple) else r, "PropFrame.Set" + str(tipo))
    for nome, ini, fim, comp, tipo, e33, e22 in ops.get("nao_prismatica") or []:     # erros-37
        r = m.PropFrame.SetNonPrismatic(str(nome), len(ini), Array[String]([str(x) for x in ini]),
                                        Array[String]([str(x) for x in fim]), Array[Double]([float(x) for x in comp]),
                                        Array[Int32]([int(x) for x in tipo]), Array[Int32]([int(x) for x in e33]),
                                        Array[Int32]([int(x) for x in e22]))
        _ok(r[0] if isinstance(r, tuple) else r, "PropFrame.SetNonPrismatic")
    for nome, lista, ini in ops.get("auto_select") or []:      # erros-38: lista de seleção automática
        r = m.PropFrame.SetAutoSelectSteel(str(nome), len(lista), Array[String]([str(x) for x in lista]), str(ini))
        _ok(r[0] if isinstance(r, tuple) else r, "PropFrame.SetAutoSelectSteel")
    for f, sec in (ops.get("secao_barra") or {}).items():
        r = m.FrameObj.SetSection(str(f), str(sec), s.S.eItemType.Objects)
        _ok(r[0] if isinstance(r, tuple) else r, "FrameObj.SetSection")
    if ops.get("secoes_oapi"):
        s._mapa = None
        T["SECAO_TAB"] = s.tabela("FRAME SECTION PROPERTIES 01 - GENERAL")
    T["PROPS_SECAO"] = {}                         # erros-29: PropFrame.GetSectProps (A, AS2, AS3, J, I22, I33…)
    for nome in ops.get("props_secao") or []:
        r = m.PropFrame.GetSectProps(str(nome), *([0.0] * 12))
        _ok(r[0], "PropFrame.GetSectProps")
        T["PROPS_SECAO"][str(nome)] = dict(zip(("Area", "AS2", "AS3", "TorsConst", "I22", "I33", "S22", "S33", "Z22",
                                                "Z33", "R22", "R33"), (float(x) for x in r[1:13])))
    _restricoes(s, ops.get("restricoes") or [], T)
    for a in ops.get("area_oapi") or []:                    # erros-32: área de n nós criada pela OAPI
        r = m.AreaObj.AddByPoint(len(a["nos"]), Array[String]([str(x) for x in a["nos"]]), "", "None", str(a["nome"]))
        _ok(r[0] if isinstance(r, tuple) else r, "AreaObj.AddByPoint")
    for a, tipo, n1, n2, t1, t2 in ops.get("malha_area") or []:      # erros-33: malha automática da área
        r = m.AreaObj.SetAutoMesh(str(a), int(tipo), int(n1), int(n2), float(t1), float(t2))
        _ok(r[0] if isinstance(r, tuple) else r, "AreaObj.SetAutoMesh")
    for tipo, nome, pat, x, y, z in ops.get("gravidade") or []:     # erros-33: carga de gravidade (× peso)
        obj = m.FrameObj if tipo == "barra" else m.AreaObj
        r = obj.SetLoadGravity(str(nome), str(pat), float(x), float(y), float(z), True, "Global",
                               s.S.eItemType.Objects)
        _ok(r[0] if isinstance(r, tuple) else r, "SetLoadGravity")
    if ops.get("gravidade"):
        s._mapa = None
        T["GRAV_TAB"] = {k: s.tabela(k) for k in ("FRAME LOADS - GRAVITY", "AREA LOADS - GRAVITY")}
    for a, pat, dt in ops.get("temp_area") or []:
        _ok(m.AreaObj.SetLoadTemperature(str(a), str(pat), 1, float(dt), "", True, s.S.eItemType.Objects),
            "AreaObj.SetLoadTemperature")
    _pressao(s, ops, T)
    _casos_nl(s, ops.get("casos_nl") or [], T)
    for a, ang in (ops.get("eixos_area") or {}).items():         # erros-36: ângulo do eixo local da área
        r = m.AreaObj.SetLocalAxes(str(a), float(ang), s.S.eItemType.Objects)
        _ok(r[0] if isinstance(r, tuple) else r, "AreaObj.SetLocalAxes")
    if ops.get("eixos_area"):
        s._mapa = None
        T["EIXOS_AREA_TAB"] = s.tabela("AREA LOCAL AXES ASSIGNMENTS 1 - TYPICAL")
    for a, v in (ops.get("mod_area") or {}).items():
        r = m.AreaObj.SetModifiers(str(a), Array[Double]([float(x) for x in v]), s.S.eItemType.Objects)
        _ok(r[0] if isinstance(r, tuple) else r, "AreaObj.SetModifiers")
    if ops.get("temp_area") or ops.get("mod_area"):
        s._mapa = None
        T["TAB_AREA"] = {k: s.tabela(k) for k in s._chaves() if k.startswith("AREA") and ("LOAD" in k or "MODIF" in k)}
    if ops.get("malha_area"):
        s._mapa = None
        T["MALHA_AREA_TAB"] = s.tabela("AREA AUTO MESH ASSIGNMENTS")
    if ops.get("pontos_area"):                             # erros-32: como o SAP2000 leu a área (nós)
        T["PONTOS_AREA"] = {a: [str(x) for x in m.AreaObj.GetPoints(str(a), 0, Array[String]([]))[2]]
                            for a in ops["pontos_area"]}
        s._mapa = None
        T["AREA_TAB"] = s.tabela("CONNECTIVITY - AREA")
    for f, (auto, l1, l2, rz) in (ops.get("offsets") or {}).items():          # erros-37: end length offsets
        r = m.FrameObj.SetEndLengthOffset(str(f), bool(auto), float(l1), float(l2), float(rz), s.S.eItemType.Objects)
        _ok(r[0] if isinstance(r, tuple) else r, "FrameObj.SetEndLengthOffset")
    from testes.sap_oapi_eixos import aplicar as _eixos                # erros-42: eixos avançados de barra
    _eixos(s, ops, T)
    if ops.get("tabelas_com"):
        s._mapa = None
        T["TABELAS_COM"] = {k: s.tabela(k) for k in s._chaves() if any(x in k for x in ops["tabelas_com"])}
    if ops.get("tabelas_modelo"):
        s._mapa = None
        T["TABELAS_MODELO"] = {k: s.tabela(k) for k in ops["tabelas_modelo"]}
    T["MATRIZ_NO"] = {}
    for no in ops.get("matriz_no") or []:
        r = m.PointObj.GetTransformationMatrix(str(no), Array[Double]([0.0] * 9), True)
        _ok(r[0], "GetTransformationMatrix")
        T["MATRIZ_NO"][str(no)] = [float(x) for x in r[1]]


def _pressao(s, ops: dict, T: dict) -> None:
    """erros-39: padrões de nós (Joint Patterns) e pressão de superfície nas áreas."""
    m = s.m
    for pad, vals in (ops.get("padrao_nos") or {}).items():
        _ok(m.PatternDef.SetPattern(str(pad)), "PatternDef.SetPattern")
        for no, v in vals.items():
            r = m.PointObj.SetPatternByXYZ(str(no), str(pad), 0.0, 0.0, 0.0, float(v), s.S.eItemType.Objects, 0, True)
            _ok(r[0] if isinstance(r, tuple) else r, "PointObj.SetPatternByXYZ")
    for a, pat, face, v, pn in ops.get("pressao_area") or []:
        r = m.AreaObj.SetLoadSurfacePressure(str(a), str(pat), int(face), float(v), str(pn or ""), False,
                                             s.S.eItemType.Objects)
        _ok(r[0] if isinstance(r, tuple) else r, "AreaObj.SetLoadSurfacePressure")
    for f, pat, tipo, v, pn in ops.get("temp_barra") or []:
        if tipo == "temp":
            r = m.FrameObj.SetLoadTemperature(str(f), str(pat), 1, float(v), pn or "", False, s.S.eItemType.Objects)
        else:
            r = m.FrameObj.SetLoadStrain(str(f), str(pat), int(tipo[6:] or 1), float(v), False, str(pn or ""),
                                         s.S.eItemType.Objects)
        _ok(r[0] if isinstance(r, tuple) else r, "FrameObj.SetLoad" + tipo)
    if ops.get("temp_barra"):
        s._mapa = None
        T["TEMP_TAB"] = {k: s.tabela(k) for k in ("FRAME LOADS - TEMPERATURE", "FRAME LOADS - STRAIN",
                                                  "JOINT PATTERN ASSIGNMENTS")}
    for a, pat, v, d, cs in ops.get("unif_area") or []:
        r = m.AreaObj.SetLoadUniform(str(a), str(pat), float(v), int(d), False, str(cs), s.S.eItemType.Objects)
        _ok(r[0] if isinstance(r, tuple) else r, "AreaObj.SetLoadUniform")
    if ops.get("pressao_area") or ops.get("padrao_nos") or ops.get("unif_area"):
        s._mapa = None
        T["PRESSAO_TAB"] = {k: s.tabela(k) for k in s._chaves() if "PATTERN" in k or k.startswith("AREA LOADS")
                            or k.startswith("AREA LOCAL AXES")}


def _casos_nl(s, lista: list, T: dict) -> None:
    """erros-39: casos estáticos não lineares (com caso inicial e P-Δ), lineares com a rigidez do fim de um não linear
    e com estágios (StaticNonlinearStaged) sobre casos que o .$2k já criou."""
    from System import Array, Boolean, Double, Int32, String
    lc = s.m.LoadCases
    for c in lista:
        nome, tipo = str(c["nome"]), c.get("tipo", "nl")
        obj = lc.StaticLinear if tipo == "lin" else lc.StaticNonlinearStaged if tipo == "estagios" else \
            lc.StaticNonlinear
        _ok(obj.SetCase(nome), "SetCase")
        if c.get("inicial"):
            _ok(obj.SetInitialCase(nome, str(c["inicial"])), "SetInitialCase")
        if tipo != "lin":
            _ok(obj.SetGeometricNonlinearity(nome, 1 if c.get("pdelta") else 0), "SetGeometricNonlinearity")
        if c.get("tol"):                                   # erros-43: tolerância de convergência (padrão 1e-4)
            _ok(obj.SetSolControlParameters(nome, 200, 50, 10, 100, float(c["tol"]), False, 0.01, 20, 0.1, 1.618),
                "SetSolControlParameters")
        if tipo != "estagios":
            ps = c.get("cargas") or []
            r = obj.SetLoads(nome, len(ps), Array[String](["Load"] * len(ps)), Array[String]([str(p) for p, _ in ps]),
                             Array[Double]([float(f) for _, f in ps]))
            _ok(r[0] if isinstance(r, tuple) else r, "SetLoads")
            continue
        ests = c["estagios"]
        n = len(ests)
        r = obj.SetStageDefinitions_2(nome, n, Array[Double]([1.0] * n), Array[Boolean]([True] * n),
                                      Array[String]([""] * n), Array[String]([""] * n))
        _ok(r[0] if isinstance(r, tuple) else r, "SetStageDefinitions_2")
        for k, ops in enumerate(ests, start=1):
            r = obj.SetStageData_2(nome, k, len(ops), Array[Int32]([int(o[0]) for o in ops]),
                                   Array[String]([str(o[1]) for o in ops]), Array[String]([str(o[2]) for o in ops]),
                                   Array[Double]([0.0] * len(ops)), Array[String]([str(o[3]) for o in ops]),
                                   Array[String]([str(o[4]) for o in ops]), Array[Double]([float(o[5]) for o in ops]))
            _ok(r[0] if isinstance(r, tuple) else r, "SetStageData_2")
    if lista:
        s._mapa = None
        T["CASOS_TAB"] = {k: s.tabela(k) for k in s._chaves() if "CASE" in k and "COMBINATION" not in k}


def _restricoes(s, lista: list, T: dict) -> None:
    """Body/Diaphragm de terceiros criados pela OAPI (erros-31): o .$2k vai sem eles."""
    from System import Array, Boolean
    m = s.m
    for c in lista:
        if c["tipo"] == "Body":
            r = m.ConstraintDef.SetBody(str(c["nome"]), Array[Boolean]([bool(x) for x in c["gdl"]]), "Global")
        else:
            r = m.ConstraintDef.SetDiaphragm(str(c["nome"]), getattr(s.S.eConstraintAxis, {"Auto": "AutoAxis"}.get(
                c.get("eixo", "Auto"), c.get("eixo", "Auto"))), "Global")
        _ok(r[0] if isinstance(r, tuple) else r, "ConstraintDef.Set" + c["tipo"])
        for no in c["nos"]:
            r = m.PointObj.SetConstraint(str(no), str(c["nome"]), s.S.eItemType.Objects, False)
            _ok(r[0] if isinstance(r, tuple) else r, "PointObj.SetConstraint")
    if lista:
        s._mapa = None
        T["RESTR_TAB"] = {k: s.tabela(k) for k in s._chaves() if "CONSTRAINT" in k}


INTERFACE_ACO = {"AISC 360-16": "AISC360_16", "AISC 360-22": "AISC360_22", "AISC-ASD89": "AISC_ASD89",
                 "API RP2A-WSD2014": "API_RP2A_WSD2014"}


def overwrites(s, ops_json: str, codigo: str, T: dict) -> None:
    """Sobrescritas do dimensionamento de aço pela OAPI (o código já escolhido): item da tabela de SetOverwrite do
    SAP2000 (ex.: AISC 360-16: 18–20 = XLMajor/XLMinor/XLLTB, 21–25 = K1/K2/KLTB, 26–27 = Cm, 28 = Cb)."""
    ops = json.loads(ops_json) if ops_json.strip().startswith("{") else json.loads(open(ops_json).read())
    ds = getattr(s.m.DesignSteel, INTERFACE_ACO[codigo])
    _preferencias(s, ds, ops, codigo, T)
    if ops.get("sondar_overwrite"):                    # item da OAPI → campo da tabela (valor 0,5 + item/1000)
        f, i0, i1 = ops["sondar_overwrite"]
        T["SONDA"] = {}
        for it in range(int(i0), int(i1) + 1):
            T["SONDA"][it] = int(ds.SetOverwrite(str(f), it, 0.5 + it / 1000, s.S.eItemType.Objects))
        s._mapa = None
        T["OVERWRITES"] = {k: s.tabela(k) for k in s._chaves() if k.startswith("OVERWRITES - STEEL")}
        return
    if ops.get("ler_overwrite"):                       # erros-29: sobrescritas lidas do .$2k (GetOverwrite)
        T["GET_OVERWRITE"] = {}
        for f, item in ops["ler_overwrite"]:
            r = ds.GetOverwrite(str(f), int(item), 0.0, False)
            T["GET_OVERWRITE"][f"{f}/{item}"] = [int(r[0]), float(r[1]), bool(r[2])]
        s._mapa = None
        T["OVERWRITES"] = {k: s.tabela(k) for k in s._chaves() if k.startswith("OVERWRITES - STEEL")}
    if not ops.get("overwrite_aco"):
        return
    for f, item, v in ops["overwrite_aco"]:
        _ok(ds.SetOverwrite(str(f), int(item), float(v), s.S.eItemType.Objects), "DesignSteel.SetOverwrite")
    s._mapa = None
    T["OVERWRITES"] = {k: s.tabela(k) for k in s._chaves() if k.startswith("OVERWRITES - STEEL")}


def _preferencias(s, ds, ops: dict, codigo: str, T: dict) -> None:
    """erros-32: "preferencia_aco": [[item, valor]] → SetPreference; "ler_pref": [i0, i1] → GetPreference de cada
    item em T["GET_PREF"]; com qualquer dos dois, T["PREF_TAB"] = a tabela PREFERENCES - STEEL DESIGN do código."""
    for item, v in ops.get("preferencia_aco") or []:
        _ok(ds.SetPreference(int(item), float(v)), "DesignSteel.SetPreference")
    if ops.get("ler_pref"):
        i0, i1 = ops["ler_pref"]
        T["GET_PREF"] = {it: [float(x) for x in ds.GetPreference(it, 0.0)] for it in range(int(i0), int(i1) + 1)}
    if ops.get("preferencia_aco") or ops.get("ler_pref"):
        s._mapa = None
        T["PREF_TAB"] = s.tabela("PREFERENCES - STEEL DESIGN - " + codigo)


def coincidentes_ligados(erro: str, ops_json: str) -> bool:
    """O aviso "par(es) de nós coincidentes (não ligados entre si): 2=3, …" fala só de pares que os links da OAPI
    ligam? Então o modelo que vai ao SAP2000 os terá ligados (o validador do runner pode deixar passar)."""
    if "nós coincidentes" not in erro or ":" not in erro.split("coincidentes", 1)[1]:
        return False
    ops = json.loads(ops_json) if ops_json.strip().startswith("{") else json.loads(open(ops_json).read())
    ligados = {frozenset((str(lk["i"]), str(lk["j"]))) for lk in ops.get("links") or []}
    pares = [frozenset(p.strip().split("=")) for p in erro.rsplit(":", 1)[1].split(",") if "=" in p]
    return bool(pares) and all(p in ligados for p in pares) and "…" not in erro


def apoio_pela_oapi(erro: str, ops_json: str) -> bool:
    """"nenhum apoio definido" num .$2k cujo apoio a OAPI cria (restr) — erros-27: o nó do chão de um link fica
    sem barra, e o apoio num nó sem barra o validador do runner não manda pelo arquivo."""
    if erro != "modelo: nenhum apoio definido":
        return False
    ops = json.loads(ops_json) if ops_json.strip().startswith("{") else json.loads(open(ops_json).read())
    return any(any(r) for r in (ops.get("restr") or {}).values())


def tabelas_resultado(s, ops_json: str, T: dict, casos: set) -> None:
    """Tabelas de resultado pedidas em "tabelas" (filtradas pelo caso e pelos valores de um campo)."""
    ops = json.loads(ops_json) if ops_json.strip().startswith("{") else json.loads(open(ops_json).read())
    def chave(v):                                          # 349, "349" e 349.0 (a tabela dá float) são o mesmo
        try:
            return f"{float(v):g}"
        except (TypeError, ValueError):
            return str(v)
    for nome, filtro in (ops.get("tabelas") or {}).items():
        quer = {c: {chave(v) for v in vs} for c, vs in (filtro or {}).items()}
        T[nome] = [x for x in s.tabela(nome) if x.get("OutputCase") in casos
                   and all(chave(x.get(c)) in vs for c, vs in quer.items())]


def _ok(r, nome: str) -> None:
    if r != 0:
        raise RuntimeError(f"OAPI {nome} devolveu {r}")
