"""Ícones do grupo Anotação da aba 9 Detalhamento (29/dez): cota inteligente, angular, em cadeia e de linha de base;
balão e autobalão; nota e notas gerais; chamada de detalhe; vista em corte; símbolo de solda; nota com chamada (e a
vermelha); detalhes de ligação."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor

from interface.icones_detalhe_base import (AZUL_CLARO, BRANCO, LARANJA_CLARO, VERMELHO, linha, pol, ponta, ret,
                                           seta, texto)

CINZA_CLARO = QColor("#cfd8dc")


def _cota_h(k, x0, x1, y, yb, t=3.6):
    """Cota horizontal de x0 a x1 na altura y, com as linhas de chamada descendo até yb."""
    for x in (x0, x1):
        linha(k, x, yb, x, y - 2, k.cinza, 0.9)
    seta(k, x0, y, x1, y, k.azul, 1.3, t, duas=True)


def _inteligente(k):                  # peça em L com a cota de cima (horizontal) e a do lado (vertical)
    k.pen(k.cinza, 1.4)
    k.p.setBrush(AZUL_CLARO)
    k.p.drawPolygon(pol((4, 14), (20, 14), (20, 30), (4, 30)))
    k.p.setBrush(Qt.NoBrush)
    _cota_h(k, 4, 20, 6, 12)
    for y in (14, 30):
        linha(k, 22, y, 30, y, k.cinza, 0.9)
    seta(k, 27, 14, 27, 30, k.azul, 1.3, 3.6, duas=True)
    k.ponto(4, 14)
    k.ponto(20, 14)


def _angular(k):                      # vértice, as duas pernas e o arco com setas
    linha(k, 4, 27, 29, 27, k.cinza, 1.8)
    linha(k, 4, 27, 20, 5, k.cinza, 1.8)
    k.ponto(4, 27)
    r, a1 = 18.0, math.degrees(math.atan2(22, 16))
    k.pen(k.azul, 1.4)
    k.p.drawArc(QRectF(4 - r, 27 - r, 2 * r, 2 * r), 6 * 16, int((a1 - 12) * 16))
    xa, ya = 4 + r * math.cos(math.radians(a1 - 3)), 27 - r * math.sin(math.radians(a1 - 3))
    ponta(k, xa + 3, ya + 2.5, xa, ya, k.azul, 4.0)
    ponta(k, 4 + r, 27 - 5, 4 + r, 26.5, k.azul, 4.0)
    texto(k, 19, 6, 12, 12, "°", 13, k.laranja)


def _cadeia(k):                       # cotas seguidas, ponta com ponta
    xs = (3, 12, 21, 29)
    linha(k, 2, 27, 30, 27, k.cinza, 2.0)
    for x in xs:
        k.ponto(x, 27)
    for x0, x1 in zip(xs, xs[1:]):
        _cota_h(k, x0, x1, 14, 24, 3.2)


def _base(k):                         # cotas empilhadas a partir da mesma base (traço laranja à esquerda)
    xs = (12, 20, 29)
    linha(k, 3, 3, 3, 29, k.laranja, 2.2)
    linha(k, 3, 29, 30, 29, k.cinza, 1.6)
    for i, x in enumerate(xs):
        y = 24 - 8 * i
        linha(k, x, 28, x, y - 2, k.cinza, 0.9)
        seta(k, 3, y, x, y, k.azul, 1.3, 3.4, duas=True)


def _bola(k, x, y, r, s, cor=None, px=None):
    cor = cor or k.azul
    k.pen(cor, 1.6)
    k.p.setBrush(BRANCO)
    k.p.drawEllipse(QPointF(x, y), r, r)
    k.p.setBrush(Qt.NoBrush)
    texto(k, x - r, y - r, 2 * r, 2 * r, s, px or int(r * 1.3), cor)


def _balao(k):                        # círculo com o nº do item e a linha até a barra
    linha(k, 5, 28, 12, 19, k.cinza, 1.4)
    k.ponto(5, 28)
    _bola(k, 19, 12, 9, "1", px=12)


def _autobalao(k):                    # três balões numerados ligados a uma barra
    linha(k, 2, 29, 30, 29, k.cinza, 2.4)
    for x, y, s in ((6, 9, "1"), (16, 16, "2"), (26, 7, "3")):
        linha(k, x, y + 5, x, 28, k.cinza, 1.0)
        _bola(k, x, y, 5.2, s, px=8)


def _nota(k):                         # "A" grande e as linhas do texto
    texto(k, 1, 3, 14, 18, "A", 17, k.azul)
    for x0, y in ((16, 9), (16, 15), (3, 23), (3, 28)):
        linha(k, x0, y, 29 if y != 28 else 20, y, k.cinza, 1.6)


def _notas_gerais(k):                 # quadro com a faixa de título e itens numerados
    ret(k, 2, 3, 28, 26, k.cinza, BRANCO, 1.3)
    ret(k, 2, 3, 28, 6, k.azul, k.azul, 1.0)
    for i, y in enumerate((14, 20, 26)):
        texto(k, 3, y - 4, 6, 8, str(i + 1), 7, k.laranja)
        linha(k, 10, y, 27, y, k.cinza, 1.3)


def _chamada_detalhe(k):              # cantoneira com o círculo tracejado e o símbolo com a letra
    k.pen(k.cinza, 1.4)
    k.p.setBrush(CINZA_CLARO)
    k.p.drawPolygon(pol((3, 6), (8, 6), (8, 22), (24, 22), (24, 27), (3, 27)))
    k.p.setBrush(Qt.NoBrush)
    k.pen(k.azul, 1.5, Qt.DashLine)
    k.p.drawEllipse(QPointF(7, 23), 7, 7)
    linha(k, 12, 18, 18, 12, k.azul, 1.2)
    _bola(k, 23, 8, 6.5, "A", px=10)



def _corte(k):                        # linha de corte traço-ponto com as setas e as letras
    linha(k, 4, 18, 28, 18, k.laranja, 1.4, Qt.DashDotLine)
    for x in (4, 28):
        linha(k, x, 15, x, 21, k.laranja, 3.0)
        seta(k, x, 17, x, 7, k.azul, 1.6, 4.5)
    texto(k, 7, 5, 7, 11, "A", 10, k.azul)
    texto(k, 18, 5, 7, 11, "A", 10, k.azul)


def _solda(k):                        # seta até a junta, linha de referência e o triângulo do filete
    seta(k, 13, 14, 4, 27, k.azul, 1.5, 5.0)
    linha(k, 13, 14, 30, 14, k.azul, 1.5)
    k.pen(k.laranja, 1.4)
    k.p.setBrush(LARANJA_CLARO)
    k.p.drawPolygon(pol((18, 14), (18, 22), (26, 14)))
    k.p.setBrush(Qt.NoBrush)
    texto(k, 15, 2, 12, 11, "5", 10, k.cinza)



def _nota_chamada(cor_seta=None):     # seta até a peça, traço e as linhas do texto
    def f(k):
        cor = cor_seta or k.azul
        seta(k, 14, 11, 4, 27, cor, 1.6, 5.5)
        linha(k, 14, 11, 18, 11, cor, 1.6)
        for y, x1 in ((7, 30), (12, 28), (17, 30)):
            linha(k, 20, y, x1, y, cor if cor_seta else k.cinza, 1.6)
    return f


def _ligacoes(k):                     # pilar, diagonal com a chapa de ligação e a nota TÍP.
    linha(k, 6, 2, 6, 30, k.cinza, 4.0)
    k.pen(k.laranja, 1.2)
    k.p.setBrush(LARANJA_CLARO)
    k.p.drawPolygon(pol((8, 14), (8, 26), (18, 26)))
    k.p.setBrush(Qt.NoBrush)
    linha(k, 9, 24, 29, 4, k.azul, 3.2)
    for x, y in ((10.5, 19), (10.5, 23.5)):
        k.ponto(x, y)


DESENHOS = {"dt_cota_inteligente": _inteligente, "dt_cota_angular": _angular, "dt_cota_cadeia": _cadeia,
            "dt_cota_base": _base, "dt_balao": _balao, "dt_autobalao": _autobalao, "dt_nota": _nota,
            "dt_notas_gerais": _notas_gerais, "dt_chamada_detalhe": _chamada_detalhe, "dt_corte": _corte,
            "dt_solda": _solda, "dt_nota_chamada": _nota_chamada(), "dt_nota_chamada_vermelha": _nota_chamada(VERMELHO),
            "dt_ligacoes": _ligacoes}
