"""Folha de conjunto: área da isométrica, a vista isométrica e a lista de detalhamento/consolidada ao lado (saiu de
nucleo/detalhe/folha para ele ficar abaixo de 400 linhas)."""
from __future__ import annotations

from nucleo import idioma as I
from nucleo.detalhe import consolidada as CO, formatos as F, projecao as P, tabela as T, unica as UN

MIN_ISO = 0.35             # da largura da moldura que fica para a isométrica na folha de conjunto


def _area_iso(formato: str, x_tab: float, proib: list, mod=None) -> F.Ret:
    r, c, g = F.moldura(formato, mod), F.carimbo(formato, mod), T.FOLGA
    alto = F.Ret(r.x + g, c.y2 + g, x_tab - r.x - 2 * g, r.y2 - c.y2 - 2 * g)
    cheio = F.Ret(r.x + g, r.y + g, min(x_tab, c.x) - r.x - 2 * g, r.h - 2 * g)
    a = max((alto, cheio), key=lambda q: q.w * q.h if q.w > 0 and q.h > 0 else -1)
    return a


def _vista_iso(geo, area: F.Ret, ed: dict, nome_conj: str, esc_folha=None):
    from nucleo.detalhe.folha import PAD_VISTA, Vista
    n = esc_folha or F.escala_que_cabe(geo.largura, geo.altura, area.w - 2 * PAD_VISTA, area.h - 2 * PAD_VISTA - 8)
    x0, y0, x1, y1 = geo.caixa
    tit = f"{I.t(P.NOMES['iso'])} — {nome_conj}".upper() if nome_conj else I.t(P.NOMES["iso"])
    return Vista("iso", tit, geo, n, (area.x + area.w / 2, area.y + area.h / 2 + 4), (x0 + x1) / 2, (y0 + y1) / 2)


def _lista_conjunto(r, car, linhas, ws, ct):
    """Blocos da lista e a consolidada da folha de conjunto deixando pelo menos MIN_ISO da largura à isométrica: com
    lista longa, 1 coluna na folha 1 (o resto na continuação) e a consolidada só se couber (senão fica a tabela de
    quantidades da prancha geral). → (blocos por folha, x onde começam as tabelas, ret da consolidada ou None)."""
    for larg in (T.LARG_MAX_TABELA, (sum(ws) + 2 * T.FOLGA) / r.w):
        dist = T.distribuir(r, [car], len(linhas), sum(ws), larg_max=larg, reserva=T.H_TIT)
        x_tab = min([b.ret.x for b in dist[0]], default=r.x2)
        rc = CO.colocar(r, car, UN.ocupados(dist[0]), ct["w"], ct["h"]) if ct else None
        rc = rc if rc is not None and rc.x - r.x >= MIN_ISO * r.w else None
        x_tab = min(x_tab, rc.x) if rc is not None else x_tab
        if x_tab - r.x >= MIN_ISO * r.w:
            break
    return dist, x_tab, rc
