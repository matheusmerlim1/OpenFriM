"""Animações dos campos da Laje, do Material concreto e da Norma de concreto (23/dez): a laje com a espessura, a
malha de elementos ou as barras da direção/face do campo mudando; a curva σ × ε do concreto com o fck; o αE do
agregado no Ecs; NBR 6118 ↔ ACI 318 com os coeficientes."""
from __future__ import annotations

import math
from functools import partial

from PySide6.QtCore import QPointF, QRectF

from interface.dica_campo_pincel import campo, dec, degrau, destacar, fase, mm
from interface.dica_cena_util import ACO, CONCRETO, etiqueta, janela, tabela
from interface.dica_quadro import COR, Proj

_P = Proj((24, 92), (0.5, -0.2), (0.4, 0.3), (0.0, -1.0))


def _laje(q, h=10.0):
    """Laje em perspectiva (contorno de vigas) com espessura h px; devolve os 4 cantos de cima."""
    P = _P
    c = [P(0, 0), P(240, 0), P(240, 160), P(0, 160)]
    q.poligono([c[0], c[1], c[1] + QPointF(0, h), c[0] + QPointF(0, h)], "#90a4ae", 255)
    q.poligono([c[0], c[3], c[3] + QPointF(0, h), c[0] + QPointF(0, h)], "#78909c", 255)
    q.poligono(c, "#cfd8dc", 255, borda="#78909c")
    for a, b in zip(c, c[1:] + c[:1]):
        q.linha(a + QPointF(0, h), b + QPointF(0, h), COR["viga"], 2.0)
    return c


def _espessura(q, t):
    """Espessura h: a borda da laje engrossa."""
    s = fase(t)
    h = 6 + 20 * s
    c = _laje(q, h)
    destacar(q, c[0], c[0] + QPointF(0, h), mm(80 + 170 * s), 12)


def _uso(q, t):
    """Uso (espessura mínima): piso 80, balanço 100, laje lisa 160 (NBR 6118 13.2.4.1)."""
    k = degrau(t, 3, 1.1)
    h = (8, 10, 16)[k]
    c = _laje(q, h * 1.2)
    destacar(q, c[0], c[0] + QPointF(0, h * 1.2), mm(h * 10), 12)
    etiqueta(q, QPointF(200, 120), ("piso", "balanço", "laje lisa")[k], "#1565c0")


def _casca(q, t):
    """Tipo de casca: espessa (com deformação por cortante) ↔ fina."""
    espessa = degrau(t, 2, 1.5) == 0
    x0, x1, y = 30.0, 230.0, 60.0
    h = 18 if espessa else 7
    pts = [QPointF(x0 + (x1 - x0) * i / 16, y + 26 * math.sin(math.pi * i / 16)) for i in range(17)]
    for a, b in zip(pts, pts[1:]):
        q.poligono([a, b, b + QPointF(0, h), a + QPointF(0, h)], CONCRETO, 255)
    for i in range(1, 16, 3):                                         # normais: inclinadas na espessa (cortante)
        a = pts[i]
        q.linha(a, a + QPointF(4 if espessa else 0, h), "#c51162", 1.4)
    q.destaque = "espessa (Shell-Thick)" if espessa else "fina (Shell-Thin)"
    etiqueta(q, QPointF(130, 120), q.destaque, "#1565c0")


def _malha(q, t):
    """Tamanho da malha: os elementos de casca ficam maiores ou menores."""
    s = fase(t)
    n = 3 + round(7 * (1 - s))
    c = _laje(q, 6)
    P = _P
    for i in range(1, n):
        u = i / n
        q.linha(P(240 * u, 0), P(240 * u, 160), "#546e7a", 0.8)
        q.linha(P(0, 160 * u), P(240, 160 * u), "#546e7a", 0.8)
    destacar(q, c[0], P(240 / n, 0), mm(2000 / n), -10)


def _barras(q, t, d, face):
    """Direção 1/2 — inferior/superior: as barras do campo, com o espaçamento mudando (corte + planta)."""
    s = fase(t)
    sp = 8 + 12 * s
    r = QRectF(14, 54, 110, 30)                                          # corte da laje
    q.poligono([r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft()], CONCRETO, 255, borda="#78909c")
    y = r.bottom() - 6 if face == "inf" else r.top() + 6
    if d == 1:
        q.linha(QPointF(r.left() + 4, y), QPointF(r.right() - 4, y), ACO, 2.2)
    else:
        x = r.left() + 6
        while x < r.right() - 4:
            q.ponto(QPointF(x, y), ACO, 2.2)
            x += sp
    q.texto(QPointF(r.center().x(), r.bottom() + 16), "face " + ("de baixo" if face == "inf" else "de cima"),
            "#37474f", fundo=False)
    pl = QRectF(146, 14, 100, 100)                                       # planta
    q.poligono([pl.topLeft(), pl.topRight(), pl.bottomRight(), pl.bottomLeft()], "#eceff1", 255, borda="#78909c")
    k, pos = 0, pl.top() + 6 if d == 1 else pl.left() + 6
    fim = pl.bottom() - 4 if d == 1 else pl.right() - 4
    while pos < fim:
        a, b = ((QPointF(pl.left() + 4, pos), QPointF(pl.right() - 4, pos)) if d == 1 else
                (QPointF(pos, pl.top() + 4), QPointF(pos, pl.bottom() - 4)))
        q.linha(a, b, ACO if face == "inf" else "#d81b60", 1.2, tracejado=face == "sup")
        pos += sp
        k += 1
    a = QPointF(pl.right() + 4, pl.top() + 6) if d == 1 else QPointF(pl.left() + 6, pl.bottom() + 4)
    b = a + (QPointF(0, sp) if d == 1 else QPointF(sp, 0))
    destacar(q, a, b, mm(100 + 150 * s), -10 if d == 1 else 10)
    etiqueta(q, QPointF(70, 20), f"Ø8 dir. {d}", "#37474f")


