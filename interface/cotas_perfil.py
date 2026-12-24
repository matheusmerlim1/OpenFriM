"""Cotas do perfil (d, b, tf, tw, r / Ø, t) desenhadas sobre a seção — no Editar perfil e no Alinhamento do perfil
do Membro estrutural (pedido de 15/dez: "coloque umas cotas do perfil junto com a bolinha para alinhar")."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPen, QPolygonF

SIMBOLO = {"d": "d", "bf": "b", "tf": "tf", "tw": "tw", "r": "r"}


def na_tela(tudo, largura: float, altura: float, mg: float):
    """Seção (pontos `tudo`, sistema do perfil) centrada e na maior escala que cabe no quadro largura × altura com
    margem mg: (T(x, y) → QPointF, esc, caixa (x0, y0, x1, y1)). Era a mesma conta no Editar perfil e no perfil
    composto (rodada 21)."""
    (x0, y0), (x1, y1) = tudo.min(axis=0), tudo.max(axis=0)
    esc = min((largura - 2 * mg) / max(x1 - x0, 1e-9), (altura - 2 * mg) / max(y1 - y0, 1e-9))
    cx, cy = largura / 2, altura / 2

    def T(x, y):
        return QPointF(cx + (x - (x0 + x1) / 2) * esc, cy - (y - (y0 + y1) / 2) * esc)
    return T, esc, (x0, y0, x1, y1)


def desenhar_cotas(p, fm: str, v: dict, T, caixa, esc: float, fonte, largura: float, girar=lambda d: d):
    """T(x, y) → ponto na tela (sistema do perfil de nucleo.perfil_editavel); caixa = (x0, y0, x1, y1) da seção;
    girar(desl) gira o afastamento das cotas junto com o desenho (perfil girado)."""
    x0, y0, x1, y1 = caixa
    f = QFont(fonte)
    f.setPointSizeF(8.5)
    p.setFont(f)
    cor = QColor("#e65100")

    def cota(a: QPointF, b: QPointF, txt: str, desl: QPointF):
        """Linha de cota de a a b afastada por desl, com setas e o texto no meio."""
        desl = girar(desl)
        a2, b2 = a + desl, b + desl
        p.setPen(QPen(QColor("#90a4ae"), 0.8, Qt.DashLine))
        p.drawLine(a, a2)
        p.drawLine(b, b2)
        p.setPen(QPen(cor, 1.2))
        p.drawLine(a2, b2)
        for q, o in ((a2, b2), (b2, a2)):
            d = np.array([o.x() - q.x(), o.y() - q.y()])
            n = np.linalg.norm(d)
            if n < 1e-9:
                continue
            d /= n
            pe = np.array([-d[1], d[0]])
            pts = [q, QPointF(q.x() + 7 * d[0] + 3 * pe[0], q.y() + 7 * d[1] + 3 * pe[1]),
                   QPointF(q.x() + 7 * d[0] - 3 * pe[0], q.y() + 7 * d[1] - 3 * pe[1])]
            p.setBrush(cor)
            p.drawPolygon(QPolygonF(pts))
        m = (a2 + b2) / 2
        r = QRectF(m.x() - 60, m.y() - 9, 120, 18)
        if abs(a2.x() - b2.x()) < 1:                       # cota vertical: texto ao lado
            r = QRectF(m.x() - 124 if desl.x() < 0 else m.x() + 4, m.y() - 9, 120, 18)
            al = (Qt.AlignRight if desl.x() < 0 else Qt.AlignLeft) | Qt.AlignVCenter
        else:
            r.translate(0, -11 if desl.y() < 0 else 11)
            al = Qt.AlignCenter
        p.setPen(cor)
        p.drawText(r, al, txt)

    def fmt(k):
        return f"{SIMBOLO[k]} = {v.get(k, 0):g}"
    if fm in ("Pipe", "O"):
        cota(T(x0, 0), T(x1, 0), f"Ø {v['d']:g}", QPointF(0, -(y1 - y0) / 2 * esc - 18))
        if fm == "Pipe":
            p.setPen(cor)
            p.drawText(T(0, (y0 + y1) / 2) + QPointF(-20, 4), f"t = {v['tw']:g}")
        return
    if fm == "L":                                             # d do lado do talão, tf na ponta da aba
        cota(T(x1, y0), T(x1, y1), fmt("d"), QPointF(24, 0))
    else:
        cota(T(x0, y0), T(x0, y1), fmt("d"), QPointF(-24, 0))
    cota(T(x0, y0), T(x1, y0), fmt("bf"), QPointF(0, 24))
    if fm == "R":
        return
    tf, tw = v.get("tf", 0), v.get("tw", 0)
    if fm in ("I", "C", "Box"):                               # mesa de cima
        xm = x1
        cota(T(xm, y1 - tf), T(xm, y1), fmt("tf"), QPointF(24, 0))
    elif fm == "T":
        cota(T(x1, y1 - tf), T(x1, y1), fmt("tf"), QPointF(24, 0))
    elif fm == "L":
        cota(T(x0, y0), T(x0, y0 + tf), fmt("tf"), QPointF(-24, 0))
    xa = {"I": -tw / 2, "T": -tw / 2, "C": x0, "Box": x0, "L": x1 - tw}[fm]
    ya = y0 + 0.3 * (y1 - y0) if fm != "T" else y0 + (y1 - y0 - tf) / 3      # fora do centroide (bolinha)
    cota(T(xa, ya), T(xa + tw, ya), fmt("tw"), QPointF(0, 0))
    if v.get("r"):
        p.setPen(cor)
        p.drawText(QRectF(4, 4, largura - 8, 16), Qt.AlignRight, f"r = {v['r']:g}")
