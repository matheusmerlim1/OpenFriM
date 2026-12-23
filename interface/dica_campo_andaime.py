"""Animações dos campos da linga, do guarda-corpo e da mão francesa (23/dez, revisão de todos os balões dos campos:
estes campos mostravam a treliça genérica — "Diâmetro do cabo de aço" fazia a seção da treliça alargar):

- Linga: seção do cabo de aço, elo da corrente, largura da cinta, tipo, WLL (T/WLL), EA (alongamento), peso/m;
- Guarda-corpo: altura do corrimão, travessa intermediária, rodapé, vão entre postes;
- Mão francesa: comprimento do braço, altura e ângulo da inclinada, encontro com a viga, início, coluna na raiz."""
from __future__ import annotations

import math
from functools import partial

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor, QPen

from interface.dica_campo_pincel import campo, dec, degrau, destacar, fase, mm
from interface.dica_cena_util import etiqueta
from interface.dica_quadro import COR

CABO, TUBO, PISO = "#6d4c41", "#455a64", "#90a4ae"


# ---- linga -----------------------------------------------------------------------------------------------------------
def _cabo(q, t):
    """Diâmetro do cabo de aço: a seção do cabo (pernas em volta da alma) cresce."""
    s = fase(t)
    R = 18 + 26 * s
    c = QPointF(q.W / 2, 64)
    for k in range(6):
        a = 2 * math.pi * k / 6
        q.ponto(c + QPointF(R * 0.62 * math.cos(a), R * 0.62 * math.sin(a)), "#8d6e63", R * 0.36)
    q.ponto(c, "#5d4037", R * 0.3)
    destacar(q, c + QPointF(-R, R + 6), c + QPointF(R, R + 6), mm(10 + 22 * s), 8)


def _elo(q, t):
    """Diâmetro do elo: o arame do elo da corrente engrossa."""
    s = fase(t)
    e = 3 + 9 * s
    p = q.p
    p.setPen(QPen(QColor("#607d8b"), e))
    for k in range(3):
        p.drawRoundedRect(QRectF(30 + 66 * k, 46, 70, 36), 18, 18)
    q.n += 1
    destacar(q, QPointF(30 + 66 + 70 / 2, 82 - e / 2), QPointF(30 + 66 + 70 / 2, 82 + e / 2), mm(6 + 16 * s), 40)


def _cinta(q, t):
    """Largura da cinta: a fita fica mais larga."""
    s = fase(t)
    w = 14 + 40 * s
    q.poligono([QPointF(20, 70 - w / 2), QPointF(240, 70 - w / 2), QPointF(240, 70 + w / 2), QPointF(20, 70 + w / 2)],
               "#7e57c2", 230, borda="#4527a0")
    destacar(q, QPointF(236, 70 + w / 2), QPointF(236, 70 - w / 2), mm(30 + 120 * s), -12)


def _peca(q, topo: QPointF, carga: QPointF, cor=CABO, w=2.4):
    q.linha(topo, carga, cor, w)
    q.poligono([carga + QPointF(-30, 0), carga + QPointF(30, 0), carga + QPointF(30, 26), carga + QPointF(-30, 26)],
               "#b0bec5", 255, borda="#607d8b")


def _tipo(q, t):
    """Tipo de linga: cabo de aço, corrente ou cinta."""
    k = degrau(t, 3, 1.1)
    topo, carga = QPointF(130, 10), QPointF(130, 92)
    if k == 1:
        for i in range(8):
            q.ponto(QPointF(130, 16 + 9.5 * i), "#ffffff", 4.0)
        _peca(q, topo, carga, "#607d8b", 0.5)
    else:
        _peca(q, topo, carga, CABO if k == 0 else "#7e57c2", 2.4 if k == 0 else 7.0)
    q.destaque = ("cabo de aço", "corrente", "cinta")[k]
    etiqueta(q, QPointF(200, 40), q.destaque, "#c51162")


def _wll(q, t):
    """WLL: a tração da linga comparada com a carga de trabalho (T/WLL)."""
    s = fase(t)
    wll = 2 + 6 * s
    _peca(q, QPointF(130, 10), QPointF(130, 92))
    r = 3.2 / wll
    q.destaque = f"T/WLL = {dec(r)}"
    etiqueta(q, QPointF(200, 30), f"WLL {dec(wll, 1)} t", "#37474f")
    etiqueta(q, QPointF(200, 56), q.destaque, "#c62828" if r > 1 else "#2e7d32")


def _ea(q, t):
    """EA: com menos rigidez a linga estica mais (divide as forças entre as lingas)."""
    s = fase(t)
    ea = 2000 + 8000 * s
    dl = 30 * 2000 / ea
    _peca(q, QPointF(130, 10), QPointF(130, 70 + dl))
    q.linha(QPointF(80, 70), QPointF(180, 70), "#c51162", 1.0, tracejado=True)
    destacar(q, QPointF(170, 70), QPointF(170, 70 + dl), "ΔL", -14)
    q.destaque = "EA " + mm(ea)
    etiqueta(q, QPointF(60, 30), q.destaque + " kN", "#37474f")


