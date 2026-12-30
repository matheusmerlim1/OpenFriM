"""Animações dos campos da placa de base do chumbador (29/dez, detalhamento item 8: "placa de base com 16 mm fixos"):
a espessura tp crescendo no corte, a placa B × L crescendo em volta dos chumbadores (0 = automático: a grade + 50
de cada lado) e "Base sobre" passando por nada / bloco / sapata / laje — o mesmo dado vai para a verificação e para
o desenho do detalhamento."""
from __future__ import annotations

from PySide6.QtCore import QPointF

from interface.dica_campo_pincel import campo, degrau, destacar, fase, mm
from interface.dica_cena_util import CONCRETO, etiqueta

ACO = "#607d8b"
PILAR = "#1565c0"


def _pilar(q, x, y, h=60.0):
    q.poligono([QPointF(x - 8, y), QPointF(x + 8, y), QPointF(x + 8, y - h), QPointF(x - 8, y - h)], PILAR, 200)


def _chumbadores(q, xs, y0, y1):
    for x in xs:
        q.linha(QPointF(x, y0), QPointF(x, y1), "#37474f", 1.6)


def _espessura(q, t):
    """tp: a placa engrossa sob o pilar; o concreto fica embaixo dela. A cota fica do lado de fora (direita)."""
    s = fase(t)
    tp = 6 + 14 * s
    y = 62.0
    q.poligono([QPointF(60, y + tp), QPointF(176, y + tp), QPointF(176, y + tp + 36), QPointF(60, y + tp + 36)],
               CONCRETO, 255)
    q.poligono([QPointF(90, y), QPointF(170, y), QPointF(170, y + tp), QPointF(90, y + tp)], ACO, 255)
    _pilar(q, 130, y, 50.0)
    _chumbadores(q, (102, 158), y - 8, y + tp + 26)
    destacar(q, QPointF(170, y), QPointF(170, y + tp), mm(12 + 28 * s), -26)


def _placa(q, t):
    """B × L: a placa cresce em volta da grade de chumbadores (a menor = grade + 50 mm de cada lado)."""
    s = fase(t)
    c = QPointF(130, 56)
    m = 14 + 12 * s                                                   # cabe no balão
    gx, gy = 32.0, 18.0
    q.poligono([c + QPointF(-gx - m, -gy - m), c + QPointF(gx + m, -gy - m), c + QPointF(gx + m, gy + m),
                c + QPointF(-gx - m, gy + m)], ACO, 160, borda="#37474f")
    for sx in (-1, 1):
        for sy in (-1, 1):
            q.ponto(c + QPointF(sx * gx, sy * gy), "#37474f", 3.0)
    q.poligono([c + QPointF(-8, -8), c + QPointF(8, -8), c + QPointF(8, 8), c + QPointF(-8, 8)], PILAR, 220)
    destacar(q, c + QPointF(-gx - m, gy + m), c + QPointF(gx + m, gy + m), mm(300 + 300 * s), 12)


def _base(q, t):
    """Base sobre: nada (concreto genérico), bloco de concreto, sapata ou laje existente."""
    k = degrau(t, 4, 1.2)
    y = 60.0
    q.poligono([QPointF(100, y), QPointF(160, y), QPointF(160, y + 6), QPointF(100, y + 6)], ACO, 255)
    _pilar(q, 130, y, 50.0)
    y += 6
    fundo = (34.0, 22.0, 30.0, 14.0)[k]                               # chumbador sempre dentro do concreto
    _chumbadores(q, (110, 150), y - 12, y + fundo)
    b = "#78909c"
    if k == 1:                                                        # bloco sobre a laje
        q.poligono([QPointF(85, y), QPointF(175, y), QPointF(175, y + 26), QPointF(85, y + 26)], CONCRETO, 255,
                   borda=b)
        q.poligono([QPointF(30, y + 26), QPointF(230, y + 26), QPointF(230, y + 42), QPointF(30, y + 42)],
                   CONCRETO, 160, borda=b)
    elif k == 2:                                                      # sapata da aba 4
        q.poligono([QPointF(55, y), QPointF(205, y), QPointF(205, y + 40), QPointF(55, y + 40)], CONCRETO, 255,
                   borda=b)
    elif k == 3:                                                      # laje existente
        q.poligono([QPointF(30, y), QPointF(230, y), QPointF(230, y + 20), QPointF(30, y + 20)], CONCRETO, 255,
                   borda=b)
    else:                                                             # concreto genérico: borda e ha digitadas
        q.poligono([QPointF(60, y), QPointF(200, y), QPointF(200, y + 42), QPointF(60, y + 42)], CONCRETO, 110,
                   borda=b)
    q.destaque = ("nada", "bloco", "sapata", "laje")[k]
    etiqueta(q, QPointF(130, 126), ("concreto genérico", "bloco de concreto", "sapata (aba 4)",
                                    "laje existente")[k], "#1565c0")


TIPOS = {"base_tp": campo(_espessura), "base_placa": campo(_placa), "base_sobre": campo(_base)}
