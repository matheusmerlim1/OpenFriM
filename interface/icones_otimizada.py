"""Ícones da Análise otimizada e do Salvar resultados como (22/dez), no traço dos demais (interface/icones):
traço simples, pontos laranja nas extremidades. _icone_novo devolve True quando desenhou."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPolygonF

VERDE = QColor("#2e7d32")


def _seta(p, x, y, dy, cor):
    p.setBrush(cor)
    p.setPen(Qt.NoPen)
    p.drawPolygon(QPolygonF([QPointF(x, y), QPointF(x - 3, y - 3.5 * dy), QPointF(x + 3, y - 3.5 * dy)]))
    p.setBrush(Qt.NoBrush)


def _icone_novo(nome, p, pen, ponto, azul, cinza, laranja) -> bool:
    if nome == "otimizada":                    # treliça com a altura variando (↕) e a curva com o ponto ótimo
        pen(azul, 2.0)
        p.drawLine(QPointF(3, 20), QPointF(19, 20))
        p.drawLine(QPointF(3, 11), QPointF(19, 11))
        pen(cinza, 1.3)
        for x0, x1 in ((3, 7), (7, 11), (11, 15), (15, 19)):
            p.drawLine(QPointF(x0, 20), QPointF(x1, 11))
        pen(laranja, 1.6)
        p.drawLine(QPointF(23, 9), QPointF(23, 22))
        _seta(p, 23, 6, 1, laranja)
        _seta(p, 23, 25, -1, laranja)
        pen(QColor("#6a1b9a"), 1.6)
        c = QPainterPath(QPointF(3, 24))
        c.cubicTo(QPointF(9, 33), QPointF(15, 33), QPointF(29, 24))
        p.drawPath(c)
        ponto(12, 30.6, VERDE)
        return True
    if nome == "salvar_como":                  # disquete + página com a seta
        pen(cinza, 1.6)
        p.setBrush(QColor("#e3f2fd"))
        p.drawRect(QRectF(4, 6, 18, 20))
        p.setBrush(azul)
        p.drawRect(QRectF(8, 6, 10, 6))
        p.setBrush(QColor("#ffffff"))
        p.drawRect(QRectF(8, 17, 10, 9))
        p.setBrush(Qt.NoBrush)
        pen(laranja, 2.2)
        p.drawLine(QPointF(21, 20), QPointF(29, 20))
        p.setBrush(laranja)
        p.setPen(Qt.NoPen)
        p.drawPolygon(QPolygonF([QPointF(31, 20), QPointF(27, 16.5), QPointF(27, 23.5)]))
        p.setBrush(Qt.NoBrush)
        return True
    return False
