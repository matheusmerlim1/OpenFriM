"""Links do SAP2000 e conferência do modelo lido (formas verificadas, cargas geradas)."""
from __future__ import annotations
import numpy as np
from nucleo.sap.modelo_sap import CargaBarra, GDL, ModeloSAP, Padrao, _Rotulos, _sim
from nucleo.sap.constantes import DIRECOES, FORMAS_VERIFICADAS, GRAVIDADE, SO_AISC360


def _ler_links(T: dict, rj, fF: float, fL: float, aviso):
    """Links do SAP2000 (CONNECTIVITY - LINK + LINK PROPERTY …) → (links, props_link, rótulos). Tipos Linear e Gap;
    os demais (MultiLinear, Damper, Rubber…) entram pela rigidez efetiva (TransKE/RotKE) do 02 - LINEAR, com aviso."""
    con = T.get("CONNECTIVITY - LINK", [])
    if not con:
        return {}, {}, {}
    rl = _Rotulos([r["Link"] for r in con])
    geral = {str(r["Link"]): r for r in T.get("LINK PROPERTY DEFINITIONS 01 - GENERAL", [])}
    props = {}
    for nome, g in geral.items():
        tipo = str(g.get("LinkType", "Linear"))
        if tipo not in ("Linear", "Gap"):
            aviso(f"link {nome} ({tipo}): só a rigidez efetiva linear é considerada")
        props[nome] = {"tipo": "Gap" if tipo == "Gap" else "Linear", "gdl": [None] * 6}
    for tab in ("LINK PROPERTY DEFINITIONS 02 - LINEAR", "LINK PROPERTY DEFINITIONS 05 - GAP",
                "LINK PROPERTY DEFINITIONS 06 - HOOK"):          # Hook: rigidez efetiva (o link-cinta volta pela tabela própria)
        for r in T.get(tab, []):
            nome, dof = str(r["Link"]), str(r.get("DOF", ""))
            if dof not in GDL:
                continue
            pr = props.setdefault(nome, {"tipo": "Gap" if "GAP" in tab else "Linear", "gdl": [None] * 6})
            k = GDL.index(dof)
            if "GAP" in tab and pr["tipo"] == "Gap":
                kk = r.get("TransK", r.get("TransKE"))
                if kk is not None:
                    pr["gdl"][k] = float(kk) * fF / fL
                pr.setdefault("abertura", [0.0] * 6)[k] = float(r.get("TransOpen", 0.0) or 0.0) * fL
            elif _sim(r.get("Fixed", "No")):
                pr["gdl"][k] = True
            elif "GAP" not in tab or pr["gdl"][k] is None:
                kk = r.get("TransKE") if k < 3 else r.get("RotKE")
                pr["gdl"][k] = float(kk or 0.0) * (fF / fL if k < 3 else fF * fL) or None
            if k in (1, 2) and float(r.get("DJ", 0.0) or 0.0):     # mola de cortante longe da ponta J (erros-26)
                dj = list(pr.get("dj") or (0.0, 0.0))
                dj[k - 1] = float(r["DJ"]) * fL
                pr["dj"] = tuple(dj)
    atrib = {str(r["Link"]): str(r.get("LinkProp", "")) for r in T.get("LINK PROPERTY ASSIGNMENTS", [])}
    ang = {str(r["Link"]): float(r.get("Angle", 0.0) or 0.0) for r in T.get("LINK LOCAL AXES ASSIGNMENTS 1 - TYPICAL", [])}
    links = {}
    for r in con:
        n = str(r["Link"]).strip()
        prop = atrib.get(n) or atrib.get(str(r["Link"]))
        if prop not in props:
            aviso(f"link {n}: propriedade '{prop}' não definida — tratado como rígido")
            prop = "RIGIDO"
            props.setdefault(prop, {"tipo": "Linear", "gdl": [True] * 6})
        links[rl(r["Link"])] = {"i": rj(r["JointI"]), "j": rj(r["JointJ"]), "prop": prop,
                                "ang": ang.get(n, ang.get(str(r["Link"]), 0.0))}
    return links, props, rl.nomes


def _distancias(r, L, fL, abs_, rel):
    if r.get("DistType", "RelDist") == "AbsDist" and abs_ in r or rel not in r:
        return float(r[abs_]) * fL
    return float(r[rel]) * L


def _direcao(m: ModeloSAP, f: int, r: dict, aviso, sis: dict | None = None):
    """(vetor global unitário, fator de comprimento) da carga de barra; None se o programa não representa. sis =
    sistemas nomeados (nucleo/sistemas_coord.ler): Dir X/Y/Z (e X/Y/Z Proj) de CoordSys=<nome> giram para os globais
    (erros-27; antes lidos como globais, com aviso); Gravity é sempre −Z global, como no SAP2000."""
    if r.get("Type", "Force") != "Force":
        aviso(f"carga de barra do tipo '{r.get('Type')}' (momento) ignorada")
        return None
    cs, d = str(r.get("CoordSys", "GLOBAL")).upper(), str(r["Dir"])
    e1, e2, e3 = m.eixos_sap(f)                   # Dir 2/3: eixos do SAP2000 (no U, girados 180°)
    if cs == "LOCAL" or d in ("1", "2", "3", "1.0", "2.0", "3.0"):
        return {"1": e1, "2": e2, "3": e3}[d[0]], 1.0
    M = (sis or {}).get(cs) if cs != "GLOBAL" else None
    if cs != "GLOBAL" and M is None:
        aviso(f"carga em sistema de coordenadas {cs} lida como global")
    gir = {k: (v if M is None or k == "Gravity" else M @ v) for k, v in DIRECOES.items()}
    nome = d.replace(" Projected", " Proj").replace("Gravity Proj", "Grav Proj")
    if nome in gir:
        return gir[nome], 1.0
    proj = {"Grav Proj": GRAVIDADE, "X Proj": gir["X"], "Y Proj": gir["Y"], "Z Proj": gir["Z"]}
    if nome in proj:          # carga por comprimento projetado → por comprimento real: × seno do ângulo com a direção
        v = proj[nome]
        return v, float(np.sqrt(max(0.0, 1 - (e1 @ v) ** 2)))
    aviso(f"direção de carga '{d}' não reconhecida — carga ignorada")
    return None


