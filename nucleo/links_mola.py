"""Link de comprimento nulo com rigidez finita entre um nó e um apoio ("chão"): apoio elástico, como no SAP2000.

Antes todo link com rigidez finita virava rígido (aviso "o solver não tem mola"): o pórtico com um pé em mola
(link de 5 000 N/mm e 2e10 N·mm/rad a um nó fixo no mesmo lugar) saía com o pé parado — U3 0 contra −4,572 mm do
SAP2000 26 e M2 da base −8,75 contra −6,12 kN·m (campanha OpenFriM × SAP2000 r24). Agora, quando uma ponta do link
é um nó com os 6 GDL presos e sem mais nada ligado, a rigidez de cada GDL entra como mola do nó livre para o chão —
o mesmo mod.molas das sapatas (nucleo/sapatas_molas: solver interno soma k na diagonal; OpenSees, zeroLength); GDL
fixo (True) do link vira vínculo com o chão; livre (None), nada. A reação da mola (−k·d do nó livre) sai no nó do
chão, como no SAP2000. Eixos do link de comprimento nulo: 1 = +Z, 2 = +X, 3 = +Y (ângulo só quando não muda nada:
rigidezes iguais em U2/U3 e em R2/R3). O link entre dois nós livres continua rígido (com o aviso)."""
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


def reacao(mapa: dict, n: int, R, desloc):
    """Reação no nó do chão n com a força das molas dos links: R[g] += −k·d[g] do nó livre."""
    ms = (mapa or {}).get("molas_chao", {}).get(n)
    if not ms or desloc is None:
        return R
    R = np.array(R, float)
    for n_l, g, k in ms:
        R[g] += -k * desloc[n_l - 1][g]
    return R
