"""Link de comprimento nulo com rigidez finita entre um nó e um apoio ("chão"): apoio elástico, como no SAP2000.

Antes todo link com rigidez finita virava rígido (aviso "o solver não tem mola"): o pórtico com um pé em mola
(link de 5 000 N/mm e 2e10 N·mm/rad a um nó fixo no mesmo lugar) saía com o pé parado — U3 0 contra −4,572 mm do
SAP2000 26 e M2 da base −8,75 contra −6,12 kN·m (campanha OpenFriM × SAP2000 r24). Agora, quando uma ponta do link
é um nó com os 6 GDL presos e sem mais nada ligado, a rigidez de cada GDL entra como mola do nó livre para o chão —
o mesmo mod.molas das sapatas (nucleo/sapatas_molas: solver interno soma k na diagonal; OpenSees, zeroLength); GDL
fixo (True) do link vira vínculo com o chão; livre (None), nada. A reação da mola (−k·d do nó livre) sai no nó do
chão, como no SAP2000. Eixos do link de comprimento nulo: 1 = +Z, 2 = +X, 3 = +Y (ângulo só quando não muda nada:
rigidezes iguais em U2/U3 e em R2/R3).

Erros-25: o link de comprimento nulo com rigidez finita entre dois nós livres (antes rígido, com o aviso "rigidez
finita tratada como rígida") vira mola acoplada entre os dois nós (nucleo/molas_par), nos eixos locais do link com
o ângulo; GDL fixo do link = penalidade na mesma direção; livre, nada."""
from __future__ import annotations

import numpy as np

from nucleo.sap.constantes import _GDL_NULO_MASTAN, LINK_NULO


def _numero(v) -> bool:
    return v is not None and v is not True


def chao(m, k) -> tuple[int, int] | None:
    """(nó livre, nó do chão) do link k que é apoio elástico, ou None."""
    lk = m.links.get(k)
    if not lk or lk.get("cinta") or lk["i"] not in m.juntas or lk["j"] not in m.juntas:
        return None
    pr = m.props_link.get(lk.get("prop")) or {}
    g = list(pr.get("gdl") or [])
    if pr.get("tipo", "Linear") != "Linear" or len(g) != 6 or not any(_numero(v) for v in g):
        return None
    if float(np.linalg.norm(m.juntas[lk["j"]] - m.juntas[lk["i"]])) >= LINK_NULO:
        return None
    if lk.get("ang") and (g[1] != g[2] or g[4] != g[5]):
        return None
    usados = {b[c] for b in m.barras.values() for c in ("i", "j")}
    usados |= {j for a in m.areas.values() for j in a.get("nos", ())}
    for livre, ch in ((lk["i"], lk["j"]), (lk["j"], lk["i"])):
        if all(m.restricoes.get(ch, (False,) * 6)) and ch not in usados and \
                sum(ch in (o["i"], o["j"]) for o in m.links.values()) == 1:
            return livre, ch
    return None


def links(m) -> dict:
    """{nº do link: (nó livre, nó do chão)} dos apoios elásticos por link."""
    out = {}
    for k in m.links:
        par = chao(m, k)
        if par:
            out[k] = par
    return out


def aplicar(m, mod, mapa: dict, lks: dict) -> None:
    """Molas (nó livre → chão) em mod.molas e vínculo nos GDL fixos; mapa["molas_chao"] = {nó do chão: [(nó livre,
    GDL da malha, k)]} para a reação. Chamado depois das sapatas (que recriam mod.molas)."""
    mapa["molas_chao"] = {}
    if not lks:
        return
    if not hasattr(mod, "molas") or mod.molas is None:
        mod.molas = []
    for k, (livre, ch) in sorted(lks.items()):
        n_l, n_c = mapa["juntas"][livre], mapa["juntas"][ch]
        g = m.props_link[m.links[k]["prop"]]["gdl"]
        fixos = [False] * 6
        for gs, gm in enumerate(_GDL_NULO_MASTAN):
            if g[gs] is True:
                fixos[gm] = True
            elif _numero(g[gs]) and float(g[gs]) > 0:
                mod.molas.append((n_l, gm, float(g[gs])))
                mapa["molas_chao"].setdefault(n_c, []).append((n_l, gm, float(g[gs])))
        if any(fixos):
            mod.vinculos.append((n_l, n_c, tuple(fixos)))
        _pdelta_chao(m, mod, mapa, k, g, n_l)


