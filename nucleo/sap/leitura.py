"""Leitura do .$2k / tabelas do SAP2000 para o ModeloSAP."""
from __future__ import annotations
from nucleo.sap import convencao_insercao as CI
from pathlib import Path
import numpy as np
from nucleo.leitor_s2k import ler_tabelas
from nucleo.sap.constantes import G_SAP, MODS, MODS_BARRA_SAP
from nucleo.edicao.constantes import GEOMETRIA
from nucleo.sap.modelo_sap import CargaBarra, CargaPonto, ModeloSAP, Padrao, _Rotulos, _geometria, _sim, _unidades
from nucleo.sap.areas_sap import _areas_nativas, _cargas_de_area
from nucleo.sap.conferencia import _cargas_geradas, _conferir_modelo, _direcao, _distancias, _ler_links
from nucleo.sap.leitura_casos import casos_e_combinacoes, tabelas_proprias   # r49: divisão do arquivo


def ler_sap(caminho: str | Path, distribuicao_borda_livre: str = "canto", gerar_automaticas: bool = True,
            progresso=None) -> ModeloSAP:
    """.$2k / .s2k (texto) ou .sdb (pelo SAP2000 instalado, numa instância própria e oculta). progresso(k, n, etapa):
    leitura das tabelas até 80 %, montagem do modelo no fim. Coletor de lixo cíclico parado na leitura (nucleo.sem_gc:
    milhões de dicts novos, nada para soltar — rodada 6 de tempo)."""
    from nucleo.sem_gc import sem_gc
    with sem_gc():
        return _ler_sap(caminho, distribuicao_borda_livre, gerar_automaticas, progresso)


def _ler_sap(caminho, distribuicao_borda_livre, gerar_automaticas, progresso) -> ModeloSAP:
    if str(caminho).lower().endswith(".sdb"):
        from nucleo.sap_api import ler_sdb
        T = ler_sdb(caminho)
    else:
        T = ler_tabelas(caminho, None if progresso is None else lambda k, n, e: progresso(0.8 * k / max(n, 1), 1, e))
        if gerar_automaticas and _tem_automaticas(T):
            # vento/sismo automáticos só existem dentro do SAP2000: se ele estiver instalado, lê por ele (cópia)
            from nucleo import sap_api
            if sap_api.disponivel():
                try:
                    T = sap_api.ler_com_cargas_geradas(caminho)
                except Exception as e:   # noqa: BLE001 — o SAP2000 às vezes não abre um .$2k; fica a leitura do texto
                    T["@AVISO"] = [{"texto": f"o SAP2000 não gerou as cargas automáticas ({type(e).__name__})"}]
    if progresso is not None:
        progresso(0.8, 1, "Montando o modelo")
    return modelo_de_tabelas(T, caminho, distribuicao_borda_livre)


def _tem_automaticas(T: dict) -> bool:
    return any(str(r.get("AutoLoad", "None") or "None") not in ("None", "") for r in T.get("LOAD PATTERN DEFINITIONS", []))


