"""Folha única do detalhamento (folha tipo "unica"), como a folha de uma estrutura pequena no SOLIDWORKS: as vistas
ortogonais, a isométrica e as listas na MESMA folha —

    ┌────────────────────────────────────────────────────────────────────────┐
    │ VISTA FRONTAL        │ VISTA LATERAL   │  isométrica  │ LISTA DE        │
    │                      │                 │              │ DETALHAMENTO    │
    │──────────────────────│                 │              │ (+ consolidada) │
    │ VISTA SUPERIOR       │   (ou a isométrica aqui)       │                 │
    │                      │                 │       carimbo                  │
    └────────────────────────────────────────────────────────────────────────┘

Frontal, superior (embaixo) e lateral esquerda (à direita) no 1º diedro, alinhadas, na mesma escala — a menor 1:n
em que o bloco cabe no alto à esquerda sem tocar nas listas nem no carimbo; a isométrica com a SUA escala, no maior
espaço que sobrou. Estado sem folhas: a folha única entra no lugar das folhas 1 e 2 quando cabe — lista inteira na
folha, ortogonais até 1:MAX_ORTO e isométrica até 1:MAX_ISO; senão ficam as folhas separadas (nucleo/detalhe/
folhas.PADRAO). Opção "unica" do estado = False: sempre as folhas separadas."""
from __future__ import annotations

from nucleo import idioma as I
from nucleo.detalhe import cotas as C, formatos as F, projecao as P, tabela as T

AUTOMATICA = True          # a folha única entra sozinha quando cabe (opção "unica" do estado muda)
IDS = ("u:iso", "u:frontal", "u:superior", "u:lateral")
ORTO = ("u:frontal", "u:superior", "u:lateral")
MAX_ORTO = 100             # 1:n máximo das ortogonais para a folha única entrar sozinha
MAX_ISO = 200
LARG_TAB = 0.5             # da largura da moldura que a lista pode ocupar
PAD_ISO = 14.0             # mm em volta da isométrica (balões) + 8 do título


def _ret(x0, y0, x1, y1) -> F.Ret | None:
    return F.Ret(x0, y0, x1 - x0, y1 - y0) if x1 - x0 > 20 and y1 - y0 > 20 else None


def _bloco_orto(geos, r, g, n, pad):
    """(frontal, superior, lateral) — retângulos no alto à esquerda na escala 1:n."""
    fr, su, la = geos["frontal"], geos["superior"], geos["lateral"]
    X = (min(fr.caixa[0], su.caixa[0]), max(fr.caixa[2], su.caixa[2]))
    Z = (min(fr.caixa[1], la.caixa[1]), max(fr.caixa[3], la.caixa[3]))
    pw, ph = pad["e"] + pad["d"], pad["b"] + pad["c"]
    wf, hf = (X[1] - X[0]) / n + pw, (Z[1] - Z[0]) / n + ph
    hs, wl = su.altura / n + ph, la.largura / n + pw
    bf = F.Ret(r.x + g, r.y2 - g - hf, wf, hf)
    return bf, F.Ret(bf.x, bf.y - hs, wf, hs), F.Ret(bf.x2, bf.y, wl, hf), X, Z


def _iso(geo, livres, limite):
    """(1:n, retângulo) da isométrica no espaço livre onde ela sai maior."""
    melhor = None
    for q in livres:
        if q is None:
            continue
        n = F.escala_que_cabe(geo.largura, geo.altura, q.w - 2 * PAD_ISO, q.h - 2 * PAD_ISO - 8)
        if n <= limite and (melhor is None or (n, -q.w * q.h) < (melhor[0], -melhor[1].w * melhor[1].h)):
            melhor = (n, q)
    return melhor


