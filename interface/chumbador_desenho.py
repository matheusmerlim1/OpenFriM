"""Desenho interativo do chumbador (22/dez): widget com a planta e o corte da ancoragem, refeito a cada mudança na
janela "Chumbador (base em concreto)" (interface/chumbador_ui). A geometria sai da função pura
interface/chumbador_esquema.esquema; aqui só se pinta, com cores da paleta (tema claro e escuro). Só visual: não
muda cálculo nem dados salvos."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFontMetrics, QImage, QPainter, QPalette, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from interface import chumbador_esquema as ES

DICA = ("Esquema ilustrativo (não é desenho de norma): planta e corte da ancoragem com as dimensões digitadas, "
        "refeito a cada mudança. Escala proporcional; cota em itálico = fora de escala (valor grande encurtado). "
        "O cone de ruptura 1,5·hef é só ilustração — o cálculo usa as áreas projetadas da verificação.")


def _mistura(a: QColor, b: QColor, t: float) -> QColor:
    return QColor(round(a.red() + (b.red() - a.red()) * t), round(a.green() + (b.green() - a.green()) * t),
                  round(a.blue() + (b.blue() - a.blue()) * t))


def cores(pal: QPalette) -> dict:
    """Cores do desenho a partir da paleta (fundo Base, traço WindowText), legíveis no claro e no escuro."""
    fundo, txt, real = pal.color(QPalette.Base), pal.color(QPalette.WindowText), pal.color(QPalette.Highlight)
    escuro = fundo.lightness() < 128
    return {"fundo": fundo, "texto": txt, "concreto": _mistura(fundo, QColor("#9e9e9e"), 0.35),
            "laje": _mistura(fundo, QColor("#9e9e9e"), 0.22), "placa": _mistura(fundo, QColor("#5c7cfa"), 0.45),
            "graute": _mistura(fundo, QColor("#e0a040"), 0.55), "aco": _mistura(txt, fundo, 0.15),
            "barra": _mistura(fundo, QColor("#40a070"), 0.45), "cone": QColor("#ff8a65" if escuro else "#d84315"),
            "cota": _mistura(real, txt, 0.35 if escuro else 0.2), "borda": txt, "traco": _mistura(txt, fundo, 0.25)}


class DesenhoChumbador(QWidget):
    """Planta + corte do chumbador; definir(v) com os valores da janela redesenha."""

    def __init__(self, pai=None):
        super().__init__(pai)
        self.v: dict = {}
        self.prims: list[dict] = []                   # último desenho (testes)
        self.setToolTip(DICA)
        self.setMinimumSize(380, 350)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)   # largura: não rouba da caixa da esquerda

    def definir(self, v: dict) -> None:
        self.v = dict(v)
        self.update()

    def geometria(self, w: float | None = None, h: float | None = None) -> list[dict]:
        fm = QFontMetrics(self.font())
        fi = self.font()
        fi.setItalic(True)
        fm_i = QFontMetrics(fi)                       # cota fora de escala sai em itálico (mais larga)
        return ES.esquema(self.v, w or self.width(), h or self.height(),
                          lambda t: (max(fm.horizontalAdvance(t), fm_i.horizontalAdvance(t)) + 3,
                                     max(fm.height(), fm_i.height())))

    def imagem(self, w: int = 400, h: int = 380) -> QImage:
        """Desenho numa QImage (testes e figura)."""
        img = QImage(w, h, QImage.Format_ARGB32)
        p = QPainter(img)
        try:
            self.pintar(p, w, h)
        finally:
            p.end()
        return img

    def paintEvent(self, _ev):
        p = QPainter(self)
        try:
            self.pintar(p, self.width(), self.height())
        finally:
            p.end()

    def pintar(self, p: QPainter, w: float, h: float) -> None:
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(self.font())
        c = cores(self.palette())
        p.fillRect(QRectF(0, 0, w, h), c["fundo"])
        p.setPen(QPen(c["traco"], 1))
        p.drawRect(QRectF(0.5, 0.5, w - 1, h - 1))
        self.prims = self.geometria(w, h)
        for pr in self.prims:
            getattr(self, "_" + pr["t"])(p, pr, c)

    def _ret(self, p, pr, c):
        e = pr["e"]
        x, y, w, h = pr["r"]
        if e == "furo":
            p.setPen(QPen(c["traco"], 1, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
        else:
            p.setPen(QPen(c["traco"], 1))
            p.setBrush(QBrush(c[e], Qt.Dense5Pattern if e == "graute" else Qt.SolidPattern))
        p.drawRect(QRectF(x, y, w, h))

    def _circ(self, p, pr, c):
        e = pr["e"]
        p.setPen(QPen(c["traco"], 1))
        p.setBrush(c[e])
        p.drawEllipse(QPointF(*pr["c"]), pr["r"], pr["r"])

    def _poli(self, p, pr, c):
        e = pr["e"]
        estilo = {"cone": (c["cone"], 1.4, Qt.DashLine), "borda": (c["borda"], 2.0, Qt.SolidLine),
                  "divisa": (c["traco"], 1.0, Qt.DotLine)}.get(e, (c["traco"], 1.0, Qt.SolidLine))
        p.setPen(QPen(estilo[0], estilo[1], estilo[2]))
        p.setBrush(Qt.NoBrush)
        p.drawPolyline(QPolygonF([QPointF(x, y) for x, y in pr["p"]]))

    def _texto(self, p, pr, c):
        p.setPen(c["texto"])
        p.drawText(QRectF(*pr["rect"]), Qt.AlignLeft | Qt.AlignVCenter, pr["texto"])

    def _cota(self, p, pr, c):
        (x1, y1), (x2, y2) = pr["p"]
        p.setPen(QPen(c["cota"], 1, Qt.DotLine))
        for (rx, ry), (px, py) in zip(pr["ref"], pr["p"]):            # linhas de chamada
            p.drawLine(QPointF(rx, ry), QPointF(px, py))
        p.setPen(QPen(c["cota"], 1))
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        comp = math.hypot(x2 - x1, y2 - y1)
        if comp > 1:
            ux, uy = (x2 - x1) / comp, (y2 - y1) / comp
            p.setBrush(c["cota"])
            for (bx, by), s in (((x1, y1), 1), ((x2, y2), -1)):
                a = min(6.0, comp / 2.5)
                tx, ty = bx + s * ux * a, by + s * uy * a
                p.drawPolygon(QPolygonF([QPointF(bx, by), QPointF(tx - uy * a / 2.5, ty + ux * a / 2.5),
                                         QPointF(tx + uy * a / 2.5, ty - ux * a / 2.5)]))
        f = p.font()
        f.setItalic(not pr["escala"])
        p.setFont(f)
        p.setPen(c["texto"])
        p.drawText(QRectF(*pr["rect"]), Qt.AlignLeft | Qt.AlignVCenter, pr["texto"])
        f.setItalic(False)
        p.setFont(f)
