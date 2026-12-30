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
    elif chave == "estr_perfil":
        a, b = F[0]
        _poligono(p, [a + QPointF(0, -7), b + QPointF(0, -7), b + QPointF(0, 7), a + QPointF(0, 7)], "#1e88e5", 160)
        _txt(p, P[0] + QPointF(0, 30), "perfil 3D", "#37474f")
    elif chave == "res_perfil":                    # 29/dez: cena própria — as cores do resultado no perfil 3D
        a, b = F[0]
        d = (b - a) / 5
        for k in range(5):                                   # trecho a trecho, cor da escala (azul → vermelho)
            q = a + d * k
            _poligono(p, [q + QPointF(0, -9), q + d + QPointF(0, -9), q + d + QPointF(0, 9), q + QPointF(0, 9)],
                      CORES[k], 210)
        _pen(p, "#37474f", 1.2)
        for y in (-9, -4, 4, 9):                             # mesas e alma do perfil I
            p.drawLine(a + QPointF(0, y), b + QPointF(0, y))
        _txt(p, P[0] + QPointF(0, 34), "cores no perfil 3D", "#37474f")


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
    elif chave == "razao":
        for k, (a, b) in enumerate(F):
            _pen(p, CORES[(k * 2) % 5], 4.0)
            p.drawLine(a, b)
        _txt(p, P[0] + QPointF(0, 26), "0,82", "#37474f")
    elif chave == "res_tensao":                    # 29/dez: gradiente em cada barra (antes = Figura de utilização)
        for a, b in F:
            for k in range(5):
                _pen(p, CORES[(k + 1) % 5 if a.y() == b.y() else k], 4.0)
                p.drawLine(a + (b - a) * (k / 5), a + (b - a) * ((k + 1) / 5))
        _txt(p, P[0] + QPointF(0, 26), "σ von Mises", "#37474f")
    elif chave == "figura_u":                      # utilização de cada barra em %
        for (a, b), u, cor in zip(F, ("45%", "82%", "30%"), ("#43a047", "#fb8c00", "#43a047")):
            _pen(p, cor, 4.0)
            p.drawLine(a, b)
            _txt(p, (a + b) / 2 + QPointF(0, -4), u, cor)
    elif chave == "res_esforco":                   # 29/dez: barra colorida pelo esforço (antes = diagrama)
        a, b = F[0]
        for k in range(10):
            _pen(p, CORES[min(4, int(4 * math.sin(math.pi * (k + 0.5) / 10) + 0.5))], 5.0)
            p.drawLine(a + (b - a) * (k / 10), a + (b - a) * ((k + 1) / 10))
        _txt(p, P[0] + QPointF(0, 30), "M3", "#37474f")
    elif chave in ("diagrama", "valores", "fadiga"):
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
        if chave == "valores":                     # só os números nos pontos da barra (sem o diagrama)
            for k, v in ((3, "8,1"), (10, "12,5 kN·m"), (17, "8,1")):
                q = QPointF(pts[k].x(), a.y())
                p.setPen(Qt.NoPen), p.setBrush(QColor("#b71c1c")), p.drawEllipse(q, 2.5, 2.5)
                p.setBrush(Qt.NoBrush)
                _txt(p, q + QPointF(0, 22 if k == 10 else -6), v, "#b71c1c")
        else:
            _poligono(p, [a, *pts, b], "#ef5350", 90)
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


def _casca(p, chave, P, F):
    """29/dez: Ver malha e Configurar cascas… com cena própria (antes repetiam Resultados: perfis e Chapa)."""
    if chave == "ver_malha":
        c = _cantos(F)
        x0, y0, x1, y1 = c[0].x(), c[0].y(), c[2].x(), c[2].y()
        _pen(p, "#5c6bc0", 1.0)
        for k in range(1, 4):
            x = x0 + (x1 - x0) * k / 4
            p.drawLine(QPointF(x, y0), QPointF(x, y1))
        for k in range(1, 3):
            y = y0 + (y1 - y0) * k / 3
            p.drawLine(QPointF(x0, y), QPointF(x1, y))
        p.setBrush(QColor("#283593"))
        for i in range(5):
            for j in range(4):
                p.drawEllipse(QPointF(x0 + (x1 - x0) * i / 4, y0 + (y1 - y0) * j / 3), 2.2, 2.2)
        p.setBrush(Qt.NoBrush)
        _txt(p, QPointF((x0 + x1) / 2, y1 + 22), "12 elementos", "#283593")
    elif chave == "cfg_casca":
        c = _cantos(F)
        e = QPointF(9, -9)                                   # espessura vista em perspectiva
        _poligono(p, [c[0], c[0] + e, c[1] + e, c[1]], "#78909c", 200)
        _poligono(p, [c[1], c[1] + e, c[2] + e, c[2]], "#546e7a", 200)
        _poligono(p, c, "#90caf9", 170)
        _txt(p, (c[0] + c[2]) / 2 + QPointF(0, 6), "t = 8 mm", "#0d47a1")


def desenhar_extra(p, chave, P, n, F):
    """Efeito da ferramenta depois do clique (nada antes)."""
    if n < 1:
        return
    _esboco(p, chave, P, F)
    _perfil(p, chave, P, F)
    _resultado(p, chave, P, F)
    _casca(p, chave, P, F)
    _pen(p, CINZA, 1.0)
