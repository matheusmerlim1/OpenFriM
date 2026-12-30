"""Base dos ícones da aba 9 Detalhamento (29/dez: "ícones iguais tem que trocar" — cada comando da barra e dos menus
com o seu desenho): contexto do pintor e peças comuns (folha com canto dobrado, folha deitada, seta com ponta, texto,
selo verde de +, carimbo, cubo com a face da vista, olho)."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPolygonF

VERDE = QColor("#2e7d32")
VERMELHO = QColor("#c62828")
AMARELO = QColor("#ffca28")
BRANCO = QColor("#ffffff")
AZUL_CLARO = QColor(120, 170, 230, 120)
LARANJA_CLARO = QColor(239, 108, 0, 120)


class K:
    """O que cada desenho recebe: o pintor e as funções/cores dos ícones (interface/icones._desenhar)."""

    def __init__(self, p, pen, ponto, azul, cinza, laranja):
        self.p, self.pen, self.ponto = p, pen, ponto
        self.azul, self.cinza, self.laranja = azul, cinza, laranja


def pol(*pts) -> QPolygonF:
    return QPolygonF([QPointF(x, y) for x, y in pts])


def linha(k, x0, y0, x1, y1, cor, w=1.6, estilo=Qt.SolidLine):
    k.pen(cor, w, estilo)
    k.p.drawLine(QPointF(x0, y0), QPointF(x1, y1))


def ret(k, x, y, w, h, cor, fundo=None, esp=1.4, estilo=Qt.SolidLine):
    k.pen(cor, esp, estilo)
    k.p.setBrush(fundo if fundo is not None else Qt.NoBrush)
    k.p.drawRect(QRectF(x, y, w, h))
    k.p.setBrush(Qt.NoBrush)


def folha(k, x=4, y=2, w=20, h=27, d=6, fundo=BRANCO):
    """Folha em pé com o canto de cima à direita dobrado."""
    k.pen(k.cinza, 1.4)
    k.p.setBrush(fundo)
    k.p.drawPolygon(pol((x, y), (x + w - d, y), (x + w, y + d), (x + w, y + h), (x, y + h)))
    k.p.setBrush(Qt.NoBrush)
    k.p.drawPolyline(pol((x + w - d, y), (x + w - d, y + d), (x + w, y + d)))


def deitada(k, x=2, y=6, w=28, h=20, fundo=BRANCO):
    """Folha deitada (prancha): retângulo com a margem."""
    ret(k, x, y, w, h, k.cinza, fundo, 1.4)


def ponta(k, x0, y0, x1, y1, cor, t=4.5):
    """Ponta de seta cheia em (x1, y1), vinda de (x0, y0)."""
    a = math.atan2(y1 - y0, x1 - x0)
    c, s, b = math.cos(a), math.sin(a), t * 0.5
    k.p.setBrush(cor)
    k.p.setPen(Qt.NoPen)
    k.p.drawPolygon(pol((x1, y1), (x1 - t * c + b * s, y1 - t * s - b * c), (x1 - t * c - b * s, y1 - t * s + b * c)))
    k.p.setBrush(Qt.NoBrush)


def seta(k, x0, y0, x1, y1, cor, w=1.6, t=4.5, duas=False):
    """Traço com ponta em (x1, y1) (e em (x0, y0) se duas); o traço para na base da ponta."""
    d = math.hypot(x1 - x0, y1 - y0) or 1.0
    ux, uy = (x1 - x0) / d, (y1 - y0) / d
    a = (x0 + ux * t * 0.8, y0 + uy * t * 0.8) if duas else (x0, y0)
    linha(k, a[0], a[1], x1 - ux * t * 0.8, y1 - uy * t * 0.8, cor, w)
    ponta(k, x0, y0, x1, y1, cor, t)
    if duas:
        ponta(k, x1, y1, x0, y0, cor, t)


def texto(k, x, y, w, h, s, px, cor, negrito=True, alinha=Qt.AlignCenter):
    f = k.p.font()
    f.setPixelSize(px)
    f.setBold(negrito)
    k.p.setFont(f)
    k.pen(cor, 1.0)
    k.p.drawText(QRectF(x, y, w, h), alinha, s)


def mais(k, x, y, r=5.5, cor=VERDE):
    """Selo redondo com + (comando que cria)."""
    k.p.setBrush(cor)
    k.p.setPen(Qt.NoPen)
    k.p.drawEllipse(QPointF(x, y), r, r)
    k.p.setBrush(Qt.NoBrush)
    linha(k, x - r * 0.55, y, x + r * 0.55, y, BRANCO, 1.8)
    linha(k, x, y - r * 0.55, x, y + r * 0.55, BRANCO, 1.8)


def carimbo(k, x=2, y=5, w=28, h=21):
    """Moldura do formato com a margem e o carimbo (canto de baixo à direita)."""
    deitada(k, x, y, w, h)
    ret(k, x + 2, y + 2, w - 4, h - 4, k.cinza, None, 0.9)
    ret(k, x + w - 13, y + h - 8, 11, 6, k.azul, AZUL_CLARO, 1.2)
    linha(k, x + w - 13, y + h - 5, x + w - 2, y + h - 5, k.azul, 0.9)


def cubo(k, faces=(), ocultas=(), x=3.0, y=5.0, a=16.0, o=8.0):
    """Cubo em perspectiva cavaleira. faces: "frente", "topo", "direita" (vistas) pintadas de azul; ocultas:
    "esquerda", "baixo", "fundo" pintadas de laranja por trás (arestas escondidas tracejadas)."""
    fr = pol((x, y + o), (x + a, y + o), (x + a, y + o + a), (x, y + o + a))
    tp = pol((x, y + o), (x + o, y), (x + a + o, y), (x + a, y + o))
    di = pol((x + a, y + o), (x + a + o, y), (x + a + o, y + a), (x + a, y + o + a))
    es = pol((x, y + o), (x + o, y), (x + o, y + a), (x, y + o + a))
    bx = pol((x, y + o + a), (x + o, y + a), (x + a + o, y + a), (x + a, y + o + a))
    fu = pol((x + o, y), (x + a + o, y), (x + a + o, y + a), (x + o, y + a))
    k.p.setPen(Qt.NoPen)
    for nome, pg in (("frente", fr), ("topo", tp), ("direita", di)):
        k.p.setBrush(AZUL_CLARO if nome in faces else BRANCO)
        k.p.drawPolygon(pg)
    k.p.setBrush(Qt.NoBrush)
    for nome, pg in (("esquerda", es), ("baixo", bx), ("fundo", fu)):
        if nome in ocultas:
            k.p.setBrush(LARANJA_CLARO)
            k.p.drawPolygon(pg)
            k.p.setBrush(Qt.NoBrush)
    k.pen(k.cinza, 0.9, Qt.DashLine)
    for x1, y1 in ((x + o, y), (x + a + o, y + a), (x, y + o + a)):
        k.p.drawLine(QPointF(x + o, y + a), QPointF(x1, y1))
    k.pen(k.azul, 1.6)
    for pg in (fr, tp, di):
        k.p.drawPolygon(pg)


def olho(k, x=16, y=16, r=11, cor=None, riscado=False):
    """Olho (mostrar/esconder): pálpebras em arco e a pupila; riscado = com o traço vermelho."""
    cor = cor or k.azul
    c = QPainterPath(QPointF(x - r, y))
    c.quadTo(QPointF(x, y - r * 1.1), QPointF(x + r, y))
    c.quadTo(QPointF(x, y + r * 1.1), QPointF(x - r, y))
    k.pen(cor, 1.6)
    k.p.setBrush(BRANCO)
    k.p.drawPath(c)
    k.p.setBrush(cor)
    k.p.drawEllipse(QPointF(x, y), r * 0.36, r * 0.36)
    k.p.setBrush(Qt.NoBrush)
    if riscado:
        linha(k, x - r * 0.85, y + r * 0.75, x + r * 0.85, y - r * 0.75, VERMELHO, 2.2)


def seta_curva(k, esquerda: bool, cor):
    """Seta curva de desfazer (esquerda) / refazer (direita)."""
    def X(v):
        return v if esquerda else 32 - v
    c = QPainterPath(QPointF(X(24), 28))
    c.cubicTo(QPointF(X(31), 18), QPointF(X(26), 9), QPointF(X(11), 10))
    k.pen(cor, 2.8)
    k.p.drawPath(c)
    ponta(k, X(12), 10, X(3), 10, cor, 9.0)
