"""Desenho de cada quadro das mini animações das dicas (interface.dica_roteiro): o que a ferramenta já fez com os
cliques dados + a prévia "elástica" até o cursor, como na vista do esboço."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen, QPolygonF

AZUL, PREVIA, VERMELHO, LARANJA, CINZA = "#1565c0", "#00897b", "#e53935", "#ef6c00", "#78909c"


def _pen(p, cor, w=2.0, estilo=Qt.SolidLine):
    q = QPen(QColor(cor), w, estilo)
    q.setCapStyle(Qt.RoundCap)
    p.setPen(q)
    p.setBrush(Qt.NoBrush)


def _pt(p, q, cor=LARANJA, r=3.2):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(cor))
    p.drawEllipse(q, r, r)
    p.setBrush(Qt.NoBrush)


def _txt(p, q, s, cor="#004d40"):
    p.setPen(QColor(cor))
    p.drawText(QRectF(q.x() - 40, q.y() - 18, 80, 16), Qt.AlignCenter, s)


def _circ(c, a, b):
    """Centro e raio do círculo por 3 pontos (None se alinhados)."""
    ax, ay, bx, by, cx, cy = a.x(), a.y(), b.x(), b.y(), c.x(), c.y()
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-9:
        return None
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    return QPointF(ux, uy), math.hypot(ax - ux, ay - uy)


def _arco3(p, a, b, m):
    """Arco de a até b passando por m."""
    r = _circ(a, b, m)
    if r is None:
        p.drawLine(a, b)
        return
    c, R = r
    ang = [math.degrees(math.atan2(-(q.y() - c.y()), q.x() - c.x())) for q in (a, m, b)]
    span = (ang[2] - ang[0]) % 360
    if (ang[1] - ang[0]) % 360 > span:
        span -= 360
    p.drawArc(QRectF(c.x() - R, c.y() - R, 2 * R, 2 * R), int(ang[0] * 16), int(span * 16))


def desenhar(p, chave, P, cur, n, fim, fundo):
    """P = pontos dos alvos (pixels); cur = cursor; n = cliques já dados; fim = animação terminada."""
    elastico = [*P[:n], cur] if not fim else P[:n]
    F = [(QPointF(a, b), QPointF(c, d)) for a, b, c, d in fundo]
    cortado = chave in ("tesoura", "aparar") and n >= 1
    for i, (a, b) in enumerate(F):
        if cortado and i == 0:
            meio = F[1][0].x()
            _pen(p, AZUL)
            p.drawLine(a, QPointF(meio, a.y()))
            continue
        _pen(p, AZUL, 4.0 if chave == "membro" and n else 2.0,
             Qt.DashDotLine if chave == "espelhar" and i == 0 else Qt.SolidLine)
        if chave == "remover_tubo" and i == 2 and n:
            continue                                       # tubo removido: o tracejado vermelho fica no lugar
        if chave == "selecionar" and n:
            _pen(p, "#4da6ff", 3.5)
        p.drawLine(a, b)
    if chave in ("tesoura", "aparar") and n == 0 and abs(cur.y() - F[0][0].y()) < 6 and cur.x() > F[1][0].x():
        _pen(p, VERMELHO, 4.5)                       # passando o mouse: o trecho que sai fica vermelho
        p.drawLine(QPointF(F[1][0].x(), F[0][0].y()), F[0][1])
    if chave in ("linha", "linha_centro", "deslocar") and len(elastico) >= 2:
        _pen(p, AZUL if n >= 2 else PREVIA, 2.2, Qt.DashDotLine if chave == "linha_centro" else Qt.SolidLine)
        if chave == "deslocar":
            dy = elastico[-1].y() - F[0][0].y()
            _pen(p, PREVIA, 2.0, Qt.DashLine)
            p.drawLine(F[0][0] + QPointF(0, dy), F[0][1] + QPointF(0, dy))
        else:
            p.drawLine(elastico[0], elastico[1])
            if chave == "linha" and abs(elastico[1].y() - elastico[0].y()) < 1.5 and n >= 2:
                _txt(p, (elastico[0] + elastico[1]) / 2, "— H —", AZUL)
    elif chave == "linha_meio" and len(elastico) >= 2:
        _pen(p, AZUL if n >= 2 else PREVIA, 2.2)
        p.drawLine(elastico[0] * 2 - elastico[1], elastico[1])
    elif chave in ("retangulo", "ret_centro") and len(elastico) >= 2:
        a, b = elastico[0], elastico[1]
        if chave == "ret_centro":
            a = a * 2 - b
        _pen(p, AZUL if n >= 2 else PREVIA, 2.2)
        p.drawRect(QRectF(a, b).normalized())
    elif chave == "ret_3p" and len(elastico) >= 2:
        _pen(p, AZUL if n >= 3 else PREVIA, 2.2)
        if len(elastico) == 2:
            p.drawLine(elastico[0], elastico[1])
        else:
            a, b, c = elastico[:3]
            ux, uy = b.x() - a.x(), b.y() - a.y()
            L = math.hypot(ux, uy) or 1
            nx, ny = -uy / L, ux / L
            h = (c.x() - b.x()) * nx + (c.y() - b.y()) * ny
            d = QPointF(nx * h, ny * h)
            p.drawPolygon(QPolygonF([a, b, b + d, a + d]))
    elif chave == "circulo" and len(elastico) >= 2:
        c, b = elastico[0], elastico[1]
        R = math.hypot(b.x() - c.x(), b.y() - c.y())
        _pen(p, AZUL if n >= 2 else PREVIA, 2.2)
        p.drawEllipse(c, R, R)
        _txt(p, b, f"R = {R * 10:.0f}")
    elif chave == "arco_centro" and len(elastico) >= 2:
        c, a = elastico[0], elastico[1]
        R = math.hypot(a.x() - c.x(), a.y() - c.y())
        _pen(p, AZUL if n >= 3 else PREVIA, 2.2)
        if len(elastico) == 2:
            p.drawLine(c, a)
        else:
            b = elastico[2]
            a0 = math.degrees(math.atan2(-(a.y() - c.y()), a.x() - c.x()))
            a1 = math.degrees(math.atan2(-(b.y() - c.y()), b.x() - c.x()))
            p.drawArc(QRectF(c.x() - R, c.y() - R, 2 * R, 2 * R), int(a0 * 16), int(((a1 - a0) % 360) * 16))
    elif chave == "arco_3p" and len(elastico) >= 2:
        _pen(p, AZUL if n >= 3 else PREVIA, 2.2)
        if len(elastico) == 2:
            p.drawLine(elastico[0], elastico[1])
        else:
            _arco3(p, elastico[0], elastico[1], elastico[2])
    elif chave == "arco_tangente" and len(elastico) >= 2:
        a, b = elastico[0], elastico[1]
        _pen(p, AZUL if n >= 2 else PREVIA, 2.2)
        cam = QPainterPath(a)
        cam.quadTo(QPointF(b.x(), a.y()), b)               # sai na direção da linha (tangente)
        p.drawPath(cam)
    elif chave in ("ponto", "dividir") and n >= 1:
        q = P[0]
        _pen(p, PREVIA, 3.0)
        p.drawLine(q, F[0][1])                             # o segundo pedaço (a linha foi dividida)
        _pt(p, q)
        _txt(p, q, "2 linhas" if chave == "dividir" else "ponto")
    elif chave == "estender" and n >= 1:
        _pen(p, LARANJA, 2.2, Qt.DashLine)
        p.drawLine(F[0][1], QPointF(F[1][0].x(), F[0][1].y()))
    elif chave == "cota" and len(elastico) >= 2:
        y = elastico[1].y() if n < 2 else P[1].y()
        a, b = F[0]
        _pen(p, CINZA, 1.2)
        p.drawLine(a, QPointF(a.x(), y))
        p.drawLine(b, QPointF(b.x(), y))
        _pen(p, "#37474f", 1.4)
        p.drawLine(QPointF(a.x(), y), QPointF(b.x(), y))
        _txt(p, QPointF((a.x() + b.x()) / 2, y), "2000", "#37474f")
    elif chave == "trelica" and n >= 1:
        a, b = F[0]
        _pen(p, AZUL, 1.8)
        h = 22
        p.drawLine(a + QPointF(0, -h), b + QPointF(0, -h))
        k = 6
        for i in range(k + 1):
            x = a.x() + (b.x() - a.x()) * i / k
            p.drawLine(QPointF(x, a.y()), QPointF(x, a.y() - h))
            if i < k:
                x2 = a.x() + (b.x() - a.x()) * (i + 1) / k
                p.drawLine(QPointF(x, a.y()), QPointF(x2, a.y() - h))
    elif chave in ("torre", "andaime") and n >= 1:
        a, b = F[0]
        _pen(p, AZUL, 1.8)
        niv, col = (4, 2) if chave == "torre" else (3, 4)
        alt = 0.18 * p.window().height() if hasattr(p, "window") else 20
        for j in range(niv + 1):
            y = a.y() - alt * j
            p.drawLine(QPointF(a.x(), y), QPointF(b.x(), y))
        for i in range(col + 1):
            x = a.x() + (b.x() - a.x()) * i / col
            p.drawLine(QPointF(x, a.y()), QPointF(x, a.y() - alt * niv))
        for j in range(niv):
            p.drawLine(QPointF(a.x(), a.y() - alt * j), QPointF(a.x() + (b.x() - a.x()) / col, a.y() - alt * (j + 1)))
    elif chave == "contrav" and n >= 2:
        (a, b), (c, d) = F[0], F[1]
        _pen(p, LARANJA, 1.8)
        for j in range(3):
            y0 = a.y() + (b.y() - a.y()) * j / 3
            y1 = a.y() + (b.y() - a.y()) * (j + 1) / 3
            p.drawLine(QPointF(a.x(), y0), QPointF(c.x(), y0))
            p.drawLine(QPointF(a.x(), y0), QPointF(c.x(), y1))
            p.drawLine(QPointF(c.x(), y0), QPointF(a.x(), y1))
    elif chave == "fixacao" and n >= 1:
        q = P[0]
        _pen(p, "#2e7d32", 2.0)
        p.drawPolygon(QPolygonF([q, q + QPointF(-9, 14), q + QPointF(9, 14)]))
        p.drawLine(q + QPointF(-13, 16), q + QPointF(13, 16))
    elif chave in ("forca", "distribuida") and n >= 1:
        _pen(p, VERMELHO, 2.0)
        xs = [P[0].x()] if chave == "forca" else [F[0][0].x() + (F[0][1].x() - F[0][0].x()) * i / 6 for i in range(7)]
        y = P[0].y() if chave == "forca" else F[0][0].y()
        for x in xs:
            p.drawLine(QPointF(x, y - 30), QPointF(x, y - 3))
            p.drawPolyline(QPolygonF([QPointF(x - 4, y - 9), QPointF(x, y - 3), QPointF(x + 4, y - 9)]))
        if chave == "distribuida":
            p.drawLine(QPointF(xs[0], y - 30), QPointF(xs[-1], y - 30))
    _ferramentas_tubo(p, chave, P, n, F)
    from interface.dica_roteiro_extra import ROTEIROS_EXTRA
    if chave in ROTEIROS_EXTRA:                            # demais ícones (16/dez): efeito depois do clique
        from interface.dica_desenho_extra import desenhar_extra
        return desenhar_extra(p, chave, P, n, F)
    for q in P[:n]:
        if chave not in ("tesoura", "aparar", "selecionar", "membro", "trelica", "torre", "andaime"):
            _pt(p, q)


def cursor(p, q, clicando):
    """Seta do mouse; clicando = círculo do clique em volta da ponta."""
    if clicando:
        _pen(p, LARANJA, 2.0)
        p.drawEllipse(q, 9, 9)
    seta = QPolygonF([q, q + QPointF(0, 17), q + QPointF(4.5, 13), q + QPointF(8, 20), q + QPointF(10.5, 19),
                      q + QPointF(7, 12), q + QPointF(12, 12)])
    p.setPen(QPen(QColor("#ffffff"), 1.2))
    p.setBrush(QColor("#212121"))
    p.drawPolygon(seta)
    p.setBrush(Qt.NoBrush)


def _ferramentas_tubo(p, chave, P, n, F):
    """Andaime tubo a tubo, cabo, link, espelhar e animar (balões de 16/dez)."""
    if chave == "incluir_tubo" and n >= 2:
        _pen(p, "#1e88e5", 5.0)
        p.drawLine(P[0], P[1])                             # o tubo novo entre os dois pontos
    elif chave == "remover_tubo" and n >= 1:
        _pen(p, VERMELHO, 1.6, Qt.DashLine)
        p.drawLine(F[2][0], F[2][1])                       # a diagonal clicada sai (fica só o tracejado)
    elif chave == "tubo" and n >= 1:
        a, b = F[0]
        _pen(p, AZUL, 2.0)
        for d in (-5, 5):                                  # 3 tubos juntos (feixe)
            p.drawLine(a + QPointF(0, d), b + QPointF(0, d))
        _txt(p, (a + b) / 2 + QPointF(0, -10), "3 tubos")
    elif chave == "cabo" and n >= 1:
        alvo = P[1] if n >= 2 else P[0]
        _pen(p, "#6d4c41", 1.6, Qt.DashLine if n < 2 else Qt.SolidLine)
        p.drawLine(P[0], alvo)
        if n >= 2:
            p.setBrush(QColor("#ffca28"))
            p.drawRect(QRectF(alvo.x() - 16, alvo.y(), 32, 14))
            _txt(p, alvo + QPointF(0, 34), "só tração")
    elif chave == "link" and n >= 2:
        _pen(p, "#8e24aa", 2.2, Qt.DashLine)
        p.drawLine(P[0], P[1])
        _txt(p, (P[0] + P[1]) / 2, "link")
    elif chave == "espelhar" and n >= 1:
        eixo = F[0][0].x()
        a, b = F[1]
        _pen(p, PREVIA, 2.2)
        p.drawLine(QPointF(2 * eixo - a.x(), a.y()), QPointF(2 * eixo - b.x(), b.y()))
    elif chave == "animar" and n >= 1:
        a, b = F[0]
        _pen(p, CINZA, 1.0, Qt.DashLine)
        p.drawLine(a, b)
        _pen(p, AZUL, 2.4)
        cam = QPainterPath(a)
        cam.quadTo((a + b) / 2 + QPointF(0, 40), b)        # deformada
        p.drawPath(cam)
