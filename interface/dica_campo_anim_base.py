"""Peças das mini animações das dicas dos campos (interface.dica_campo_anim): cores, cota em destaque, treliça
plana de lado, seção vista de frente e número — separadas do arquivo dos tipos (r22)."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor

from interface.dica_desenho import _pen, _pt

AZUL, COTA, ESBOCO, CINZA, FUNDO = "#1565c0", "#c51162", "#e53935", "#90a4ae", "#fbfcfe"


def _p(x, y) -> QPointF:
    return QPointF(x, y)


def _cota(p, a: QPointF, b: QPointF, txt: str, lado: float = -10.0):
    """Cota em destaque entre a e b (afastada `lado` px na perpendicular), com setas e o número."""
    dx, dy = b.x() - a.x(), b.y() - a.y()
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    nx, ny = -uy * lado, ux * lado
    qa, qb = _p(a.x() + nx, a.y() + ny), _p(b.x() + nx, b.y() + ny)
    _pen(p, COTA, 1.0)
    p.drawLine(a, qa)
    p.drawLine(b, qb)
    _pen(p, COTA, 1.8)
    p.drawLine(qa, qb)
    s = min(6.0, L / 3)
    for q, sg in ((qa, 1), (qb, -1)):
        p.drawLine(q, _p(q.x() + sg * (ux * s) - uy * s * 0.5, q.y() + sg * (uy * s) + ux * s * 0.5))
        p.drawLine(q, _p(q.x() + sg * (ux * s) + uy * s * 0.5, q.y() + sg * (uy * s) - ux * s * 0.5))
    m = _p((qa.x() + qb.x()) / 2 + nx * 0.9, (qa.y() + qb.y()) / 2 + ny * 0.9)
    w = max(48.0, p.fontMetrics().horizontalAdvance(txt) + 8.0)         # caixa do tamanho do número (nunca corta)
    r = QRectF(m.x() - w / 2, m.y() - 8, w, 16)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(COTA))
    p.drawRoundedRect(r, 3, 3)
    p.setBrush(Qt.NoBrush)
    p.setPen(QColor("#ffffff"))
    p.drawText(r, Qt.AlignCenter, txt)


def _trelica(p, x0, x1, yb, h, paineis, padrao="x", mont_pontas=True, pontas=False, cor=AZUL):
    """Treliça plana de lado: banzos, montantes e diagonais. Devolve as estações (x)."""
    yt = yb - h
    xs = [x0 + (x1 - x0) * k / paineis for k in range(paineis + 1)]
    _pen(p, cor, 2.2)
    p.drawLine(_p(x0, yb), _p(x1, yb))
    p.drawLine(_p(x0, yt), _p(x1, yt))
    _pen(p, cor, 1.4)
    for k, x in enumerate(xs):
        if (0 < k < paineis and padrao != "warren") or ((k in (0, paineis)) and mont_pontas):
            p.drawLine(_p(x, yb), _p(x, yt))
    for k in range(paineis):
        a, b = xs[k], xs[k + 1]
        if padrao == "x":
            p.drawLine(_p(a, yb), _p(b, yt))
            p.drawLine(_p(a, yt), _p(b, yb))
        elif padrao == "pratt" and k < paineis / 2 or padrao == "warren" and k % 2 == 0:
            p.drawLine(_p(a, yt), _p(b, yb))
        else:
            p.drawLine(_p(a, yb), _p(b, yt))
    if pontas:
        _pen(p, cor, 2.2)
        for x, d in ((x0, -22), (x1, 22)):
            p.drawLine(_p(x, yb), _p(x + d, yb - h / 2))
            p.drawLine(_p(x, yt), _p(x + d, yb - h / 2))
            _pt(p, _p(x + d, yb - h / 2), ESBOCO, 3.0)
    return xs


def _secao(p, c: QPointF, n: int, b: float, h: float, giro: float = 0.0, cor=AZUL):
    """Seção da treliça vista de frente: n banzos (bolinhas) ligados."""
    if n == 2:
        pts = [(0.0, h / 2), (0.0, -h / 2)]
    elif n == 3:
        pts = [(-b / 2, h / 3), (b / 2, h / 3), (0.0, -2 * h / 3)]
    else:
        ang = [math.pi / 2 + 2 * math.pi * k / n for k in range(n)]
        pts = [(b / 2 * math.cos(a), h / 2 * math.sin(a)) for a in ang]
        if n == 4:
            pts = [(-b / 2, h / 2), (b / 2, h / 2), (b / 2, -h / 2), (-b / 2, -h / 2)]
    g = math.radians(giro)
    Q = [_p(c.x() + x * math.cos(g) - y * math.sin(g), c.y() + x * math.sin(g) + y * math.cos(g)) for x, y in pts]
    _pen(p, cor, 1.6)
    for i in range(len(Q)):
        if len(Q) > 2 or i == 0:
            p.drawLine(Q[i], Q[(i + 1) % len(Q)])
    for q in Q:
        _pt(p, q, cor, 4.0)
    return Q


def _num(v: float) -> str:
    return f"{v:.0f}"