# ---- material e norma ------------------------------------------------------------------------------------------------
def _curva(q, fck, x0=30.0, y0=118.0):
    topo = 90 * 0.85 * fck / 1.4 / 40
    pts = [QPointF(x0 + 90 * i / 20, y0 - topo * (1 - (1 - i / 20) ** 2)) for i in range(21)]
    pts.append(QPointF(x0 + 150, y0 - topo))
    q.linha(QPointF(x0, y0), QPointF(x0 + 170, y0), "#455a64", 1.2)
    q.linha(QPointF(x0, y0), QPointF(x0, 12), "#455a64", 1.2)
    for a, b in zip(pts, pts[1:]):
        q.linha(a, b, "#1565c0", 2.4)
    return y0 - topo


def _fck(q, t):
    """Classe (fck): a curva σ × ε do concreto sobe com o fck."""
    s = fase(t)
    fck = 20 + 5 * round(6 * s)
    y = _curva(q, fck)
    destacar(q, QPointF(196, 118), QPointF(196, y), f"fck {fck}", -14)


def _alfa_e(q, t):
    """Agregado (αE): basalto 1,2, granito 1,0, calcário 0,9, arenito 0,7 → Ecs proporcional."""
    k = degrau(t, 4, 0.9)
    nome, a = (("basalto", 1.2), ("granito", 1.0), ("calcário", 0.9), ("arenito", 0.7))[k]
    ecs = min(0.8 + 0.2 * 30 / 80, 1.0) * a * 5600 * math.sqrt(30)
    x0, y0 = 30.0, 112.0
    for i, (n2, a2) in enumerate((("basalto", 1.2), ("granito", 1.0), ("calcário", 0.9), ("arenito", 0.7))):
        h = 70 * a2 / 1.2
        q.poligono([QPointF(x0 + 46 * i, y0), QPointF(x0 + 46 * i + 30, y0), QPointF(x0 + 46 * i + 30, y0 - h),
                    QPointF(x0 + 46 * i, y0 - h)], "#1565c0" if i == k else "#b0bec5", 255)
    q.destaque = "αE = " + dec(a, 1)
    etiqueta(q, QPointF(130, 14), f"{nome}: {q.destaque}", "#c51162")
    q.texto(QPointF(130, 126), "Ecs C30 = " + f"{ecs:,.0f}".replace(",", ".") + " MPa", "#37474f", fundo=False)


def _nome_mat(q, t):
    """Nome do material: o nome digitado vira o cartão do concreto."""
    nome = "C30"
    n = min(len(nome), int((t % 3.0) / 0.4))
    q.destaque = nome[:n]
    area = janela(q, 70, 20, 120, 80, "Concreto " + (q.destaque or "…"))
    tabela(q, area.x(), area.y() + 2, [56, 60], ["", "valor"], [["fck", "30 MPa"], ["γ", "25 kN/m³"]])


def _norma(q, t):
    """Norma de concreto: NBR 6118 ↔ ACI 318 com os coeficientes."""
    aci = degrau(t, 2, 1.5) == 1
    nome = "ACI 318-19" if aci else "NBR 6118:2023"
    linhas = ([["φ flexão", "0,90"], ["φ cortante", "0,75"], ["φ pilar", "0,65"]] if aci else
              [["γc", "1,4"], ["γs", "1,15"], ["γf", "1,4"]])
    q.destaque = nome
    area = janela(q, 60, 16, 140, 70, nome)
    tabela(q, area.x(), area.y() + 2, [80, 56], ["coeficiente", "valor"], linhas, destaque=0)


TIPOS = {"laje_h": campo(_espessura), "laje_uso": campo(_uso), "laje_casca": campo(_casca),
         "laje_malha": campo(_malha), "conc_fck": campo(_fck), "conc_alfa_e": campo(_alfa_e),
         "conc_nome_mat": campo(_nome_mat), "conc_norma": campo(_norma)}
TIPOS.update({f"laje_d{d}_{f}": campo(partial(_barras, d=d, face=f)) for d in (1, 2) for f in ("inf", "sup")})
