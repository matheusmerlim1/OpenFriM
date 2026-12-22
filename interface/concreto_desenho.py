"""Desenho da seção de concreto (diálogos Pilar/Viga de concreto): contorno, cobrimento, estribo e cada barra na
posição real (nucleo.concreto.armadura), com as cotas b, h, cobrimentos e o espaço entre barras, o As/ρ e a legenda
("2Ø10 sup. / 3Ø12,5 inf. / Ø6,3 c/15"). A cota do campo com foco fica realçada (pulsa ao entrar no campo).

Animação (interface.animacao_cfg): ao mudar um valor, a geometria passa da antiga para a nova em ~200 ms (saída
suave); barras novas aparecem esmaecendo e as tiradas somem esmaecendo. Clique no desenho: põe uma barra (ou tira a
barra clicada) — sinal clicado(y, z).
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from nucleo.concreto import armadura as AR
from interface.animacao_cfg import animar

COR_CONCRETO, COR_ESTRIBO, COR_BARRA, COR_COTA, COR_FOCO = (QColor("#d6d6d6"), QColor("#1565c0"), QColor("#ef6c00"),
                                                             QColor("#37474f"), QColor("#d81b60"))
MS = 200


def estado(forma: str, b: float, h: float, conc: dict) -> dict:
    cob = conc.get("cobrimento") or {}
    return {"forma": forma, "b": float(h if forma == "Circle" else b), "h": float(h),
            "cs": float(cob.get("sup", 30)), "ci": float(cob.get("inf", 30)), "cl": float(cob.get("lat", 30)),
            "et": float((conc.get("estribo") or {}).get("d", 6.3)), "barras": AR.barras(conc, forma, b, h)}


def misturar(a: dict | None, b: dict, t: float) -> tuple[dict, list]:
    """Estado no instante t (0 = a, 1 = b) e as barras com opacidade [(y, z, Ø, alfa)]."""
    if a is None or a["forma"] != b["forma"] or t >= 1.0:
        return b, [(*q, 1.0) for q in b["barras"]]
    e = {k: (a[k] + (b[k] - a[k]) * t if isinstance(b[k], float) else b[k]) for k in b}
    livres = list(range(len(a["barras"])))
    lim = 0.3 * max(b["b"], b["h"])
    out = []
    for y, z, d in b["barras"]:
        k = min(livres, key=lambda i: math.hypot(a["barras"][i][0] - y, a["barras"][i][1] - z), default=None)
        if k is not None and math.hypot(a["barras"][k][0] - y, a["barras"][k][1] - z) <= lim:
            y0, z0, d0 = a["barras"][k]
            livres.remove(k)
            out.append((y0 + (y - y0) * t, z0 + (z - z0) * t, d0 + (d - d0) * t, 1.0))
        else:
            out.append((y, z, d, t))                               # barra nova: aparece
    out += [(*a["barras"][k], 1.0 - t) for k in livres]           # barra tirada: some
    return e, out


class DesenhoConcreto(QWidget):
    clicado = Signal(float, float)                                # (y, z) em mm: pôr/tirar barra

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tf = None
        self.setMinimumSize(300, 320)
        self.novo = self.velho = None
        self.t, self.pulso = 1.0, 0.0
        self.foco: str | None = None
        self.legenda, self.titulo = "", ""
        self.avisos_n = 0

    def definir(self, forma: str, b: float, h: float, conc: dict, titulo: str = ""):
        try:
            novo = estado(forma, b, h, conc)
            self.legenda = AR.legenda(conc, forma, b, h)
        except (ValueError, TypeError, ZeroDivisionError):
            return
        self.titulo = titulo
        self.velho = misturar(self.velho, self.novo, self.t)[0] if self.novo is not None else None
        self.novo = novo
        self.t = 0.0 if self.velho is not None else 1.0
        animar(self, MS, self._passo)
        self.update()

    def _passo(self, t: float):
        self.t = t
        self.update()

    def focar(self, chave: str | None):
        """Realça a cota do campo com foco (b, h, cob_sup, cob_inf, cob_lat, estribo, barras, espaco)."""
        self.foco = chave
        self.pulso = 0.0
        animar(self, 600, lambda t: (setattr(self, "pulso", math.sin(math.pi * t)), self.update()))
        self.update()

    def ponto(self, x: float, y: float) -> tuple[float, float] | None:
        """Pixel → (y, z) da seção (mm)."""
        if self._tf is None:
            return None
        cx, cy, esc = self._tf
        return (cy - y) / esc, (x - cx) / esc

    def mousePressEvent(self, ev):
        q = self.ponto(ev.position().x(), ev.position().y())
        if q is not None and ev.button() == Qt.LeftButton:
            self.clicado.emit(*q)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#ffffff"))
        if self.novo is None:
            p.end()
            return
        e, barras = misturar(self.velho, self.novo, self.t)
        b, h = e["b"], e["h"]
        mg = 56
        esc = min((self.width() - 2 * mg) / max(b, 1e-9), (self.height() - 2 * mg - 30) / max(h, 1e-9))
        cx, cy = self.width() / 2 + 10, (self.height() - 30) / 2 + 8
        self._tf = (cx, cy, esc)

        def T(z, y):
            return QPointF(cx + z * esc, cy - y * esc)
        p.setPen(QPen(COR_COTA, 1.4))
        p.setBrush(COR_CONCRETO)
        if e["forma"] == "Circle":
            p.drawEllipse(T(0, 0), h / 2 * esc, h / 2 * esc)
        else:
            p.drawRect(QRectF(T(-b / 2, h / 2), T(b / 2, -h / 2)))
        self._estribo(p, e, T, esc)
        for y, z, d, al in barras:
            cor = QColor(COR_BARRA)
            cor.setAlphaF(max(0.0, min(al, 1.0)))
            borda = QColor("#5d4037")
            borda.setAlphaF(cor.alphaF())
            p.setPen(QPen(COR_FOCO if self.foco == "barras" else borda, 1.0 + 1.5 * (self.foco == "barras")))
            p.setBrush(cor)
            r = max(d / 2 * esc, 2.0)
            p.drawEllipse(T(z, y), r, r)
        self._cotas(p, e, T, esc)
        f = QFont(self.font())
        f.setPointSizeF(max(f.pointSizeF(), 8.5))
        p.setFont(f)
        p.setPen(COR_COTA)
        p.drawText(QRectF(4, 2, self.width() - 8, 18), Qt.AlignCenter, self.titulo)
        p.setPen(QColor("#bf360c"))
        p.drawText(QRectF(4, self.height() - 22, self.width() - 8, 20), Qt.AlignCenter | Qt.TextWordWrap,
                   self.legenda)
        p.end()

    def _cor(self, chave: str) -> QPen:
        if self.foco == chave:
            return QPen(COR_FOCO, 1.6 + 1.4 * self.pulso)
        return QPen(COR_COTA, 1.0)

    def _estribo(self, p, e, T, esc):
        et = e["et"]
        p.setBrush(Qt.NoBrush)
        cor = COR_FOCO if self.foco == "estribo" else COR_ESTRIBO
        p.setPen(QPen(cor, max(et * esc, 1.2)))
        if e["forma"] == "Circle":
            r = e["h"] / 2 - e["cl"] - et / 2
            p.drawEllipse(T(0, 0), r * esc, r * esc)
            return
        x0, x1 = -e["b"] / 2 + e["cl"] + et / 2, e["b"] / 2 - e["cl"] - et / 2
        y1, y0 = e["h"] / 2 - e["cs"] - et / 2, -e["h"] / 2 + e["ci"] + et / 2
        p.drawRoundedRect(QRectF(T(x0, y1), T(x1, y0)), 2 * et * esc, 2 * et * esc)

    def _cota(self, p, a: QPointF, b: QPointF, texto: str, chave: str, normal: QPointF):
        p.setPen(self._cor(chave))
        a2, b2 = a + normal, b + normal
        p.drawLine(a, a2)
        p.drawLine(b, b2)
        p.drawLine(a2, b2)
        for q, s in ((a2, 1), (b2, -1)):
            d = b2 - a2
            n = math.hypot(d.x(), d.y()) or 1.0
            u = QPointF(d.x() / n, d.y() / n) * s
            v = QPointF(-u.y(), u.x())
            p.drawLine(q, q + u * 6 + v * 3)
            p.drawLine(q, q + u * 6 - v * 3)
        m = (a2 + b2) / 2
        if abs(normal.x()) > abs(normal.y()):                     # cota vertical: texto ao lado, fora da linha
            r = (QRectF(m.x() + 4, m.y() - 9, 120, 18), Qt.AlignLeft | Qt.AlignVCenter) if normal.x() > 0 else \
                (QRectF(m.x() - 124, m.y() - 9, 120, 18), Qt.AlignRight | Qt.AlignVCenter)
        else:                                                     # horizontal: acima ou abaixo da linha
            r = (QRectF(m.x() - 60, m.y() + (2 if normal.y() > 0 else -20), 120, 18), Qt.AlignCenter)
        p.drawText(*r, texto)

    def _cotas(self, p, e, T, esc):
        b, h = e["b"], e["h"]
        if e["forma"] == "Circle":
            self._cota(p, T(-h / 2, -h / 2), T(h / 2, -h / 2), f"Ø {AR.fmt(round(h, 1))}", "h", QPointF(0, 24))
        else:
            self._cota(p, T(-b / 2, -h / 2), T(b / 2, -h / 2), f"b = {AR.fmt(round(b, 1))}", "b", QPointF(0, 24))
            self._cota(p, T(-b / 2, h / 2), T(-b / 2, -h / 2), f"h = {AR.fmt(round(h, 1))}", "h", QPointF(-30, 0))
            self._cota(p, T(b / 2, h / 2), T(b / 2, h / 2 - e["cs"]), f"c {AR.fmt(round(e['cs']))}", "cob_sup",
                       QPointF(26, 0))
            self._cota(p, T(b / 2, -h / 2 + e["ci"]), T(b / 2, -h / 2), f"c {AR.fmt(round(e['ci']))}", "cob_inf",
                       QPointF(26, 0))
            self._cota(p, T(-b / 2, h / 2), T(-b / 2 + e["cl"], h / 2), f"{AR.fmt(round(e['cl']))}", "cob_lat",
                       QPointF(0, -16))
        base = sorted((q for q in self.novo["barras"] if q[0] <= 0), key=lambda q: (round(q[0], 1), q[1]))
        linha = [q for q in base if base and abs(q[0] - base[0][0]) < 1.0]
        if len(linha) >= 2:
            (y1, z1, d1), (y2, z2, d2) = linha[0], linha[1]
            livre = abs(z2 - z1) - (d1 + d2) / 2
            self._cota(p, T(z1 + d1 / 2, y1), T(z2 - d2 / 2, y2), f"{AR.fmt(round(livre))}", "espaco",
                       QPointF(0, -14))
