"""Ícones da aba Concreto (22/dez), no estilo dos demais (interface.icones: traço simples, 32 × 32): material
concreto, pilar, viga, laje, norma de concreto e verificar lajes."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPolygonF

CINZA_CONCRETO = QColor("#bdbdbd")


def _secao(p, pen, ponto, cinza, laranja, x, y, w, h, barras):
    """Seção de concreto (cinza) com o estribo tracejado e as barras (pontos laranja)."""
    p.setBrush(CINZA_CONCRETO)
    pen(cinza, 1.4)
    p.drawRect(QRectF(x, y, w, h))
    p.setBrush(Qt.NoBrush)
    pen(QColor("#1565c0"), 1.2, Qt.DashLine)
    p.drawRect(QRectF(x + 3, y + 3, w - 6, h - 6))
    for bx, by in barras:
        ponto(bx, by, laranja)


def _icone_concreto(nome, p, pen, ponto, azul, cinza, laranja) -> bool:
    if nome == "concreto_material":                       # bloco de concreto com agregados e uma barra
        p.setBrush(CINZA_CONCRETO)
        pen(cinza, 1.4)
        p.drawRoundedRect(QRectF(3, 6, 26, 20), 2, 2)
        p.setBrush(QColor("#757575"))
        p.setPen(Qt.NoPen)
        for x, y, r in ((8, 11, 1.6), (14, 19, 2.0), (21, 10, 1.4), (24, 20, 1.8), (10, 22, 1.2)):
            p.drawEllipse(QPointF(x, y), r, r)
        pen(laranja, 2.6)
        p.drawLine(QPointF(5, 15), QPointF(27, 15))
    elif nome == "pilar_concreto":                        # seção quadrada com 8 barras
        _secao(p, pen, ponto, cinza, laranja, 5, 5, 22, 22,
               ((10, 10), (16, 10), (22, 10), (10, 16), (22, 16), (10, 22), (16, 22), (22, 22)))
    elif nome == "viga_concreto":                         # seção alta com 2 em cima e 3 embaixo
        _secao(p, pen, ponto, cinza, laranja, 9, 2, 14, 28, ((14, 7), (18, 7), (13.5, 25), (16, 25), (18.5, 25)))
    elif nome == "laje_concreto":                         # placa em perspectiva com a malha de barras
        p.setBrush(CINZA_CONCRETO)
        pen(cinza, 1.4)
        p.drawPolygon(QPolygonF([QPointF(2, 22), QPointF(10, 10), QPointF(30, 10), QPointF(22, 22)]))
        p.setBrush(QColor("#9e9e9e"))
        p.drawPolygon(QPolygonF([QPointF(2, 22), QPointF(22, 22), QPointF(22, 26), QPointF(2, 26)]))
        pen(laranja, 1.3)
        for k in range(1, 4):
            t = k / 4
            p.drawLine(QPointF(2 + 8 * t, 22 - 12 * t), QPointF(22 + 8 * t, 22 - 12 * t))
            p.drawLine(QPointF(2 + 20 * t, 22), QPointF(10 + 20 * t, 10))
    elif nome == "norma_concreto":                        # livro com a seção de concreto na capa
        p.setBrush(QColor("#e3f2fd"))
        pen(azul, 1.6)
        p.drawRect(QRectF(6, 3, 20, 26))
        pen(azul, 1.0)
        p.drawLine(QPointF(9, 3), QPointF(9, 29))
        _secao(p, pen, ponto, cinza, laranja, 12, 9, 11, 14, ((15.5, 12.5), (19.5, 12.5), (15.5, 19.5), (19.5, 19.5)))
    elif nome == "verificar_lajes":                       # laje com o visto verde
        p.setBrush(CINZA_CONCRETO)
        pen(cinza, 1.4)
        p.drawPolygon(QPolygonF([QPointF(2, 26), QPointF(9, 16), QPointF(29, 16), QPointF(22, 26)]))
        pen(QColor("#2e7d32"), 3.2)
        p.drawPolyline(QPolygonF([QPointF(9, 9), QPointF(15, 15), QPointF(27, 3)]))
    else:
        return False
    return True
