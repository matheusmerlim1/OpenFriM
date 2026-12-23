"""Animações dos campos de perfil e das ferramentas de chapa (23/dez, revisão de todos os balões dos campos: as cotas
do Meus perfis mostravam só a troca de forma de perfil e a solda/furo/chanfro/reforço mostravam a treliça):

- Meus perfis: seção I (d, b, tf, tw, r), tubo (D, t), tubo retangular (r) e cantoneira (abas) com a cota do campo;
- Solda (perna do filete), Furo (diâmetro, parafuso), Chanfro (distância), Tampa (recuo);
- Reforço: d1/d2 (pernas), d3/d4 (pontas retas), chanfro do canto, raio da borda, posição, lado da espessura."""
from __future__ import annotations

import math
from functools import partial

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor, QPen

from interface.dica_campo_pincel import campo, dec, degrau, destacar, fase, mm
from interface.dica_cena_util import etiqueta, secao_i

AZUL, CHAPA, SOLDA = "#1e88e5", "#b0bec5", "#ef6c00"


def _ret(q, r: QRectF, cor=CHAPA, borda="#607d8b", alfa=255):
    q.poligono([r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft()], cor, alfa, borda=borda)


# ---- seções do Meus perfis -------------------------------------------------------------------------------------------
def _secao(q, t, var):
    """Seção I: a dimensão do campo muda com a cota em destaque."""
    s = fase(t)
    d = 60 + 40 * s if var == "d" else 90.0
    b = 40 + 50 * s if var == "b" else 70.0
    tf = 5 + 9 * s if var == "tf" else 9.0
    tw = 3 + 9 * s if var == "tw" else 6.0
    c = QPointF(q.W / 2, 68)
    secao_i(q, c, b, d, tf, tw, AZUL)
    if var == "r":
        r = 3 + 8 * s
        q.ponto(c + QPointF(tw / 2 + r * 0.6, -d / 2 + tf + r * 0.6), "#c51162", r * 0.6)
        q.destaque = "r = " + mm(8 + 16 * s)
        etiqueta(q, QPointF(c.x() + 70, c.y() - 30), q.destaque, "#c51162")
        return
    v = {"d": (150 + 250 * s), "b": (75 + 125 * s), "tf": (6 + 14 * s), "tw": (4 + 10 * s)}[var]
    if var == "d":
        destacar(q, c + QPointF(b / 2, d / 2), c + QPointF(b / 2, -d / 2), mm(v), -14)
    elif var == "b":
        destacar(q, c + QPointF(-b / 2, d / 2), c + QPointF(b / 2, d / 2), mm(v), 10)
    elif var == "tf":
        destacar(q, c + QPointF(b / 2, -d / 2 + tf), c + QPointF(b / 2, -d / 2), dec(v, 1), -14)
    else:
        destacar(q, c + QPointF(-tw / 2, 0), c + QPointF(tw / 2, 0), dec(v, 1), 40)


def _tubo(q, t, var):
    """Tubo circular (D, t) ou retangular (raio dos cantos)."""
    s = fase(t)
    c = QPointF(q.W / 2, 68)
    p = q.p
    if var == "r":
        r = 3 + 18 * s
        p.setPen(QPen(QColor(AZUL), 7))
        p.drawRoundedRect(QRectF(c.x() - 40, c.y() - 50, 80, 100), r, r)
        q.n += 1
        q.destaque = "r = " + mm(5 + 30 * s)
        etiqueta(q, QPointF(c.x() + 80, c.y() - 40), q.destaque, "#c51162")
        return
    D = 50 + 40 * s if var == "D" else 80.0
    e = 3 + 9 * s if var == "t" else 6.0
    p.setPen(QPen(QColor(AZUL), e))
    p.drawEllipse(c, D / 2 - e / 2, D / 2 - e / 2)
    q.n += 1
    if var == "D":
        destacar(q, c + QPointF(-D / 2, D / 2 + 4), c + QPointF(D / 2, D / 2 + 4), dec(48.3 + 120 * s, 1), 8)
    else:
        destacar(q, c + QPointF(D / 2 - e, 0), c + QPointF(D / 2, 0), dec(2.6 + 8 * s, 1), -30)


