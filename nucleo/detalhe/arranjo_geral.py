"""Arranjos da prancha geral (nucleo/detalhe/geral) e a escolha entre eles.

    coluna — o padrão no papel deitado: pórtico, superior e lateral numa coluna à esquerda do carimbo; isométrica e
             tabela de quantidades acima do carimbo;
    faixas — o do papel em pé: tabela acima do carimbo e as vistas em faixas da largura toda (pórtico, isométrica,
             superior + lateral);
    largo  — tabela larga (mais colunas lado a lado, mais baixa) acima do carimbo e as vistas em 2 linhas por cima
             (pórtico | isométrica, superior | lateral) — papel pequeno com muitos perfis (A4 deitado: a coluna à
             esquerda tinha 70 mm, a lateral passava por cima da tabela e a isométrica saía 1:1000);
    linha  — tabela larga e as 4 vistas numa linha só por cima (papel deitado baixo: A4 com a tabela alta);
    pilha  — pórtico, superior e lateral empilhados numa coluna da altura toda à esquerda do carimbo; isométrica
             acima da tabela (A4 deitado com a tabela muito alta).

Cada arranjo é composto e avaliado: área em que a caixa de uma vista (contorno + folga das cotas, bolhas e títulos)
cruza outra vista, a tabela, o carimbo ou a faixa da obra ou sai da moldura; depois a maior escala (a vista mais
reduzida). Fica o primeiro da ordem acima sem cruzamento e sem vista menor que 1:geral.ESC_MAX_AUTO; senão o melhor
(menos cruzamento, depois menor escala)."""
from __future__ import annotations

import math

from nucleo.detalhe import formatos as F, tabela as T

ARRANJOS = ("coluna", "faixas", "largo", "linha", "pilha")
TOL = 1.0                               # mm²: cruzamento menor que isto não conta


def celulas(fo, n_lin: int, arranjo: str, minimos=(0.0, 0.0, 0.0)):
    """(obra, tabela, [(retângulo, ids das vistas nele, empilhadas?)]) — None se o arranjo não serve nesta folha.
    Vistas no mesmo retângulo ficam lado a lado (ou uma em cima da outra) na mesma escala (geral._fila). minimos =
    alturas (mm) que as faixas do pórtico, da isométrica e de superior + lateral pedem em 1:1000."""
    from nucleo.detalhe import geral as GE
    mod = fo.modelo
    r, c, g = F.moldura(fo.formato, mod), F.carimbo(fo.formato, mod), T.FOLGA
    topo = r.y2 - GE.H_OBRA
    obra = F.Ret(r.x, topo, r.w, GE.H_OBRA)
    P_, I_, S_, L_ = "g:portico", "g:iso", "g:superior", "g:lateral"
    if arranjo in ("largo", "linha"):
        tw = c.x2 - r.x - g                             # até a borda direita do carimbo
        nc = GE.colunas_tabela(n_lin, tw, GE.MAX_TAB * (topo - c.y2 - 2 * g))
        w = min(tw, max(c.w, nc * GE.LARG_MIN_TAB))
        tab = F.Ret(c.x2 - w, c.y2 + g, w, _alt(n_lin, nc))
        y0 = tab.y2 + g
        h = max(topo - g - y0, 30.0)
        x, w = r.x + g, r.w - 2 * g
        if arranjo == "linha":
            return obra, tab, [(F.Ret(x, y0, w, h), [P_, I_, S_, L_], False)]
        return obra, tab, [(F.Ret(x, y0 + h / 2, w, h / 2), [P_, I_], False), (F.Ret(x, y0, w, h / 2), [S_, L_], False)]
    nc = GE.colunas_tabela(n_lin, c.w, GE.MAX_TAB * (topo - c.y2 - 2 * g))
    tab = F.Ret(c.x, c.y2 + g, c.w, _alt(n_lin, nc))
    estreita = F.retrato(fo.formato) or c.x - r.x - 2 * g < GE.MIN_COLUNA
    if estreita and arranjo in ("coluna", "pilha"):
        return None
    if arranjo == "faixas":
        # folha em pé (carimbo na largura toda): pórtico em cima, isométrica no meio, superior e lateral embaixo
        y0 = tab.y2 + g
        h = max(topo - g - y0, 30.0)
        hp, hi = 0.4 * h, 0.3 * h
        if hp < minimos[0] or hi < minimos[1] or h - hp - hi < minimos[2]:     # pouca altura: o mínimo de cada
            sobra = (h - sum(minimos)) / 3
            hp, hi = minimos[0] + sobra, minimos[1] + sobra
        x, w = r.x + g, r.w - 2 * g
        return obra, tab, [(F.Ret(x, y0 + h - hp, w, hp), [P_], False),
                           (F.Ret(x, y0 + h - hp - hi, w, hi), [I_], False),
                           (F.Ret(x, y0, w, h - hp - hi), [S_, L_], False)]
    iso = F.Ret(c.x, tab.y2 + g, c.w, topo - tab.y2 - 2 * g)
    if arranjo == "pilha":            # coluna da altura toda à esquerda do carimbo: pórtico, superior, lateral
        return obra, tab, [(F.Ret(r.x + g, r.y + g, c.x - r.x - 2 * g, topo - r.y - 2 * g), [P_, S_, L_], True),
                           (iso, [I_], False)]
    base = r.y + g if c.x > r.x + 0.5 * r.w else c.y2 + g
    esq = F.Ret(r.x + g, base, c.x - r.x - 2 * g, topo - base - g)
    h1 = esq.h * 0.5
    return obra, tab, [(F.Ret(esq.x, esq.y + esq.h - h1, esq.w, h1), [P_], False), (iso, [I_], False),
                       (F.Ret(esq.x, esq.y, esq.w, esq.h - h1), [S_, L_], False)]


def _alt(n_lin: int, nc: int) -> float:
    from nucleo.detalhe import geral as GE
    return GE.H_TIT + T.H_CAB + -(-n_lin // nc) * T.H_LIN


def caixa(v) -> F.Ret:
    """Caixa da vista no papel com a folga das anotações (a mesma que geral._encaixar reserva)."""
    from nucleo.detalhe import folhas as FL, geral as GE
    pe, pd, pb, pc = GE.PADS.get(FL.base(v.id), GE.PAD_ISO)
    hw, hh = v.meia
    return F.Ret(v.centro[0] - hw - pe, v.centro[1] - hh - pb, 2 * hw + pe + pd, 2 * hh + pb + pc)


def _inter(a: F.Ret, b: F.Ret) -> float:
    return max(0.0, min(a.x2, b.x2) - max(a.x, b.x)) * max(0.0, min(a.y2, b.y2) - max(a.y, b.y))


def cruzamento(fo) -> float:
    """mm² em que as caixas das vistas se cruzam entre si, cruzam a tabela, o carimbo ou a faixa da obra, ou saem
    da moldura."""
    r, c = F.moldura(fo.formato, fo.modelo), F.carimbo(fo.formato, fo.modelo)
    fixos = [c] + [fo.extras[k] for k in ("obra", "tabela") if fo.extras.get(k) is not None]
    cx = [caixa(v) for v in fo.vistas]
    tot = 0.0
    for i, a in enumerate(cx):
        tot += a.w * a.h - _inter(a, r)
        tot += sum(_inter(a, b) for b in fixos + cx[i + 1:])
    return tot


def nota(fo) -> tuple:
    """Menor é melhor: (cruza?, maior escala, soma dos log das escalas)."""
    esc = [v.escala for v in fo.vistas] or [1.0]
    return (cruzamento(fo) > TOL, max(esc), sum(math.log(e) for e in esc))
