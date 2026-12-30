"""Ícones do grupo Vistas da aba 9 Detalhamento (29/dez): inserir vista e a paleta (cubo com a face de cada vista:
azul = face que se vê no cubo, laranja = face de trás), vista projetada, ocultar barras, cores por perfil, rótulos,
comprimento no eixo e as linhas ocultas (removidas, tracejadas, visíveis)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor

from interface.icones_detalhe_base import AZUL_CLARO, BRANCO, cubo, linha, mais, olho, ret, seta, texto

FACES = {"iso": (("frente", "topo", "direita"), ()), "frontal": (("frente",), ()), "superior": (("topo",), ()),
         "lateral": ((), ("esquerda",)), "lateral_dir": (("direita",), ()), "inferior": ((), ("baixo",)),
         "posterior": ((), ("fundo",))}


def _inserir(k):                      # cubo + selo de +
    cubo(k, ("frente",), (), 2, 6, 15, 7)
    mais(k, 24.5, 24.5, 6.5)


def _vista(tipo):
    faces, ocultas = FACES[tipo]

    def f(k):
        cubo(k, faces, ocultas)
    return f


def _projetada(k):                    # vista-mãe → vista alinhada ao lado (linhas de chamada tracejadas)
    ret(k, 2, 13, 11, 11, k.azul, AZUL_CLARO, 1.6)
    ret(k, 19, 13, 11, 11, k.azul, None, 1.6)
    for y in (13, 24):
        linha(k, 13, y, 19, y, k.cinza, 1.0, Qt.DashLine)
    seta(k, 6, 7, 26, 7, k.laranja, 1.8, 5.0)


def _ocultar_barras(k):               # duas barras, uma tracejada (escondida), e o olho riscado
    linha(k, 4, 5, 4, 27, k.azul, 3.0)
    linha(k, 4, 6, 26, 6, k.cinza, 2.0, Qt.DashLine)
    linha(k, 10, 27, 26, 6, k.cinza, 2.0, Qt.DashLine)
    olho(k, 20, 21, 9, riscado=True)


def _cores(k):                        # barras de cores diferentes (uma família de perfil cada)
    for y, cor in ((7, "#e53935"), (16, "#43a047"), (25, "#1e88e5")):
        k.pen(k.cinza, 1.0)
        k.p.setBrush(QColor(cor))
        k.p.drawRoundedRect(3, y - 3, 26, 6, 2.5, 2.5)
        k.p.setBrush(Qt.NoBrush)


def _rotulos(k):                      # barra com o nº do item e o comprimento escritos ao longo
    linha(k, 2, 24, 30, 24, k.azul, 3.4)
    texto(k, 1, 7, 10, 14, "3", 13, k.laranja)
    texto(k, 12, 9, 19, 12, "2,5", 10, k.cinza)


def _eixo(k):                         # dois nós e a cota entre os centros, pelo eixo tracejado
    linha(k, 4, 22, 28, 22, k.cinza, 4.0)
    linha(k, 2, 22, 30, 22, k.laranja, 1.0, Qt.DashDotLine)
    for x in (7, 25):
        k.ponto(x, 22)
        linha(k, x, 18, x, 6, k.cinza, 0.9)
    seta(k, 7, 9, 25, 9, k.azul, 1.4, 4.0, duas=True)


def _frente(k):                       # barra da frente (larga, por cima da de trás)
    ret(k, 12, 3, 8, 26, k.azul, BRANCO, 1.6)


def _linhas_ocultas(k):               # duas peças: a de trás tracejada onde está escondida
    ret(k, 3, 11, 18, 14, k.cinza, None, 1.4)
    ret(k, 11, 5, 18, 14, k.azul, BRANCO, 1.6)
    k.pen(k.cinza, 1.2, Qt.DashLine)
    k.p.drawPolyline([QPointF(11, 11), QPointF(21, 11), QPointF(21, 19)])


def _removidas(k):                    # a de trás interrompida na frente da barra
    linha(k, 2, 16, 11, 16, k.cinza, 2.4)
    linha(k, 21, 16, 30, 16, k.cinza, 2.4)
    _frente(k)


def _tracejadas(k):
    _removidas(k)
    linha(k, 12, 16, 20, 16, k.cinza, 1.3, Qt.DashLine)


def _visiveis(k):
    _frente(k)
    linha(k, 2, 16, 30, 16, k.cinza, 2.4)


DESENHOS = {"dt_inserir_vista": _inserir, "dt_projetada": _projetada, "dt_ocultar_barras": _ocultar_barras,
            "dt_cores": _cores, "dt_rotulos": _rotulos, "dt_eixo": _eixo, "dt_linhas_ocultas": _linhas_ocultas,
            "dt_ocultas_removidas": _removidas, "dt_ocultas_tracejadas": _tracejadas, "dt_todas_visiveis": _visiveis}
DESENHOS.update({"dt_vista_" + t: _vista(t) for t in FACES})