def _cantoneira(q, t, aba):
    """Cantoneira: espessura da aba horizontal (tf) ou vertical (tw)."""
    s = fase(t)
    e1 = 4 + 12 * s if aba == "h" else 8.0
    e2 = 4 + 12 * s if aba == "v" else 8.0
    x0, y0 = 90.0, 112.0
    _ret(q, QRectF(x0, y0 - e1, 80, e1), AZUL, "#0d47a1", 200)
    _ret(q, QRectF(x0, y0 - 80, e2, 80), AZUL, "#0d47a1", 200)
    if aba == "h":
        destacar(q, QPointF(x0 + 80, y0), QPointF(x0 + 80, y0 - e1), dec(4 + 12 * s, 1), -14)
    else:
        destacar(q, QPointF(x0, y0 - 80), QPointF(x0 + e2, y0 - 80), dec(4 + 12 * s, 1), -10)


# ---- solda, furo, chanfro, tampa -------------------------------------------------------------------------------------
def _solda(q, t):
    """Perna do filete: o triângulo do cordão cresce no encontro."""
    s = fase(t)
    a = 6 + 22 * s
    _ret(q, QRectF(20, 100, 220, 14))
    _ret(q, QRectF(110, 20, 14, 80))
    q.poligono([QPointF(124, 100), QPointF(124 + a, 100), QPointF(124, 100 - a)], SOLDA, 255, borda="#bf360c")
    destacar(q, QPointF(124, 118), QPointF(124 + a, 118), mm(3 + 9 * s), 8)


def _furo(q, t, parafuso=False):
    """Diâmetro do furo (ou o parafuso escolhido: M → furo com folga)."""
    s = fase(t)
    _ret(q, QRectF(40, 20, 180, 100))
    if parafuso:
        k = degrau(t, 3, 1.0)
        nome, d = (("M16", 18), ("M20", 22), ("M24", 26))[k]
        r = d * 1.3
        q.destaque = f"{nome} → Ø {d}"
    else:
        d = 12 + 20 * s
        r = d * 1.3
    c = QPointF(130, 70)
    q.poligono([c + QPointF(r / 2 * x, r / 2 * y) for x, y in _CIRC], "#fbfcfe", 255, borda="#455a64")
    if parafuso:
        q.poligono([c + QPointF(r / 2.6 * x, r / 2.6 * y) for x, y in _CIRC[::4]], "#78909c", 255)
        etiqueta(q, QPointF(130, 12), q.destaque, "#c51162")
    else:
        destacar(q, c + QPointF(-r / 2, r / 2 + 4), c + QPointF(r / 2, r / 2 + 4), mm(d), 10)


_CIRC = [(math.cos(k * math.pi / 12), math.sin(k * math.pi / 12)) for k in range(24)]


def _chanfro(q, t):
    """Chanfro (distância): o canto da chapa é cortado a d de cada lado."""
    s = fase(t)
    d = 10 + 40 * s
    x0, y0, x1, y1 = 40.0, 20.0, 220.0, 120.0
    q.poligono([QPointF(x0, y0), QPointF(x1 - d, y0), QPointF(x1, y0 + d), QPointF(x1, y1), QPointF(x0, y1)], CHAPA,
               255, borda="#607d8b")
    destacar(q, QPointF(x1 - d, y0), QPointF(x1, y0), mm(10 + 40 * s), -8)


def _recuo_tampa(q, t):
    """Tampa: recuo da ponta do tubo para dentro."""
    s = fase(t)
    r = 2 + 30 * s
    _ret(q, QRectF(20, 50, 200, 40), "#90caf9", "#1565c0")
    q.linha(QPointF(220 - r, 46), QPointF(220 - r, 94), "#455a64", 6.0)
    if r > 3:
        destacar(q, QPointF(220 - r, 100), QPointF(220, 100), mm(r * 2), 10)
    else:
        q.destaque = "0"