def _peso(q, t):
    """Peso por metro: a linga pesa e entra no peso próprio (seta do peso cresce)."""
    s = fase(t)
    pm = 0.5 + 3.0 * s
    _peca(q, QPointF(130, 10), QPointF(130, 92))
    q.seta(QPointF(150, 30), QPointF(150, 30 + 10 + 14 * s), COR["carga"], 2.0)
    q.destaque = dec(pm, 1) + " kg/m"
    etiqueta(q, QPointF(200, 50), q.destaque, COR["carga"])


# ---- guarda-corpo ----------------------------------------------------------------------------------------------------
def _gc(q, t, var):
    """Guarda-corpo em elevação: corrimão, travessa, rodapé ou vão entre postes mudando."""
    s = fase(t)
    yp = 118.0
    h = 50 + 46 * s if var == "alt" else 86.0
    ht = 18 + 50 * s if var == "trav" else h / 2
    hr = 4 + 22 * s if var == "rod" else 10.0
    vao = 46 + 50 * s if var == "postes" else 70.0
    q.linha(QPointF(6, yp), QPointF(254, yp), PISO, 4.0)
    x, xs = 16.0, []
    while x <= 244:
        xs.append(x)
        x += vao
    for x in xs:
        q.linha(QPointF(x, yp), QPointF(x, yp - h), TUBO, 2.4)
    for y, w in ((yp - h, 2.6), (yp - ht, 1.8), (yp - hr, 1.8)):
        q.linha(QPointF(xs[0], y), QPointF(xs[-1], y), TUBO, w)
    if var == "alt":
        destacar(q, QPointF(xs[-1] + 4, yp), QPointF(xs[-1] + 4, yp - h), mm(900 + 400 * s), -12)
    elif var == "trav":
        destacar(q, QPointF(xs[0] + 20, yp), QPointF(xs[0] + 20, yp - ht), mm(200 + 600 * s), -12)
    elif var == "rod":
        destacar(q, QPointF(xs[0] + 20, yp), QPointF(xs[0] + 20, yp - hr), mm(50 + 250 * s), -12)
    else:
        destacar(q, QPointF(xs[0], yp - h - 4), QPointF(xs[1], yp - h - 4), mm(1200 + 1300 * s), -8)


# ---- mão francesa ----------------------------------------------------------------------------------------------------
def _mao(q, t, var):
    """Mão francesa na torre: viga em balanço, inclinada (altura, ângulo, encontro, início) e coluna na raiz."""
    s = fase(t)
    xt, yv = 40.0, 30.0                                                  # torre (montante) e a viga
    L = 120 + 90 * s if var == "comp" else 180.0
    hi = 30 + 60 * s if var == "alt" else 70.0
    ini = 4 + 50 * s if var == "ini" else 0.0
    enc = 50 + 110 * s if var == "enc" else 120.0
    if var == "ang":
        ang = 25 + 40 * s
        enc = hi / math.tan(math.radians(ang))
    hc = 20 + 60 * s if var == "col" else 0.0
    q.linha(QPointF(xt, 6), QPointF(xt, 134), TUBO, 3.0)
    q.linha(QPointF(xt, yv), QPointF(xt + L, yv), COR["viga"], 3.4)
    pe = QPointF(xt, yv + hi)
    topo = QPointF(xt + ini + enc, yv)
    q.linha(pe, topo, COR["diagonal"], 2.6)
    if hc:
        q.linha(QPointF(xt + ini + 8, yv), QPointF(xt + ini + 8, yv + hc), COR["montante"], 2.6)
    if var == "comp":
        destacar(q, QPointF(xt, yv - 4), QPointF(xt + L, yv - 4), mm(1000 + 1500 * s), -8)
    elif var == "alt":
        destacar(q, QPointF(xt - 4, yv), QPointF(xt - 4, yv + hi), mm(500 + 1000 * s), 12)
    elif var == "enc":
        destacar(q, QPointF(xt, yv - 4), QPointF(topo.x(), yv - 4), mm(500 + 1500 * s), -8)
    elif var == "ini":
        if ini > 6:
            destacar(q, QPointF(xt, yv - 4), QPointF(xt + ini, yv - 4), mm(50 + 600 * s), -8)
        q.destaque = mm(50 + 600 * s)
    elif var == "ang":
        q.destaque = f"{25 + 40 * s:.0f}°"
        etiqueta(q, pe + QPointF(36, -8), q.destaque, "#c51162")
    else:
        destacar(q, QPointF(xt + ini + 14, yv), QPointF(xt + ini + 14, yv + hc), mm(200 + 800 * s), -12)


TIPOS = {"linga_cabo": campo(_cabo), "linga_elo": campo(_elo), "linga_cinta": campo(_cinta),
         "linga_tipo": campo(_tipo), "linga_wll": campo(_wll), "linga_ea": campo(_ea), "linga_peso": campo(_peso)}
TIPOS.update({f"gc_{v}": campo(partial(_gc, var=v)) for v in ("alt", "trav", "rod", "postes")})
TIPOS.update({f"mao_{v}": campo(partial(_mao, var=v)) for v in ("comp", "alt", "ini", "enc", "ang", "col")})
