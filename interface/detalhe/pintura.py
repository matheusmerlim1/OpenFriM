"""Pintura das primitivas do detalhamento (nucleo/detalhe/primitivas) num QPainter em mm, y para baixo (a cena e o
PDF usam a mesma): linhas, lotes de linhas (QPainterPath feito 1×), textos com a altura em mm, círculos, polígonos
e imagens. Texto desenhado com uma fonte de 100 px escalada para a altura pedida: fica texto de verdade no PDF."""
from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QImage, QPainterPath, QPen, QPolygonF

BASE = 100.0
_FONTE = None
_METRICAS = None
_IMAGENS: dict = {}


def fonte() -> QFont:
    global _FONTE, _METRICAS
    if _FONTE is None:
        _FONTE = QFont("Arial")
        _FONTE.setPixelSize(int(BASE))
        _METRICAS = QFontMetricsF(_FONTE)
    return _FONTE


def metricas() -> QFontMetricsF:
    fonte()
    return _METRICAS


def largura_texto(s: str, h: float) -> float:
    """Largura real do texto (mm) com altura h — o que a tela e o PDF desenham."""
    return metricas().horizontalAdvance(str(s)) * h / BASE


# Tempo: caminhos dos lotes grandes guardados pelo conteúdo (trocar de folha, arrastar, desfazer e o PDF refazem os
# mesmos lotes das vistas); teto de memória dos bytes guardados — passou, esvazia
_LOTES: dict = {}
LOTE_MIN = 256                      # segmentos: lote menor é feito na hora
LOTES_MAX_BYTES = 96 * 2 ** 20
_lotes_bytes = [0]


def _caminho(a) -> QPainterPath:
    p = QPainterPath()
    for x1, y1, x2, y2 in a.reshape(-1, 4).tolist():  # floats do Python: os mesmos valores, sem escalar do numpy
        p.moveTo(x1, -y1)
        p.lineTo(x2, -y2)
    return p


def caminho_lote(arr) -> QPainterPath:
    a = np.ascontiguousarray(np.asarray(arr, float).reshape(-1, 2, 2))
    if len(a) < LOTE_MIN:
        return _caminho(a)
    b = a.tobytes()
    ch = (a.shape, hash(b))
    g = _LOTES.get(ch)
    if g is not None and g[0] == b:
        return QPainterPath(g[1])                        # cópia implícita (compartilhada até alguém mudar)
    p = _caminho(a)
    if _lotes_bytes[0] + len(b) > LOTES_MAX_BYTES:
        _LOTES.clear()
        _lotes_bytes[0] = 0
    _LOTES[ch] = (b, p)
    _lotes_bytes[0] += len(b)
    return QPainterPath(p)


def _imagem(fonte_img):
    ch = fonte_img if isinstance(fonte_img, str) else id(fonte_img)
    if ch not in _IMAGENS:
        img = QImage()
        if isinstance(fonte_img, (bytes, bytearray)):
            img.loadFromData(bytes(fonte_img))
        else:
            img.load(str(fonte_img))
        _IMAGENS[ch] = img
    return _IMAGENS[ch]


def retangulo(prims, caminhos: dict) -> QRectF:
    """Retângulo que contém as primitivas (y para baixo)."""
    xs, ys = [], []
    for k, p in enumerate(prims):
        t = p[0]
        if t == "l":
            xs += [p[1], p[3]]
            ys += [-p[2], -p[4]]
        elif t in ("ls", "lc", "le"):
            r = caminhos[k].boundingRect()
            if not r.isEmpty() or r.width() or r.height():
                xs += [r.left(), r.right()]
                ys += [r.top(), r.bottom()]
        elif t == "t":
            w = largura_texto(p[4], p[3]) + p[3]
            xs += [p[1] - w, p[1] + w]
            ys += [-p[2] - w, -p[2] + w] if p[6] else [-p[2] - 1.2 * p[3], -p[2] + 1.2 * p[3]]
        elif t == "c":
            xs += [p[1] - p[3], p[1] + p[3]]
            ys += [-p[2] - p[3], -p[2] + p[3]]
        elif t == "p":
            xs += [q[0] for q in p[1]]
            ys += [-q[1] for q in p[1]]
        elif t == "img":
            xs += [p[1], p[1] + p[3]]
            ys += [-p[2] - p[4], -p[2]]
    if not xs:
        return QRectF()
    return QRectF(min(xs) - 1, min(ys) - 1, max(xs) - min(xs) + 2, max(ys) - min(ys) + 2)


def _texto(pt, p, cor):
    _, x, y, h, s, al, ang = p
    if not str(s):
        return
    f = fonte()
    m = metricas()
    w = m.horizontalAdvance(str(s))
    dx = {"e": 0.0, "c": -w / 2, "d": -w}[al[0]]
    dy = 0.0 if al[1] == "b" else m.capHeight() / 2
    pt.save()
    pt.translate(x, -y)
    if ang:
        pt.rotate(-ang)
    pt.scale(h / BASE, h / BASE)
    pt.setFont(f)
    pt.setPen(QPen(cor))
    pt.drawText(QPointF(dx, dy), str(s))
    pt.restore()


def pintar(pt, prims, caminhos: dict, cor: QColor, realce: bool = False):
    """realce = item selecionado: tudo na cor de seleção (inclusive os lotes com cor própria "lc")."""
    for k, p in enumerate(prims):
        t = p[0]
        if t == "t":
            _texto(pt, p, cor)
            continue
        if t == "img":
            img = _imagem(p[5])
            if not img.isNull():
                r = QRectF(p[1], -p[2] - p[4], p[3], p[4])
                s = min(r.width() / img.width(), r.height() / img.height())
                w, h = img.width() * s, img.height() * s
                pt.drawImage(QRectF(r.x() + (r.width() - w) / 2, r.y() + (r.height() - h) / 2, w, h), img)
            continue
        esp = p[-1] if t in ("l", "ls", "c", "le") else p[2] if t == "lc" else 0.18
        caneta = QPen(QColor(p[3]) if t == "lc" and not realce else cor, esp)
        caneta.setCapStyle(Qt.FlatCap)
        if t == "le":                                    # eixo/linha de centro: traço-ponto (mm do papel)
            from nucleo.detalhe.primitivas import TRACO_PONTO
            caneta.setDashPattern([d / max(esp, 1e-3) for d in TRACO_PONTO])
        pt.setPen(caneta)
        if t == "l":
            pt.drawLine(QPointF(p[1], -p[2]), QPointF(p[3], -p[4]))
        elif t in ("ls", "lc", "le"):
            pt.drawPath(caminhos[k])
        elif t == "c":
            pt.setBrush(Qt.NoBrush)
            pt.drawEllipse(QPointF(p[1], -p[2]), p[3], p[3])
        elif t == "p":
            pt.setBrush(QBrush(cor) if p[2] else Qt.NoBrush)
            pt.drawPolygon(QPolygonF([QPointF(a, -b) for a, b in p[1]]))
            pt.setBrush(Qt.NoBrush)


def caminhos(prims) -> dict:
    return {k: caminho_lote(p[1]) for k, p in enumerate(prims) if p[0] in ("ls", "lc", "le")}


def distancia(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])