# ---- reforço (mão de reforço) ----------------------------------------------------------------------------------------
def _reforco(q, t, var):
    """Reforço no canto de duas barras: pernas d1/d2, pontas d3/d4, chanfro do canto e raio da borda."""
    s = fase(t)
    cx, cy = 50.0, 110.0
    q.linha(QPointF(cx - 6, cy), QPointF(240, cy), AZUL, 10.0)                 # barra 1 (deitada)
    q.linha(QPointF(cx, cy + 6), QPointF(cx, 8), AZUL, 10.0)                   # barra 2 (em pé)
    d1 = 60 + 90 * s if var == "d1" else 110.0
    d2 = 40 + 50 * s if var == "d2" else 80.0
    d3 = 4 + 22 * s if var == "d3" else 12.0
    d4 = 4 + 22 * s if var == "d4" else 12.0
    ch = 3 + 16 * s if var == "ch" else 6.0
    y0, x0 = cy - 5, cx + 5
    pts = [QPointF(x0 + ch, y0), QPointF(x0 + d1, y0), QPointF(x0 + d1, y0 - d3), QPointF(x0 + d4, y0 - d2),
           QPointF(x0, y0 - d2), QPointF(x0, y0 - ch)]
    if var == "raio":
        k = 0.2 + 0.7 * s
        meio = (pts[2] + pts[3]) / 2
        pts = pts[:3] + [meio + QPointF(-14 * k, -14 * k)] + pts[3:]
    q.poligono(pts, CHAPA, 255, borda="#455a64")
    if var == "d1":
        destacar(q, QPointF(x0, cy + 8), QPointF(x0 + d1, cy + 8), mm(d1 * 2), 8)
    elif var == "d2":
        destacar(q, QPointF(cx - 8, y0), QPointF(cx - 8, y0 - d2), mm(d2 * 2), 12)
    elif var == "d3":
        destacar(q, QPointF(x0 + d1 + 4, y0), QPointF(x0 + d1 + 4, y0 - d3), mm(d3 * 2), -12)
    elif var == "d4":
        destacar(q, QPointF(x0, y0 - d2 - 4), QPointF(x0 + d4, y0 - d2 - 4), mm(d4 * 2), -8)
    elif var == "ch":
        destacar(q, QPointF(x0, y0 + 2), QPointF(x0 + ch, y0 + 2), mm(ch * 2), 16)
    else:
        q.destaque = "R " + mm(40 + 120 * s)
        etiqueta(q, QPointF(190, 30), q.destaque, "#c51162")


def _posicao(q, t):
    """Posição do reforço no perfil: alma, mesa de cima, mesa de baixo, os dois lados (seção vista de frente)."""
    k = degrau(t, 4, 0.9)
    c = QPointF(q.W / 2, 70)
    secao_i(q, c, 70, 90, 9, 6, AZUL)
    rs = {0: [QRectF(c.x() - 3, c.y() - 36, 6, 72)], 1: [QRectF(c.x() - 35, c.y() - 51, 70, 6)],
          2: [QRectF(c.x() - 35, c.y() + 45, 70, 6)], 3: [QRectF(c.x() - 30, c.y() - 36, 6, 72),
                                                         QRectF(c.x() + 24, c.y() - 36, 6, 72)]}[k]
    for r in rs:
        _ret(q, r, "#ef6c00", "#bf360c")
    q.destaque = ("centro (alma)", "mesa de cima", "mesa de baixo", "dois lados")[k]
    etiqueta(q, QPointF(c.x(), 130), q.destaque, "#c51162")


def _lado(q, t):
    """Lado da espessura: a chapa cresce no meio, para cima ou para baixo do plano de referência."""
    k = degrau(t, 3, 1.0)
    y = 70.0
    q.linha(QPointF(20, y), QPointF(240, y), "#c51162", 1.2, tracejado=True)
    e = 20.0
    top = {0: y - e / 2, 1: y - e, 2: y}[k]
    _ret(q, QRectF(40, top, 180, e))
    q.destaque = ("no meio", "para cima", "para baixo")[k]
    etiqueta(q, QPointF(130, 120), q.destaque, "#c51162")


TIPOS = {f"sec_{v}": campo(partial(_secao, var=v)) for v in ("d", "b", "tf", "tw", "r")}
TIPOS.update({"sec_D": campo(partial(_tubo, var="D")), "sec_t": campo(partial(_tubo, var="t")),
              "sec_rr": campo(partial(_tubo, var="r")), "sec_L_tf": campo(partial(_cantoneira, aba="h")),
              "sec_L_tw": campo(partial(_cantoneira, aba="v")), "solda_perna": campo(_solda),
              "furo_d": campo(_furo), "furo_parafuso": campo(partial(_furo, parafuso=True)),
              "chanfro_d": campo(_chanfro), "tampa_recuo": campo(_recuo_tampa), "reforco_pos": campo(_posicao),
              "reforco_lado": campo(_lado)})
TIPOS.update({f"reforco_{v}": campo(partial(_reforco, var=v)) for v in ("d1", "d2", "d3", "d4", "ch", "raio")})