def modelo_de_tabelas(T: dict, caminho: str | Path = "", distribuicao_borda_livre: str = "canto") -> ModeloSAP:
    fF, fL, unid = _unidades(T)
    tensao, avisos = fF / fL ** 2, []

    def aviso(txt):
        if txt not in avisos:
            avisos.append(txt)

    for r in T.get("@AVISO", []):
        aviso(r["texto"])
    # modelo vazio (projeto novo gravado sem nada) não tem essas tabelas
    T = {**{k: [] for k in ("JOINT COORDINATES", "MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES",
                            "FRAME SECTION PROPERTIES 01 - GENERAL", "CONNECTIVITY - FRAME", "FRAME SECTION ASSIGNMENTS",
                            "LOAD PATTERN DEFINITIONS")}, **T}
    # nós
    rj = _Rotulos([r["Joint"] for r in T["JOINT COORDINATES"]])
    juntas = {}
    for r in T["JOINT COORDINATES"]:
        if "GlobalX" in r:
            p = (r["GlobalX"], r["GlobalY"], r["GlobalZ"])
        else:
            if str(r.get("CoordSys", "GLOBAL")).upper() != "GLOBAL" or str(r.get("CoordType", "Cartesian")) != "Cartesian":
                raise NotImplementedError(f"nó {r['Joint']}: coordenadas em {r.get('CoordSys')}/{r.get('CoordType')} "
                                          "sem GlobalX/Y/Z")
            p = (r["XorR"], r["Y"], r["Z"])
        juntas[rj(r["Joint"])] = np.array(p, float) * fL
    restr = {rj(r["Joint"]): tuple(_sim(r[k]) for k in ("U1", "U2", "U3", "R1", "R2", "R3"))
             for r in T.get("JOINT RESTRAINT ASSIGNMENTS", [])}
    restr = {j: r for j, r in restr.items() if any(r)}
    links, props_link, rotulos_link = _ler_links(T, rj, fF, fL, aviso)

    # materiais e seções
    mats = {}
    for r in T["MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES"]:
        if "E1" not in r:
            continue
        mats[r["Material"]] = dict(E=r["E1"] * tensao, nu=r.get("U12", 0.3), gama=r.get("UnitWeight", 0.0) * fF / fL ** 3)
        if "UnitMass" in r:                                 # N·s²/mm⁴; só guarda se não for γ/g
            mu, g = float(r["UnitMass"]) * fF / fL ** 4, mats[r["Material"]]["gama"] / G_SAP
            if abs(mu - g) > 1e-6 * max(abs(g), 1e-30):
                mats[r["Material"]]["massa"] = mu
    for r in T.get("MATERIAL PROPERTIES 03A - STEEL DATA", []):
        if r["Material"] in mats:
            mats[r["Material"]].update(Fy=r["Fy"] * tensao, Fu=r["Fu"] * tensao)
    dim = {**{k: 1 for k in ("t3", "t2", "tf", "tw", "t2b", "tfb", "FilletRadius", "CGOffset3", "CGOffset2", "R33",
                             "R22", "EccV2", "EccV3", "PNAOffset3", "PNAOffset2", "dis")},
           **{k: 2 for k in ("Area", "AS2", "AS3")}, **{k: 4 for k in ("I33", "I22", "I23", "TorsConst")},
           **{k: 3 for k in ("S33Top", "S33Bot", "S22Left", "S22Right", "S33", "S22", "Z33", "Z22")}, "Cw": 6}
    secoes = {}
    for r in T["FRAME SECTION PROPERTIES 01 - GENERAL"]:
        s = dict(r)
        for k, e in dim.items():
            if isinstance(s.get(k), float):
                s[k] *= fL ** e
        secoes[r["SectionName"]] = s
    for r in T.get("OPENSEES INTERFACE - SECOES", []):     # propriedades exatas gravadas pelo programa
        s = dict(r)
        for k in GEOMETRIA:                     # geometria do perfil: JSON (antes: repr do Python)
            if isinstance(s.get(k), str):
                s[k] = _geometria(s[k])
                if s[k] is None:
                    s.pop(k)
        for k, e in dim.items():
            if isinstance(s.get(k), float):
                s[k] *= fL ** e
        for k in ("FromFile", "SectInFile", "FileName"):   # perfil da biblioteca do SAP2000 (HSS da AISC): o SAP2000
            if k in secoes.get(r["SectionName"], {}) and k not in s:      # usa as tabeladas — sem isto o tubo virava
                s[k] = secoes[r["SectionName"]][k]          # o círculo exato ao reabrir (A −0,3 %; 24/dez)
        secoes[r["SectionName"]] = s
    from nucleo.edicao.secoes import normalizar_como_sap
    for s in secoes.values():                               # cortante e tubo como o SAP2000 recalcula (20/dez)
        normalizar_como_sap(s)
    from nucleo.sap.nao_prismatica import ler as _nao_prismatica      # seções Nonprismatic (erros-37)
    _nao_prismatica(T, secoes, aviso)

    # barras — seção "None" no SAP2000 = objeto sem propriedade, fora da análise: sai do modelo (com cargas, rótulas…)
    nulas = {str(r["Frame"]) for r in T.get("FRAME SECTION ASSIGNMENTS", []) if str(r.get("AnalSect")) == "None"}
    if nulas:
        T = {k: [r for r in v if str(r.get("Frame", r.get("ObjectLabel") if r.get("ObjectType") == "Frame" else None))
                 not in nulas] for k, v in T.items()}
        aviso(f"{len(nulas)} barra(s) com seção None (o SAP2000 não as analisa) descartada(s): {', '.join(sorted(nulas)[:6])}")
    rf = _Rotulos([r["Frame"] for r in T["CONNECTIVITY - FRAME"]])
    barras = {}
    for r in T["CONNECTIVITY - FRAME"]:
        try:
            barras[rf(r["Frame"])] = dict(i=rj(r["JointI"]), j=rj(r["JointJ"]), rel_i=(), rel_j=(), cardinal=10)
        except KeyError as e:
            raise ValueError(f"barra {r['Frame']}: nó {e.args[0]} não existe em JOINT COORDINATES") from None
        if _sim(r.get("IsCurved", "No")):
            aviso("barras curvas lidas como retas")
    for r in T["FRAME SECTION ASSIGNMENTS"]:
        if r["AnalSect"] not in secoes:
            raise ValueError(f"barra {r['Frame']}: seção '{r['AnalSect']}' não existe em FRAME SECTION PROPERTIES")
        barras[rf(r["Frame"])]["secao"] = r["AnalSect"]
    for r in T.get("FRAME RELEASE ASSIGNMENTS 1 - GENERAL", []):
        b = barras[rf(r["Frame"])]
        b["rel_i"] = tuple(k for k in ("PI", "V2I", "V3I", "TI", "M2I", "M3I") if _sim(r.get(k)))
        b["rel_j"] = tuple(k for k in ("PJ", "V2J", "V3J", "TJ", "M2J", "M3J") if _sim(r.get(k)))
    for r in T.get("FRAME RELEASE ASSIGNMENTS 2 - PARTIAL FIXITY", []):
        b = barras[rf(r["Frame"])]
        mola = _molas_parciais(r, b["rel_i"] + b["rel_j"], fF, fL)
        if mola:
            b["mola"] = mola
    for r in T.get("FRAME INSERTION POINT ASSIGNMENTS", []):
        b = barras[rf(r["Frame"])]
        b["cardinal"] = int(float(str(r["CardinalPt"]).split()[0]))   # "8 (Top Center)" ou 8
        # deslocamentos de nó (joint offsets): o SAP2000 grava JtOffsetXI/YI/ZI…J; em CoordSys=Local X, Y, Z = 1, 2, 3
        oi = [float(r.get(f"JtOffset{k}I", 0) or 0) * fL for k in "XYZ"]
        oj = [float(r.get(f"JtOffset{k}J", 0) or 0) * fL for k in "XYZ"]
        if any(abs(v) > 1e-9 for v in oi + oj):
            b["jt_off"] = {"sis": "Local" if str(r.get("CoordSys", "GLOBAL")).lower() == "local" else "GLOBAL",
                           "i": oi, "j": oj}
        if not _sim(r.get("Transform", "Yes")):
            aviso("ponto de inserção sem 'Transform' lido como com 'Transform'")
    for r in T.get("FRAME LOCAL AXES ASSIGNMENTS 1 - TYPICAL", []):
        barras[rf(r["Frame"])]["ang"] = float(r.get("Angle", 0.0) or 0.0)
    from nucleo.sap.eixos_avancados import ler as _ler_eixos_av        # erros-42: antes ignorados com aviso
    _ler_eixos_av(T, barras, juntas, rf, rj, aviso)
    from nucleo.sap.offsets_barra import ler as _ler_offsets           # end offsets (erros-37; antes ignorados)
    _ler_offsets(T, barras, rf, fL)
    from nucleo.sap.molas_linha import ler as _ler_molas_linha         # mola de linha (erros-38; antes ignorada)
    _ler_molas_linha(T, barras, rf, fF, fL, aviso)
    for r in T.get("FRAME AUTO MESH ASSIGNMENTS", []):
        if not (_sim(r.get("AutoMesh", "Yes")) and _sim(r.get("AtJoints", "Yes"))):
            barras[rf(r["Frame"])]["malha_nos"] = False
        if _sim(r.get("AutoMesh", "Yes")) and _sim(r.get("AtFrames", "No")):   # erros-42: nucleo/sap/cruzamentos
            barras[rf(r["Frame"])]["malha_cruz"] = True
        div = (int(float(r.get("NumSegments", 0) or 0)), float(r.get("MaxLength", 0) or 0) * fL)
        if _sim(r.get("AutoMesh", "Yes")) and (div[0] > 1 or div[1] > 0):   # erros-41: onde o SAP2000 concentra a massa
            barras[rf(r["Frame"])]["malha_div"] = div
    for r in T.get("FRAME PROPERTY MODIFIERS", []):
        mods = {k: float(r[c]) for k, ks in zip(MODS, MODS_BARRA_SAP) for c in (ks, k)      # nome do SAP2000 ou
                if c in r and abs(float(r[c]) - 1) > 1e-12}                                 # o antigo daqui
        if mods:
            barras[rf(r["Frame"])]["mod"] = mods
    if CI.precisa_traduzir(T):            # ponto de inserção/ângulo do SAP2000 → convenção do OpenFriM (19/dez)
        CI.de_sap(barras, secoes)
    grupos = {}
    for r in T.get("GROUPS 2 - ASSIGNMENTS", []):
        if r["ObjectType"] == "Frame":
            grupos.setdefault(r["GroupName"], []).append(rf(r["ObjectLabel"]))

    m = ModeloSAP(juntas, restr, barras, secoes, mats, {}, {}, grupos,
                  (T.get("PREFERENCES - STEEL DESIGN - AISC 360-16") or [{}])[0], str(caminho))
    m.rotulos = {"juntas": rj.nomes, "barras": rf.nomes, "links": rotulos_link}
    m.links, m.props_link = links, props_link
    m.unidades_origem = unid
    m.avisos = avisos
    from nucleo import apoio_local as _AL                 # eixos locais de nó: apoio inclinado (erros-25)
    _AL.ler(m, T, rj, aviso)
    from nucleo.sap.aceleracao import ler as _ler_massas_no      # massas adicionais de nó (erros-41)
    _ler_massas_no(m, T, rj, fF, fL, aviso)
    from nucleo.normas import sobrescritas as _SO         # OVERWRITES - STEEL DESIGN (erros-28)
    _SO.ler(m, T, rf, aviso)

    # padrões e cargas
    m.padroes = {r["LoadPat"]: Padrao(r["LoadPat"], r.get("SelfWtMult", 0.0), tipo=str(r.get("DesignType", "") or ""))
                 for r in T["LOAD PATTERN DEFINITIONS"]}
    auto = [r["LoadPat"] for r in T["LOAD PATTERN DEFINITIONS"] if str(r.get("AutoLoad", "None") or "None") not in ("None", "")]
    geradas = {r["LoadPat"] for r in T.get("@CARGAS GERADAS - BARRAS", []) + T.get("@CARGAS GERADAS - NOS", [])}
    auto = [p for p in auto if p not in geradas]
    if auto:
        aviso(f"{len(auto)} padrão(ões) com carga automática do SAP2000 (vento/sismo: "
              f"{', '.join(sorted({str(r.get('AutoLoad')) for r in T['LOAD PATTERN DEFINITIONS'] if r['LoadPat'] in auto}))}) "
              f"não são gerados pelo programa — ficam só com as cargas atribuídas à mão: {', '.join(auto[:6])}"
              f"{'…' if len(auto) > 6 else ''}")
    jl = T.get("JOINT LOADS - FORCE", [])
    from nucleo import sistemas_coord as _SC                      # sistemas nomeados (erros-26)
    sis = _SC.ler(T) if jl or T.get("FRAME LOADS - DISTRIBUTED") or T.get("FRAME LOADS - POINT") \
        or T.get("JOINT LOADS - GROUND DISPLACEMENT") else {}
    for cs in dict.fromkeys(r.get("CoordSys", "GLOBAL") for r in jl):   # cada sistema uma vez, na ordem (rodada 8)
        if str(cs).upper() not in ("GLOBAL", "LOCAL", *sis):    # cilíndrico/esférico ou sem definição
            aviso(f"carga nodal em sistema {cs} lida como global")
    if jl:                                       # em lote (18/dez, 100 mil no modelo grande): as mesmas contas
        FF = np.array([[float(g("F1", 0.0)), float(g("F2", 0.0)), float(g("F3", 0.0)), float(g("M1", 0.0)),
                        float(g("M2", 0.0)), float(g("M3", 0.0))] for g in (r.get for r in jl)], float)
        FF[:, :3] *= fF
        FF[:, 3:] *= fF * fL
        for r, F in zip(jl, FF):
            j = rj(r["Joint"])
            cs = str(r.get("CoordSys", "GLOBAL")).upper()
            if m.eixos_no and cs == "LOCAL":
                F = _AL.para_global(m, j, F, "Local")
            elif cs in sis:
                F = _SC.para_global(sis, cs, F)
            m.padroes[r["LoadPat"]].nos.append((j, F.copy()))
    for r in T.get("FRAME LOADS - DISTRIBUTED", []):
        f = rf(r["Frame"])
        if r.get("Type") == "Moment":                 # erros-37: forças de mesmo trabalho (nucleo/sap/momento_distribuido)
            from nucleo.sap.momento_distribuido import ler as _momento_dist
            _momento_dist(m, f, r, float(np.linalg.norm(juntas[barras[f]["j"]] - juntas[barras[f]["i"]])), fF, fL,
                          aviso, sis)
            continue
        d = _direcao(m, f, r, aviso, sis)
        if d is None:
            continue
        L = float(np.linalg.norm(juntas[barras[f]["j"]] - juntas[barras[f]["i"]]))
        a, b = _distancias(r, L, fL, "AbsDistA", "RelDistA"), _distancias(r, L, fL, "AbsDistB", "RelDistB")
        vet, fator = d
        m.padroes[r["LoadPat"]].barras.append(
            CargaBarra(f, vet, [(a, b, r["FOverLA"] * fF / fL * fator, r["FOverLB"] * fF / fL * fator)]))
    from nucleo.molas_no import gdl_com_mola                       # recalque em GDL com mola: pela mola (erros-16)
    com_mola = gdl_com_mola(T, rj) if T.get("JOINT LOADS - GROUND DISPLACEMENT") else set()
    for r in T.get("JOINT LOADS - GROUND DISPLACEMENT", []):
        j = rj(r["Joint"])
        cs = str(r.get("CoordSys", "GLOBAL")).upper()
        U = np.array([float(r.get(k, 0.0) or 0.0) for k in ("U1", "U2", "U3", "R1", "R2", "R3")])
        U[:3] *= fL
        if cs in sis:                            # sistema nomeado → globais, como a carga nodal (erros-46: era global)
            U, cs = _SC.para_global(sis, cs, U), "GLOBAL"
        elif cs not in ("GLOBAL", "LOCAL"):
            aviso(f"recalque em sistema {r.get('CoordSys')} lido como global")
        if _AL.eixos(m, j) is not None:          # eixos locais do nó (erros-26): nas direções locais presas/com mola
            U, livres = _AL.recalque_local(m, j, U, cs, {g for jj, g in com_mola if jj == j})
        else:
            livres = [k for k in range(6) if abs(U[k]) > 0 and not restr.get(j, (False,) * 6)[k]
                      and (j, k) not in com_mola]
            U[livres] = 0.0
        if livres:
            aviso("recalque em grau de liberdade sem apoio ignorado (no SAP2000 ele só age em apoio ou mola)")
        if np.any(U):
            m.padroes[r["LoadPat"]].recalques.append((j, U))
    from nucleo.sap.temperatura_sap import fator_padrao as _fjp        # erros-39: com joint pattern (média)
    from nucleo.sap.pressao_area import padroes_nos
    jp = padroes_nos(T, rj)
    for r in T.get("FRAME LOADS - STRAIN", []):
        comp = str(r.get("Component", "Strain11"))
        f = rf(r["Frame"])
        if comp in ("Curvature2", "Curvature3") and str(r.get("JtPattern", "None")) in ("None", ""):
            # erros-46 (SAP2000 26, bateria_sap_erros46): Curvature3 = −a2 e Curvature2 = −a3 do gradiente (α·∇T)
            k = -float(r.get("Curvature", 0.0) or 0.0) / fL
            if k:
                m.padroes[r["LoadPat"]].curvaturas.append((f, k, 0.0) if comp == "Curvature3" else (f, 0.0, k))
            continue
        if comp != "Strain11":
            aviso(f"deformação imposta '{comp}' ignorada (só a axial, Strain11, e as curvaturas 2/3 sem joint pattern "
                  "são lidas)")
            continue
        m.padroes[r["LoadPat"]].deformacoes.append((f, float(r.get("Strain", 0.0) or 0.0) * _fjp(m, jp, f, r)))
    from nucleo.sap.temperatura_sap import ler as _ler_temperatura      # ΔT uniforme → α·ΔT (erros-15)
    _ler_temperatura(m, T, rf, aviso, fL, jp)
    from nucleo.sap.limites_barra import ler as _ler_limites    # erros-42: só tração/compressão (caso não linear)
    _ler_limites(m, T, rf, fF, aviso)
    for r in T.get("FRAME LOADS - POINT", []):
        f = rf(r["Frame"])
        mom = r.get("Type") == "Moment"              # erros-37: momento concentrado (antes ignorado com aviso)
        d = _direcao(m, f, dict(r, Type="Force") if mom else r, aviso, sis)
        if d is None:
            continue
        L = float(np.linalg.norm(juntas[barras[f]["j"]] - juntas[barras[f]["i"]]))
        c = CargaPonto(f, d[0], _distancias(r, L, fL, "AbsDist", "RelDist"),
                       r["Moment"] * fF * fL if mom else r["Force"] * fF)
        (m.padroes[r["LoadPat"]].momentos if mom else m.padroes[r["LoadPat"]].pontos).append(c)
    if T.get("OPENSEES INTERFACE - SECOES DE AREA") is not None or T.get("OPENSEES INTERFACE - AREAS"):
        _areas_nativas(m, T, rj, fF, fL, aviso)                 # gravado por este programa: áreas como objetos
    else:                                            # erros-33: cascas de terceiros com rigidez, o resto como antes
        from nucleo.sap.areas_terceiros import separar
        from nucleo.sap.areas_sap import nos_das_areas
        Ta = separar(m, T, nos_das_areas(T), rj, fF, fL, aviso)
        _cargas_de_area(m, Ta, distribuicao_borda_livre, rj, fF / fL ** 2, aviso, fL)
    from nucleo.sap.cargas_extra_sap import ler as _cargas_extra    # gravidade; aviso das tabelas não lidas
    _cargas_extra(m, T, rf, aviso)
    from nucleo.sap.pressao_area import ler as _pressao             # erros-39: pressão de superfície (Joint Pattern)
    _pressao(m, T, rj, aviso, fF / fL ** 2)
    _cargas_geradas(m, T, rj, rf)

    casos_e_combinacoes(m, T, fL, aviso)

    from nucleo.sap.constraints_sap import ler as _ler_constraints     # Body/Diaphragm de terceiros (erros-31)
    m.constraints = _ler_constraints(T, rj, aviso)
    from nucleo.sap.auto_select import ler as _auto_select              # lista Auto Select (erros-38)
    _auto_select(m, T, rf, aviso)
    _conferir_modelo(m, aviso)
    tabelas_proprias(m, T, rj, rf, fF, fL, tensao, aviso)
    return m


def _molas_parciais(r: dict, liberados: tuple, fF: float, fL: float) -> dict:
    """Linha da FRAME RELEASE ASSIGNMENTS 2 - PARTIAL FIXITY → {liberação: rigidez} em N·mm/rad (giros: T, M2, M3) ou
    N/mm (P, V2, V3). Só as liberações marcadas na tabela 1 têm mola (o SAP2000 ignora as outras); 0 = rótula."""
    out = {}
    for k in liberados:
        try:
            v = float(r.get(k) or 0.0)
        except (TypeError, ValueError):
            continue
        if v > 0:
            out[k] = v * (fF * fL if k[0] in "TM" else fF / fL)
    return out
