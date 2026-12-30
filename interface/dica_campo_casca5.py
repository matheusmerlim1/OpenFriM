"""Animações dos campos novos de Configurar cascas… (casca-5, 29/dez): a chapa que vira casca sobre a viga e o modo
de análise inteligente (barras no vão, cascas nas ligações e nos trechos mais tensionados)."""
from __future__ import annotations

from PySide6.QtCore import QPointF

from interface.dica_campo_pincel import campo, degrau, fase
from interface.dica_cena_util import etiqueta
from interface.dica_quadro import COR

LARANJA, CINZA, AZUL = "#ef6c00", "#78909c", "#1565c0"


def _viga(q, x0=30.0, x1=230.0, y=80.0, h=26.0):
    """Perfil I em vista lateral (mesas e alma)."""
    q.poligono([QPointF(x0, y), QPointF(x1, y), QPointF(x1, y + 4), QPointF(x0, y + 4)], COR["viga"], 255)
    q.poligono([QPointF(x0, y + h), QPointF(x1, y + h), QPointF(x1, y + h + 4), QPointF(x0, y + h + 4)],
               COR["viga"], 255)
    q.poligono([QPointF(x0, y + 4), QPointF(x1, y + 4), QPointF(x1, y + h), QPointF(x0, y + h)], COR["viga"], 90)


def _chapas(q, t):
    """Chapa só carga / diafragma: vira casca (pousa na mesa, presa em cada estação) ou fica como carga nas vigas."""
    casca = degrau(t, 2, 1.6) == 0
    _viga(q)
    if casca:
        q.poligono([QPointF(30, 70), QPointF(230, 70), QPointF(230, 80), QPointF(30, 80)], "#b0bec5", 255,
                   borda="#37474f")
        for k in range(11):
            x = 30 + 20 * k
            q.linha(QPointF(x, 75), QPointF(x, 82), LARANJA, 1.6)
        q.destaque = "casca"
        etiqueta(q, QPointF(130, 122), "vira casca", LARANJA)
    else:
        for k in range(9):
            x = 42 + 22 * k
            q.seta(QPointF(x, 48 + 6 * fase(t)), QPointF(x, 76), COR["carga"])
        q.destaque = "carga"
        etiqueta(q, QPointF(130, 122), "carga nas vigas", CINZA)


def _inteligente(q, t):
    """Análise inteligente: o vão fica barra (linha) e as ligações / o trecho mais tensionado viram casca."""
    k = degrau(t, 3, 1.3)
    q.linha(QPointF(40, 112), QPointF(40, 30), COR["viga"], 3.0)
    q.linha(QPointF(220, 112), QPointF(220, 30), COR["viga"], 3.0)
    q.linha(QPointF(40, 30), QPointF(220, 30), COR["viga"], 3.0)
    for c in (QPointF(40, 30), QPointF(220, 30)):
        if k >= 1:
            q.poligono([c + QPointF(-12, -8), c + QPointF(12, -8), c + QPointF(12, 14), c + QPointF(-12, 14)],
                       LARANJA, 120, borda=LARANJA)
    if k == 2:
        q.poligono([QPointF(110, 24), QPointF(150, 24), QPointF(150, 36), QPointF(110, 36)], "#e53935", 120,
                   borda="#e53935")
    q.destaque = ("barras", "ligações em casca", "+ trecho tensionado")[k]
    etiqueta(q, QPointF(130, 126), q.destaque, AZUL if k == 0 else LARANJA)


def _modo_int(q, t):
    """Modo da análise inteligente: automático, tudo casca, tudo barra ou escolher as partes."""
    k = degrau(t, 4, 1.2)
    nomes = ("Automático", "Tudo casca", "Tudo barra", "Escolher partes")
    for i, nm in enumerate(nomes):
        y = 18 + 24 * i
        q.poligono([QPointF(50, y), QPointF(210, y), QPointF(210, y + 20), QPointF(50, y + 20)],
                   "#fff3e0" if i == k else "#ffffff", 255, borda=LARANJA if i == k else CINZA)
        q.texto(QPointF(130, y + 10), nm, "#263238", fundo=False)
    q.destaque = nomes[k]


def _limite(q, t):
    """Limite de razão: trechos com razão acima dele (1ª passada em barras) viram casca."""
    lim = 0.5 + 0.4 * fase(t)
    xs = [40 + 20 * i for i in range(10)]
    rs = [0.3, 0.45, 0.6, 0.85, 0.95, 0.9, 0.7, 0.5, 0.4, 0.35]
    for x, r in zip(xs, rs):
        cor = LARANJA if r >= lim else CINZA
        q.poligono([QPointF(x, 112), QPointF(x + 16, 112), QPointF(x + 16, 112 - 80 * r), QPointF(x, 112 - 80 * r)],
                   cor, 200)
    y = 112 - 80 * lim
    q.linha(QPointF(34, y), QPointF(244, y), "#e53935", 1.6, tracejado=True)
    q.destaque = f"{lim:.2f}".replace(".", ",")
    etiqueta(q, QPointF(130, 18), "razão ≥ " + q.destaque, LARANJA)


def _trecho(q, t):
    """Comprimento da ligação em casca: trecho de cada barra junto do nó que vira casca."""
    c = 20 + 40 * fase(t)
    q.linha(QPointF(30, 70), QPointF(230, 70), COR["viga"], 3.0)
    q.poligono([QPointF(30, 60), QPointF(30 + c, 60), QPointF(30 + c, 80), QPointF(30, 80)], LARANJA, 140,
               borda=LARANJA)
    q.ponto(QPointF(30, 70), "#263238", 4)
    q.destaque = f"{round(c * 10)} mm"
    etiqueta(q, QPointF(130, 110), "trecho em casca " + q.destaque, LARANJA)


TIPOS = {"casca_chapas": campo(_chapas), "casca_inteligente": campo(_inteligente), "casca_modo_int": campo(_modo_int),
         "casca_limite": campo(_limite), "casca_trecho": campo(_trecho)}