def arranjo(geos, r: F.Ret, proib: list, esc_folha=None):
    """(1:n das ortogonais, (frontal, superior, lateral), X, Z, (1:n da isométrica, retângulo)) — None se não cabe
    até 1:1000 (folha muito pequena)."""
    from nucleo.detalhe.folha import PAD
    g = T.FOLGA
    tabs = [p for p in proib[1:]]
    xt = min([t.x for t in tabs], default=r.x2) - g
    yt = min([t.y for t in tabs], default=r.y2) - g
    c = proib[0]
    for n in ([esc_folha] if esc_folha else F.AUTO):
        bf, bs, bl, X, Z = _bloco_orto(geos, r, g, n, PAD)
        if not esc_folha and (bs.y < r.y + g or bl.x2 > r.x2 - g
                              or any(b.cruza(p) for b in (bf, bs, bl) for p in proib)):
            continue
        x1 = max(bl.x2, bs.x2)
        livres = [_ret(x1, (c.y2 + g) if xt > c.x else r.y + g, xt, r.y2 - g),
                  _ret(x1, c.y2 + g, r.x2 - g, yt),
                  _ret(bs.x2, r.y + g, c.x - g, bl.y)]
        iso = _iso(geos["iso"], livres, esc_folha or F.AUTO[-1])
        if iso is None and esc_folha:
            iso = (esc_folha, livres[0] or F.Ret(x1, r.y + g, 40, 40))
        if iso is not None:
            return n, (bf, bs, bl), X, Z, iso
    return None


def ocupados(blocos) -> list:
    """Retângulos dos blocos da lista de detalhamento (o 1º com o título em cima)."""
    return [F.Ret(b.ret.x, b.ret.y, b.ret.w, b.ret.h + (T.H_TIT if k == 0 else 0.0)) for k, b in enumerate(blocos)]


def compor(fo, geos, larg_tab: float, n_linhas: int, nome: str, esc_folha=None, ct=None) -> list:
    """Vistas e blocos da folha única (fo.vistas, fo.blocos, fo.extras["consolidada"]); fo.extras["cabe"] = entra
    sozinha (as 2 listas inteiras e escalas até MAX_ORTO/MAX_ISO). ct = lista consolidada (nucleo/detalhe/
    consolidada.tabela). → blocos das folhas de continuação da lista."""
    from nucleo.detalhe import consolidada as CO
    from nucleo.detalhe.folha import PAD, Vista
    mod = fo.modelo
    r, c = F.moldura(fo.formato, mod), F.carimbo(fo.formato, mod)
    dist = T.distribuir(r, [c], n_linhas, larg_tab, LARG_TAB, T.H_TIT)
    fo.blocos = dist[0]
    tabs = ocupados(dist[0])
    rc = CO.colocar(r, c, tabs, ct["w"], ct["h"]) if ct else None
    if rc is not None:
        fo.extras["consolidada"] = (rc, ct)
        tabs.append(rc)
    arr = arranjo(geos, r, [c] + tabs, esc_folha)
    if arr is None:
        fo.extras["cabe"] = False
        return dist[1:]
    n, (bf, bs, bl), X, Z, (ni, qi) = arr
    fo.extras["cabe"] = len(dist) == 1 and (rc is not None or not ct) and n <= MAX_ORTO and ni <= MAX_ISO

    def centro(b):
        return (b.x + PAD["e"] + (b.w - PAD["e"] - PAD["d"]) / 2, b.y + PAD["b"] + (b.h - PAD["b"] - PAD["c"]) / 2)
    su, la, gi = geos["superior"], geos["lateral"], geos["iso"]
    for vid, tipo, b, cx, cy in (("u:frontal", "frontal", bf, sum(X) / 2, sum(Z) / 2),
                                 ("u:superior", "superior", bs, sum(X) / 2, (su.caixa[1] + su.caixa[3]) / 2),
                                 ("u:lateral", "lateral", bl, (la.caixa[0] + la.caixa[2]) / 2, sum(Z) / 2)):
        fo.vistas.append(Vista(tipo, I.t(P.NOMES[tipo]), geos[tipo], float(n), centro(b), cx, cy, id=vid,
                               pai=None if tipo == "frontal" else "u:frontal"))
    x0, y0, x1, y1 = gi.caixa
    tit = f"{I.t(P.NOMES['iso'])} — {nome}".upper() if nome else I.t(P.NOMES["iso"])
    fo.vistas.insert(0, Vista("iso", tit, gi, float(ni), (qi.x + qi.w / 2, qi.y + qi.h / 2 + 4), (x0 + x1) / 2,
                              (y0 + y1) / 2, id="u:iso"))
    return dist[1:]


def cotas(m, v) -> list[dict]:
    """Cotas características de uma ortogonal da folha única (ids com o id da vista: não colidem com os da folha
    2)."""
    return [dict(c, id=v.id + c["id"][len(v.nome):]) for c in C.cotas_vista(m, v.geo)]