def _pdelta_chao(m, mod, mapa: dict, k: int, g, n_l: int) -> None:
    """P-Δ do link até o chão (erros-27): o mesmo termo do link de comprimento nulo entre dois nós (nucleo/
    links_pdelta), com o nó do chão preso — o SAP2000 26 o põe (pilar em balanço sobre o link: λ1 1,560797 com U1 de
    mola, 1,56084 sem o termo). Eixo 1 = +Z; i → j do link (δ1 = u1j − u1i)."""
    from nucleo.links_pdelta import registrar
    from nucleo.sap.constantes import SAP_PARA_MASTAN
    lk = m.links[k]
    a, b = mapa["juntas"][lk["i"]], mapa["juntas"][lk["j"]]
    e1 = SAP_PARA_MASTAN @ np.array([0.0, 0.0, 1.0])
    gz = int(np.argmax(np.abs(e1)))
    registrar(mod, a, b, e1, float(g[0]) if _numero(g[0]) else None, g[0] is True, 0.0, (6 * (n_l - 1) + gz, 1.0))


def entre_nos(m, chao_: dict) -> list[int]:
    """Nºs dos links lineares com alguma rigidez finita entre dois nós (fora os de chão): de comprimento nulo
    (erros-25) e, desde o erros-26, com comprimento (antes barra rígida, com aviso)."""
    out = []
    for k, lk in sorted(m.links.items()):
        if k in chao_ or lk.get("cinta") or lk["i"] not in m.juntas or lk["j"] not in m.juntas:
            continue
        pr = m.props_link.get(lk.get("prop")) or {}
        g = list(pr.get("gdl") or [])
        if pr.get("tipo", "Linear") != "Linear" or len(g) != 6 or not any(_numero(v) for v in g):
            continue
        out.append(k)
    return out


def aplicar_entre(m, mod, mapa: dict, ks: list[int]) -> None:
    """Molas acopladas (nucleo/molas_par) dos links de entre_nos: rigidez finita como mola, fixo por penalidade."""
    from nucleo.molas_par import adicionar, matriz
    from nucleo.sap.constantes import SAP_PARA_MASTAN
    from nucleo.links_comprimento import aplicar as com_comprimento
    for k in ks:
        lk = m.links[k]
        a, b = mapa["juntas"][lk["i"]], mapa["juntas"][lk["j"]]
        if a == b:
            continue
        eixos = [SAP_PARA_MASTAN @ e for e in m.eixos_link(k)]
        g = m.props_link[lk["prop"]]["gdl"]
        L = float(np.linalg.norm(m.juntas[lk["j"]] - m.juntas[lk["i"]]))
        if L >= LINK_NULO:                                  # com comprimento (erros-26)
            com_comprimento(mod, a, b, eixos, g, L, m.props_link[lk["prop"]].get("dj") or (0.0, 0.0))
            continue
        adicionar(mod, a, b, matriz(eixos, [float(v) if _numero(v) else 0.0 for v in g]))
        adicionar(mod, a, b, matriz(eixos, [1.0 if v is True else 0.0 for v in g]), penalidade=True)
        from nucleo.links_pdelta import registrar          # P-Δ do link na flambagem (erros-26)
        Mp = matriz(eixos, [1.0 if v is True else 0.0 for v in g[:3]] + [0.0] * 3)
        i = int(np.argmax(np.diag(Mp)[:3]))
        registrar(mod, a, b, eixos[0], float(g[0]) if _numero(g[0]) else None, g[0] is True, 0.0,
                  (6 * (a - 1) + i, float(Mp[i, i])))


def reacao(mapa: dict, n: int, R, desloc):
    """Reação no nó do chão n com a força das molas dos links: R[g] += −k·d[g] do nó livre."""
    ms = (mapa or {}).get("molas_chao", {}).get(n)
    if not ms or desloc is None:
        return R
    R = np.array(R, float)
    for n_l, g, k in ms:
        R[g] += -k * desloc[n_l - 1][g]
    return R
