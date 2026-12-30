"""Animações dos campos e botões do grupo "Análise inteligente" de Configurar cascas… (casca-5, 29/dez): passadas,
partes escolhidas, regra e geometria da ligação, escolher barras / ligações, limpar e mostrar o que vira casca."""
from __future__ import annotations

from PySide6.QtCore import QPointF

from interface.dica_campo_pincel import campo, degrau, fase
from interface.dica_cena_util import etiqueta
from interface.dica_quadro import COR

LARANJA, CINZA, AZUL, VERDE = "#ef6c00", "#78909c", "#1565c0", "#2e7d32"


def _ret(q, x0, y0, x1, y1, cor, alfa=255, borda=None):
    q.poligono([QPointF(x0, y0), QPointF(x1, y0), QPointF(x1, y1), QPointF(x0, y1)], cor, alfa, borda=borda)


def _portico(q, cor=None):
    """Pórtico em linhas: dois pilares e a viga (as barras)."""
    for a, b in (((40, 112), (40, 34)), ((220, 112), (220, 34)), ((40, 34), (220, 34))):
        q.linha(QPointF(*a), QPointF(*b), cor or COR["viga"], 3.0)


def _passadas(q, t):
    """Passadas: 1ª em barras; os trechos acima do limite viram casca e a passada mista se repete até convergir."""
    k = degrau(t, 3, 1.3)
    _portico(q)
    if k >= 1:
        for x in (40, 220):
            _ret(q, x - 10, 26, x + 10, 48, LARANJA, 120, LARANJA)
    if k == 2:
        _ret(q, 110, 28, 150, 40, "#e53935", 120, "#e53935")
    q.destaque = f"passada {k + 1}"
    etiqueta(q, QPointF(130, 128), q.destaque, AZUL if k == 0 else LARANJA)


def _partes(q, t):
    """Partes escolhidas: ficam casca (o resto barra) ou ficam barra (o resto casca)."""
    k = degrau(t, 2, 1.6)
    for i, x in enumerate((40, 100, 160, 220)):
        esc = i in (1, 2)
        casca = esc if k == 0 else not esc
        if casca:
            _ret(q, x - 9, 34, x + 9, 108, LARANJA, 140, LARANJA)
        else:
            q.linha(QPointF(x, 108), QPointF(x, 34), COR["viga"], 3.0)
        if esc:
            q.ponto(QPointF(x, 24), AZUL, 4)
    q.destaque = ("ficam casca", "ficam barra")[k]
    etiqueta(q, QPointF(130, 128), "escolhidas " + q.destaque, LARANJA if k == 0 else AZUL)


def _regra(q, t):
    """Regra da ligação: o pilar passa e a viga para na face dele, ou a viga passa e o pilar para na face dela."""
    k = degrau(t, 2, 1.6)
    if k == 0:
        _ret(q, 60, 20, 80, 118, COR["viga"], 200)
        _ret(q, 80, 40, 220, 56, COR["viga"], 120)
    else:
        _ret(q, 50, 40, 220, 56, COR["viga"], 200)
        _ret(q, 60, 56, 80, 118, COR["viga"], 120)
    q.destaque = ("pilar passa", "viga passa")[k]
    etiqueta(q, QPointF(150, 100), q.destaque, LARANJA)


def _geometria(q, t):
    """Geometria da ligação: paredes aparadas e soldadas (nós comuns) ou corpo rígido no nó."""
    k = degrau(t, 2, 1.6)
    if k == 0:
        _ret(q, 60, 20, 80, 118, COR["viga"], 200)
        _ret(q, 80, 40, 210, 56, COR["viga"], 120)
        for y in range(42, 56, 4):
            q.ponto(QPointF(80, y), LARANJA, 2.5)
    else:
        q.linha(QPointF(70, 118), QPointF(70, 20), COR["viga"], 3.0)
        q.linha(QPointF(70, 48), QPointF(210, 48), COR["viga"], 3.0)
        for a in (QPointF(70, 30), QPointF(110, 48), QPointF(70, 66)):
            q.linha(QPointF(70, 48), a, "#e53935", 1.4, tracejado=True)
    q.destaque = ("real (soldada)", "corpo rígido")[k]
    etiqueta(q, QPointF(150, 100), q.destaque, LARANJA if k == 0 else "#e53935")


def _esc_barras(q, t):
    """+ Barras escolhidas: as barras selecionadas na vista entram nas partes (a barra inteira)."""
    _portico(q, CINZA)
    a = fase(t)
    q.linha(QPointF(40, 34), QPointF(40 + 180 * a, 34), LARANJA, 6.0)
    q.seta(QPointF(130, 92), QPointF(130, 42), AZUL)
    q.destaque = "barra escolhida"
    etiqueta(q, QPointF(130, 128), "+ " + q.destaque, LARANJA)


def _esc_lig(q, t):
    """+ Ligações escolhidas: os nós selecionados viram ligação em casca (trecho de cada barra junto deles)."""
    _portico(q, CINZA)
    r = 6 + 10 * fase(t)
    for x in (40, 220):
        _ret(q, x - r, 34 - r, x + r, 34 + r, LARANJA, 140, LARANJA)
        q.ponto(QPointF(x, 34), AZUL, 4)
    q.destaque = "nó escolhido"
    etiqueta(q, QPointF(130, 128), "+ ligação no " + q.destaque, LARANJA)


def _limpar(q, t):
    """Limpar partes: as escolhas somem (o modo Escolher partes fica sem partes)."""
    _portico(q)
    alfa = int(160 * (1 - fase(t)))
    for x in (40, 220):
        _ret(q, x - 10, 26, x + 10, 48, LARANJA, max(alfa, 1), LARANJA if alfa > 40 else CINZA)
    q.destaque = "sem partes"
    etiqueta(q, QPointF(130, 128), q.destaque, CINZA)


def _mostrar(q, t):
    """Mostrar o que vira casca: realça na vista, antes de rodar, as barras e os nós que viram casca."""
    _portico(q)
    if degrau(t, 2, 0.8) == 0:
        for x in (40, 220):
            _ret(q, x - 12, 24, x + 12, 50, VERDE, 90, VERDE)
        q.linha(QPointF(110, 34), QPointF(150, 34), VERDE, 7.0)
    q.destaque = "realçado na vista"
    etiqueta(q, QPointF(130, 128), q.destaque, VERDE)


TIPOS = {"casca_passadas": campo(_passadas), "casca_partes": campo(_partes), "casca_regra": campo(_regra),
         "casca_geometria": campo(_geometria), "casca_esc_barras": campo(_esc_barras),
         "casca_esc_lig": campo(_esc_lig), "casca_limpar_partes": campo(_limpar), "casca_mostrar": campo(_mostrar)}
