"""Tabelas do .$2k que não cabiam em nucleo/edicao/exportar_sap.py (400 linhas — rodada 9 de organização): o texto
de um campo/linha (_v, _linha) e as tabelas das áreas (conectividade, seções de casca, cargas, diafragma/corpo) e dos
links (conectividade, propriedades, atribuição, eixos). nucleo.edicao.exportar_sap reexporta todos os nomes."""
from __future__ import annotations

import numpy as np

from nucleo.conversor_sap import GDL, ModeloSAP


def _txt(x: str) -> str:
    """Texto do campo (erros-46): entre aspas quando tem espaço de qualquer tipo (tab, \\xa0 — o leitor separa os campos
    por eles), está vazio ou começa com aspas; aspas dentro vão dobradas ("") — antes 'TUBO 1"' voltava 'TUBO 1' e
    '"abc"' voltava 'abc'. Sem espaço e sem aspas no começo, vai cru (como antes: a"b, 1/2")."""
    if x and x[0] != '"' and len(x.split()) == 1 and x.split()[0] == x:
        return x
    return '"' + x.replace('"', '""') + '"'


def _v(x) -> str:
    """Campo do .$2k; float/int/str pelo tipo exato (mesmo texto do caminho geral; 1,4 milhão no modelo grande)."""
    t = type(x)
    if t is float:
        return f"{x:.10g}"
    if t is int:
        return str(x)
    if t is str:
        return _txt(x)
    if isinstance(x, (dict, list, tuple)):         # JSON compacto (sem espaço: o leitor separa campos por espaço)
        import json
        return json.dumps(x, separators=(",", ":"), ensure_ascii=True).replace(" ", "\\u0020")  # espaço em nome
    if isinstance(x, bool):
        return "Yes" if x else "No"
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    if isinstance(x, (float, np.floating)):
        return f"{float(x):.10g}"
    return _txt(str(x))


def _linha(**kw) -> str:
    """Uma linha da tabela. tempo-58: float/int/str simples formatados aqui mesmo (o texto de _v; ~400 mil campos
    ao salvar o andaime de 11 mil barras), o resto por _v."""
    p = []
    for k, x in kw.items():
        t = type(x)
        if t is float:
            p.append(f"{k}={x:.10g}")
        elif t is int:
            p.append(f"{k}={x}")
        elif t is str and x and " " not in x and x[0] != '"' and x.isprintable() and "\xa0" not in x:
            p.append(f"{k}={x}")
        else:
            p.append(f"{k}={_v(x)}")
    return "   " + "   ".join(p)



