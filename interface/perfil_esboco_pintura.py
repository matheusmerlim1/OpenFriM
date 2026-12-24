"""Pintura da área de desenho do perfil DESENHADO (interface.perfil_esboco_ui.EsbocoPerfil): grade, regiões, traços,
cotas e prévia do traço em curso. Separado de interface/perfil_esboco_ui.py (369 linhas, organização r23) como
mixin, base da EsbocoPerfil; as cores continuam importáveis de interface.perfil_esboco_ui."""
from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF

from nucleo import perfil_desenho as D
from nucleo import perfil_desenho_secao as S

COR_ENT, COR_SEL, COR_COTA = QColor("#263238"), QColor("#1565c0"), QColor("#e65100")
COR_SOLTA, COR_REG = QColor("#d32f2f"), QColor(66, 165, 245, 90)


class PinturaEsbocoMixin:
    """paintEvent e as partes do desenho do EsbocoPerfil."""

    def _grade(self, p):
        g = self.grade if self.grade > 0 else 10.0
        while g * self.esc < 8:
            g *= 2
        lo, hi = self.mundo(QPointF(0, self.height())), self.mundo(QPointF(self.width(), 0))
        p.setPen(QPen(QColor("#eceff1"), 1))
        for x in np.arange(math.floor(lo[0] / g) * g, hi[0] + g, g):
            p.drawLine(self.T(x, lo[1]), self.T(x, hi[1]))
        for y in np.arange(math.floor(lo[1] / g) * g, hi[1] + g, g):
            p.drawLine(self.T(lo[0], y), self.T(hi[0], y))
        p.setPen(QPen(QColor("#90a4ae"), 1))
        o = self.T(0, 0)
        p.drawLine(o - QPointF(8, 0), o + QPointF(8, 0))
        p.drawLine(o - QPointF(0, 8), o + QPointF(0, 8))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#ffffff"))
        self._grade(p)
        sel = set(self.estado["escolhidas"]) if self._rs else set()
        for k, r in enumerate(self._rs):                      # regiões escolhidas (com furos)
            if k not in sel:
                continue
            path = QPainterPath()
            path.setFillRule(Qt.OddEvenFill)
            for anel in [r["anel"], *r["furos"]]:
                path.addPolygon(QPolygonF([self.T(*q) for q in anel] + [self.T(*anel[0])]))
            p.fillPath(path, COR_REG)
        for a, b, ref in self._tracos():
            cor = COR_SEL if ref in (self.sel, *self.refs_cota) else COR_ENT
            p.setPen(QPen(cor, 2.2 if cor == COR_SEL else 1.6))
            p.drawLine(self.T(*a), self.T(*b))
        p.setPen(QPen(COR_ENT, 1))
        p.setBrush(QColor("#ffffff"))
        for q in D.pontos(self.e):
            p.drawEllipse(self.T(*q), 2.5, 2.5)
        p.setPen(QPen(COR_SOLTA, 2))
        p.setBrush(Qt.NoBrush)
        for q in self.estado["soltas"]:                       # contorno aberto: onde
            p.drawEllipse(self.T(*q), 7, 7)
        self._cotas(p)
        self._previa(p)
        p.end()

    def _tracos(self):
        for o in self.e["linhas"]:
            yield D.p2(o["a"]), D.p2(o["b"]), f"L{o['id']}"
        for o in self.e["arcos"]:
            sub = D.vazio()
            sub["arcos"] = [o]
            for a, b in S.segmentos(sub):
                yield a, b, f"A{o['id']}"

    def _cotas(self, p):
        self._caixas = []
        fm = p.fontMetrics()
        for k, c in enumerate(self.e["cotas"]):
            a, b, t = D.pos_cota(self.e, c)
            A, B = self.T(*a), self.T(*b)
            d = B - A
            n = math.hypot(d.x(), d.y()) or 1.0
            off = QPointF(-d.y() / n, d.x() / n) * (16 if c["tipo"] not in ("raio", "diametro") else 0)
            p.setPen(QPen(COR_COTA, 1.1))
            p.drawLine(A + off, B + off)
            if off.manhattanLength():
                p.setPen(QPen(QColor("#90a4ae"), 0.8, Qt.DashLine))
                p.drawLine(A, A + off)
                p.drawLine(B, B + off)
            txt = D.texto_cota(c)
            m = (A + B) / 2 + off * 1.6 if off.manhattanLength() else self.T(*t)
            r = QRectF(m.x() - fm.horizontalAdvance(txt) / 2 - 4, m.y() - fm.height() / 2 - 1,
                       fm.horizontalAdvance(txt) + 8, fm.height() + 2)
            p.setPen(QPen(COR_COTA, 1))
            p.setBrush(QColor(255, 243, 224))
            p.drawRoundedRect(r, 3, 3)
            p.drawText(r, Qt.AlignCenter, txt)
            self._caixas.append((r, k))
        p.setBrush(Qt.NoBrush)

    def _previa(self, p):
        if not self.pend or self.mouse is None:
            return
        p.setPen(QPen(COR_SEL, 1.2, Qt.DashLine))
        a, w = self.pend[-1], self.mouse
        if self.modo == "linha":
            p.drawLine(self.T(*a), self.T(*w))
        elif self.modo == "retangulo":
            p.drawRect(QRectF(self.T(*a), self.T(*w)).normalized())
        elif self.modo in ("circulo", "arco"):
            c = self.pend[0]
            r = float(np.linalg.norm((self.pend[1] if len(self.pend) > 1 else w) - c)) * self.esc
            p.drawEllipse(self.T(*c), r, r)
