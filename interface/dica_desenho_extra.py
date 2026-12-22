"""Efeito, depois do clique, de cada roteiro de interface.dica_roteiro_extra (16/dez: animação em todos os ícones).
Chamado por interface.dica_desenho.desenhar depois das linhas de fundo; F = linhas de fundo (pares de QPointF),
P = pontos clicados, n = cliques já dados."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPolygonF

from interface.dica_desenho import AZUL, CINZA, LARANJA, PREVIA, VERMELHO, _pen, _txt

FUNDO = "#fbfcfe"
CORES = ("#1e88e5", "#43a047", "#fdd835", "#fb8c00", "#e53935")


def _apagar(p, a, b, w=5.0):
    _pen(p, FUNDO, w)
    p.drawLine(a, b)


def _seta(p, a, b, cor=VERMELHO):
    _pen(p, cor, 2.0)
    p.drawLine(a, b)
    d = b - a
    L = math.hypot(d.x(), d.y()) or 1.0
    u, v = QPointF(d.x() / L, d.y() / L), QPointF(-d.y() / L, d.x() / L)
    p.drawPolyline(QPolygonF([b - u * 6 + v * 4, b, b - u * 6 - v * 4]))


def _poligono(p, pts, cor, alfa=70):
    c = QColor(cor)
    c.setAlpha(alfa)
    p.setPen(Qt.NoPen)
    p.setBrush(c)
    p.drawPolygon(QPolygonF(pts))
    p.setBrush(Qt.NoBrush)


def _cantos(F):
    return [a for a, _b in F]


def _esboco(p, chave, P, F):
    if chave == "esboco":
        _poligono(p, _cantos(F), "#90caf9", 90)
        _txt(p, P[0] + QPointF(0, 30), "esboço aberto", AZUL)
    elif chave == "plano":
        _pen(p, PREVIA, 1.6, Qt.DashLine)
        for a, b in F:
            p.drawLine(a + QPointF(0, -16), b + QPointF(0, -16))
        _txt(p, P[0] + QPointF(0, -20), "plano novo", PREVIA)
    elif chave == "normal":
        for a, b in F:
            _apagar(p, a, b)
        r = QRectF(F[0][1].x(), F[0][1].y(), F[2][0].x() - F[0][1].x(), F[2][1].y() - F[0][1].y())
        _pen(p, AZUL, 2.0)
        p.drawRect(r)
        _txt(p, r.center(), "de frente", AZUL)
    elif chave == "padrao_linear":
        a, b = F[0]
        _pen(p, PREVIA, 2.0)
        for k in range(1, 4):
            d = QPointF(k * 45, 0)
            p.drawLine(a + d, b + d)
        _seta(p, QPointF(a.x(), b.y() + 10), QPointF(a.x() + 135, b.y() + 10), PREVIA)
    elif chave == "padrao_circular":
        c, q = F[0]
        _pen(p, PREVIA, 2.0)
        for k in range(1, 6):
            t = math.radians(60 * k)
            dx, dy = q.x() - c.x(), q.y() - c.y()
            p.drawLine(c, QPointF(c.x() + dx * math.cos(t) - dy * math.sin(t), c.y() + dx * math.sin(t) + dy * math.cos(t)))
    elif chave == "converter":
        _pen(p, AZUL, 3.0)
        p.drawLine(F[0][0], F[0][1])
        _txt(p, P[0] + QPointF(0, 26), "projetada no esboço", AZUL)
    elif chave == "construcao":
        _apagar(p, *F[0])
        _pen(p, LARANJA, 2.0, Qt.DashDotLine)
        p.drawLine(*F[0])
        _txt(p, P[0] + QPointF(0, -8), "construção", LARANJA)
    elif chave == "apagar":
        _apagar(p, *F[1])
        _pen(p, VERMELHO, 1.0, Qt.DotLine)
        p.drawLine(*F[1])
    elif chave == "relacao":
        _apagar(p, *F[0])
        y = (F[0][0].y() + F[0][1].y()) / 2
        _pen(p, AZUL, 2.0)
        p.drawLine(QPointF(F[0][0].x(), y), QPointF(F[0][1].x(), y))
        _txt(p, QPointF(P[0].x(), y - 4), "— Horizontal", "#2e7d32")


def _perfil(p, chave, P, F):
    if chave in ("chapa", "area", "carga_area"):
        _poligono(p, _cantos(F), "#b0bec5" if chave == "chapa" else "#a5d6a7", 140 if chave == "chapa" else 90)
        if chave == "carga_area":
            for k in range(5):
                x = F[0][0].x() + (F[0][1].x() - F[0][0].x()) * (k + 0.5) / 5
                _seta(p, QPointF(x, F[0][0].y() - 26), QPointF(x, F[0][0].y() + 18))
        _txt(p, P[0] + QPointF(0, 12), {"chapa": "chapa", "area": "área", "carga_area": "kN/m²"}[chave], "#37474f")
    elif chave == "furo":
        _poligono(p, _cantos(F), "#b0bec5", 140)
        p.setBrush(QColor(FUNDO))
        _pen(p, "#37474f", 1.6)
        p.drawEllipse(P[0], 12, 12)
        p.setBrush(Qt.NoBrush)
    elif chave == "chanfro":
        c = F[0][1]
        _apagar(p, c + QPointF(-20, 0), c, 4), _apagar(p, c, c + QPointF(0, 20), 4)
        _pen(p, AZUL, 2.0)
        p.drawLine(c + QPointF(-20, 0), c + QPointF(0, 20))
    elif chave in ("canto", "reforco", "solda"):
        c = F[0][1]
        _pen(p, AZUL, 6.0)
        p.drawLine(F[0][0], c), p.drawLine(c, F[1][1])
        if chave == "reforco":
            _poligono(p, [c + QPointF(4, 4), c + QPointF(40, 4), c + QPointF(4, 40)], "#78909c", 200)
        elif chave == "solda":
            _poligono(p, [c + QPointF(3, 3), c + QPointF(16, 3), c + QPointF(3, 16)], LARANJA, 230)
            _txt(p, c + QPointF(40, 30), "solda", LARANJA)
        else:
            _txt(p, c + QPointF(46, 30), "canto ok", AZUL)
    elif chave == "aparar_membro":
        _pen(p, AZUL, 6.0)
        p.drawLine(*F[0])
        _apagar(p, F[1][0], P[0] + QPointF(0, -4), 8)
        _pen(p, AZUL, 6.0)
        p.drawLine(P[0], F[1][1])
    elif chave == "tampa":
        _pen(p, AZUL, 6.0)
        p.drawLine(*F[0])
        p.fillRect(QRectF(P[0].x() - 9, P[0].y() - 5, 18, 5), QColor("#455a64"))
    elif chave == "corte":
        _pen(p, AZUL, 6.0)
        p.drawLine(*F[0])
        _apagar(p, P[0] + QPointF(-8, -3), P[0] + QPointF(8, -3), 4)
        _txt(p, P[0] + QPointF(0, 28), "recorte", "#37474f")
    elif chave in ("estr_perfil", "res_perfil"):
        a, b = F[0]
        _poligono(p, [a + QPointF(0, -7), b + QPointF(0, -7), b + QPointF(0, 7), a + QPointF(0, 7)],
                  "#1e88e5" if chave == "estr_perfil" else "#43a047", 160)
        _txt(p, P[0] + QPointF(0, 30), "perfil 3D" if chave == "estr_perfil" else "resultado no perfil", "#37474f")


def _resultado(p, chave, P, F):
    if chave in ("vento", "gravidade"):
        if chave == "vento":
            for k in range(3):
                y = F[0][1].y() + 12 + k * 18
                _seta(p, QPointF(F[0][0].x() - 40, y), QPointF(F[0][0].x() - 4, y), "#0288d1")
            _txt(p, QPointF(F[0][0].x() - 22, F[0][1].y()), "vento", "#0288d1")
        else:
            m = (F[1][0] + F[1][1]) / 2
            _seta(p, m + QPointF(0, 12), m + QPointF(0, 46))
            _txt(p, m + QPointF(22, 46), "−Z", VERMELHO)
    elif chave in ("rodar", "res_desloc"):
        _pen(p, VERMELHO if chave == "res_desloc" else "#2e7d32", 2.2)
        d = QPointF(12, 0)
        cam = QPainterPath(F[0][0])
        cam.quadTo(F[0][0] + QPointF(4, -30), F[0][1] + d)
        cam.lineTo(F[2][0] + d)
        cam.quadTo(F[2][1] + QPointF(4, -30), F[2][1])
        p.drawPath(cam)
        _txt(p, P[0] + QPointF(0, 26), "análise ok" if chave == "rodar" else "deslocamento", "#37474f")
    elif chave == "verificar_modelo":                       # apoios, carga, perfil e material conferidos
        _seta(p, (F[1][0] + F[1][1]) / 2 + QPointF(0, -40), (F[1][0] + F[1][1]) / 2 + QPointF(0, -4))
        _pen(p, "#2e7d32", 3.0)
        for a in (F[0][0], F[2][1]):
            p.drawPolyline(QPolygonF([a + QPointF(-6, 0), a + QPointF(-1, 5), a + QPointF(8, -6)]))
        _txt(p, P[0] + QPointF(0, 26), "modelo ok", "#2e7d32")
    elif chave in ("res_tensao", "razao", "figura_u"):
        for k, (a, b) in enumerate(F):
            _pen(p, CORES[(k * 2) % 5], 4.0)
            p.drawLine(a, b)
        if chave == "razao":
            _txt(p, P[0] + QPointF(0, 26), "0,82", "#37474f")
    elif chave in ("res_esforco", "diagrama", "valores", "fadiga"):
        a, b = F[0]
        if chave == "fadiga":
            _pen(p, "#8e24aa", 1.6)
            cam = QPainterPath(a)
            for k in range(1, 41):
                x = a.x() + (b.x() - a.x()) * k / 40
                cam.lineTo(QPointF(x, a.y() - 18 * math.sin(k * math.pi / 5)))
            p.drawPath(cam)
            _txt(p, P[0] + QPointF(0, 38), "ciclos de tensão", "#8e24aa")
            return
        pts = [QPointF(a.x() + (b.x() - a.x()) * k / 20, a.y() + 36 * math.sin(math.pi * k / 20)) for k in range(21)]
        _poligono(p, [a, *pts, b], "#ef5350", 90)
        if chave == "valores":
            _txt(p, pts[10] + QPointF(0, 18), "12,5 kN·m", "#b71c1c")
    elif chave == "legenda":
        for k in range(5):
            p.fillRect(QRectF(P[0].x() - 8, 20 + k * 18, 10, 18), QColor(CORES[4 - k]))
    elif chave == "icamento":
        _pen(p, "#6d4c41", 1.6)
        for x in (F[0][0].x() + 20, F[0][1].x() - 20):
            p.drawLine(P[0] + QPointF(0, 6), QPointF(x, F[0][0].y()))
        _txt(p, P[0] + QPointF(30, 20), "gancho", "#6d4c41")
    elif chave == "abracadeira":
        _pen(p, LARANJA, 3.0)
        p.drawEllipse(P[0], 8, 8)
        _txt(p, P[0] + QPointF(34, 28), "abraçadeira", LARANJA)


def desenhar_extra(p, chave, P, n, F):
    """Efeito da ferramenta depois do clique (nada antes)."""
    if n < 1:
        return
    _esboco(p, chave, P, F)
    _perfil(p, chave, P, F)
    _resultado(p, chave, P, F)
    _pen(p, CINZA, 1.0)