def conectividade_area(nome, nos, J=str) -> list[str]:
    """Linhas de CONNECTIVITY - AREA como o SAP2000 26: até 4 nós na 1ª (NumJoints = todos) e os seguintes de 4 em 4
    em linhas de continuação "Area=… Joint1=…" (erros-32: com Joint5 na mesma linha o SAP2000 lia só 4 nós — o
    pentágono perdia o 5º canto e a carga de área ficava com 22/29 da área)."""
    nos = [J(j) for j in nos]
    out = [_linha(Area=nome, NumJoints=len(nos), **{f"Joint{i + 1}": j for i, j in enumerate(nos[:4])})]
    for k in range(4, len(nos), 4):
        out.append(_linha(Area=nome, **{f"Joint{i + 1}": j for i, j in enumerate(nos[k:k + 4])}))
    return out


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
    T = [("CONNECTIVITY - AREA", [ln for k, a in sorted(m.areas.items())
                                  for ln in conectividade_area(A(k), a["nos"], J)])]
    T.append(("AREA SECTION PROPERTIES", [_linha(Section=nm, Material=s["Material"], MatAngle=0, AreaType="Shell",
                                                 Type=s.get("sap_tipo") or AR.SAP_TIPO[s["tipo"]], DrillDOF="Yes",
                                                 Thickness=s["espessura"], BendThick=s["espessura"])
                                          for nm, s in m.secoes_area.items() if s["tipo"] in AR.COM_RIGIDEZ]))
    T.append(("AREA SECTION ASSIGNMENTS", [_linha(Area=A(k), Section=a["secao"] if (m.secoes_area.get(a["secao"]) or {})
                                                  .get("tipo") in AR.COM_RIGIDEZ else "None", MatProp="Default")
                                           for k, a in sorted(m.areas.items())]))
    from nucleo.casca_config import tamanho_area                # erros-33: sem esta tabela o SAP2000 analisa a
    T.append(("AREA AUTO MESH ASSIGNMENTS", [                   # área como UM elemento; o programa malha em
        _linha(Area=A(k), MeshType="Maximum Size", MeshGroup="ALL", Max1=t, Max2=t, LocalEdge="No", LocalFace="No",
               SuppEdge="No", SuppFace="No", SubMesh="No")      # elementos de lado ≤ malha
        for k, a in sorted(m.areas.items()) if (m.secoes_area.get(a["secao"]) or {}).get("tipo") in AR.COM_RIGIDEZ
        and not a.get("perfil") for t in [float(tamanho_area(m, k, a, m.malha_area))]]))
    frame, unif = [], []
    for p in m.padroes.values():
        for c in getattr(p, "areas", []):
            a = m.areas.get(c.area)
            if a is None or getattr(c, "face", None):      # erros-39: pressão de superfície na tabela própria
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
    from nucleo.sap.pressao_area import linhas_s2k as _pressao      # erros-39: SURFACE PRESSURE e Joint Patterns
    T += [(t, [_linha(**d) for d in ls]) for t, ls in _pressao(m, A, J)]
    from nucleo.sap.temperatura_area import TABELA as _TT, linhas_s2k as _temp_areas     # erros-35
    T.append((_TT, [_linha(**d) for d in _temp_areas(m, A)]))
    from nucleo.sap.modificadores_area import EIXOS as _TE, TABELA as _TM, linhas_eixos as _eixos
    from nucleo.sap.modificadores_area import linhas_s2k as _mods_area
    T.append((_TM, [_linha(**d) for d in _mods_area(m, A)]))
    T.append((_TE, [_linha(**d) for d in _eixos(m, A)]))                # erros-36: ângulo do eixo local da área
    diaf, corpo, atrib = [], [], []
    for k, a in sorted(m.areas.items()):
        tipo = (m.secoes_area.get(a["secao"]) or {}).get("tipo")
        if tipo not in AR.RESTRICAO:
            continue
        nome = f"{'DIAPH' if tipo == 'diafragma' else 'BODY'}{A(k)}"
        if tipo == "diafragma":
            diaf.append(_linha(Name=nome, CoordSys="GLOBAL", Axis="Auto", MultiLevel="No"))
        else:
            corpo.append(_linha(Name=nome, CoordSys="GLOBAL",
                                **{g: "Yes" for g in ("UX", "UY", "UZ", "RX", "RY", "RZ")}))
        atrib += [_linha(Joint=J(j), Constraint=nome, Type="Diaphragm" if tipo == "diafragma" else "Body")
                  for j in a["nos"]]
    T.append(("CONSTRAINT DEFINITIONS - DIAPHRAGM", diaf))
    T.append(("CONSTRAINT DEFINITIONS - BODY", corpo))
    T.append(("JOINT CONSTRAINT ASSIGNMENTS", atrib))
    T.append(("OPENSEES INTERFACE - SECOES DE AREA",
              [_linha(Secao=nm, Tipo=s["tipo"], Material=s.get("Material") or "-", Espessura=s.get("espessura", 0.0),
                      Distribuicao=s.get("distribuicao", "Two way")) for nm, s in m.secoes_area.items()]))

    def chapa(a):
        return a.get("chapa") or (f"reforco:{a['reforco']}" if a.get("reforco") else "-")
    T.append(("OPENSEES INTERFACE - AREAS", [_linha(Area=A(k), Secao=a["secao"], Chapa=chapa(a),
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
                dj = (pr.get("dj") or (0.0, 0.0))[k - 1] if k in (1, 2) and v is not True else 0.0
                lin.append(_linha(Link=p, DOF=GDL[k], Fixed=v is True, **({} if v is True else rig),
                                  **({"DJ": float(dj)} if dj else {})))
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