def _conferir_modelo(m: ModeloSAP, aviso, tol: float = 0.5):
    """Verificações de consistência na leitura (avisos; o que impede a análise vira erro em modelador.validar)."""
    sem = [f for f, b in m.barras.items() if "secao" not in b]
    if sem:
        aviso(f"{len(sem)} barra(s) sem seção atribuída: {', '.join(m.nome_barra(f) for f in sem[:6])}")
    from nucleo.sap.nos_meio_lote import comprimentos_barras            # = np.linalg.norm de cada uma, em lote
    nulas = [f for f, L in zip(m.barras, comprimentos_barras(m)) if L < 1e-6]
    if nulas:
        aviso(f"{len(nulas)} barra(s) de comprimento zero: {', '.join(m.nome_barra(f) for f in nulas[:6])}")
    # nós coincidentes (não são o mesmo nó: as barras de um não se ligam às do outro, como no SAP2000)
    if m.juntas:
        ids = list(m.juntas)
        P = np.array([m.juntas[j] for j in ids])
        chave = {}
        pares = []
        for j, k in zip(ids, map(tuple, np.round(P / tol).astype(np.int64).tolist())):   # int = np.int64 na chave
            if k in chave:
                pares.append((chave[k], j))
            else:
                chave[k] = j
        if pares:
            aviso(f"{len(pares)} par(es) de nós coincidentes (não ligados entre si): "
                  + ", ".join(f"{m.nome_junta(a)}={m.nome_junta(b)}" for a, b in pares[:6]))
    formas = {}
    from nucleo.normas.nao_prismatica import verificavel     # não prismática de I/U/…: AISC 360 (erros-38)
    for f, b in m.barras.items():
        sec = m.secoes.get(b.get("secao"), {}) or {}
        sh = str(sec.get("Shape", ""))
        if sec.get("np") and verificavel(m.secoes, sec, FORMAS_VERIFICADAS):
            continue
        if sh and sh not in FORMAS_VERIFICADAS + ("Box/Tube", "Angle", "Double Angle") + SO_AISC360 \
                and not sec.get("Concreto") and not str(b.get("secao", "")).startswith("ABRACADEIRA"):
            # concreto: aba 4; cantoneira e 2L verificadas pela AISC 360, ASD 89 e API (erros-10..13); T, barras
            # maciças e dupla U só pela AISC 360 (erros-33); abraçadeira do andaime: EN 12811
            formas[sh] = formas.get(sh, 0) + 1
    if formas:
        aviso("barras analisadas mas SEM verificação de norma (só I, U, tubo, tubo retangular, cantoneira, dupla "
              "cantoneira e, na AISC 360, T, barra maciça e dupla U): "
              + ", ".join(f"{k} ({n})" for k, n in sorted(formas.items(), key=lambda x: -x[1])))
    for nome, p in m.padroes.items():
        for j, _ in p.recalques:
            if j not in m.restricoes:
                aviso(f"padrão {nome}: recalque em nó sem apoio")
                break


def _cargas_geradas(m: ModeloSAP, T: dict, rj, rf):
    """Padrões cujas cargas o SAP2000 gerou na análise (vento/sismo/onda automáticos) — tabelas sintéticas de
    sap_api.cargas_aplicadas, em N e mm: substituem TODAS as cargas do padrão (inclusive peso próprio, que já está
    no que o SAP2000 aplicou)."""
    rb, rn = T.get("@CARGAS GERADAS - BARRAS", []), T.get("@CARGAS GERADAS - NOS", [])
    for p in {r["LoadPat"] for r in rb + rn}:
        if p in m.padroes:
            m.padroes[p] = Padrao(p, 0.0, gerado=True, tipo=m.padroes[p].tipo)
    for r in rb:
        f = rf(r["Frame"])
        e = dict(zip(("P", "V2", "V3"), m.eixos_sap(f)))[r["Comp"]]           # eixos do SAP2000
        m.padroes[r["LoadPat"]].barras.append(CargaBarra(f, e, [(float(r["X0"]), float(r["X1"]), float(r["Q0"]), float(r["Q1"]))]))
    for r in rn:
        F = np.array([float(r.get(k, 0.0)) for k in ("F1", "F2", "F3", "M1", "M2", "M3")])
        m.padroes[r["LoadPat"]].nos.append((rj(r["Joint"]), F))
