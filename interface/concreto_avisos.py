"""Avisos de detalhamento que entram deslizando (cada aviso novo cresce de 0 à altura dele em ~220 ms) e a barra de
razão/taxa com o preenchimento animado — usados nos diálogos de concreto (interface.concreto_ui, concreto_laje_ui)."""
from __future__ import annotations

import math

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from interface.animacao_cfg import animar

CORES = {"erro": "#c62828", "aviso": "#e65100", "ok": "#2e7d32"}


class PainelAvisos(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(0, 0, 0, 0)
        self.v.setSpacing(2)
        self.textos: list[str] = []
        self.rotulos: list[QLabel] = []

    def definir(self, avisos: list[dict]):
        from nucleo import idioma as I                    # o texto vai montado (✔/⚠ + item): traduzir as partes
        novos = [f"{a['item']}: {I.t(a['texto'])}" if a.get("item") not in (None, "", "—") else I.t(a["texto"])
                 for a in avisos] or [I.t("Detalhamento atende às regras da norma.")]
        niveis = [a["nivel"] for a in avisos] or ["ok"]
        if novos == self.textos:
            return
        antigos = set(self.textos)
        for lb in self.rotulos:
            lb.deleteLater()
        self.rotulos, self.textos = [], novos
        for txt, nv in zip(novos, niveis):
            lb = QLabel(("✖ " if nv == "erro" else "⚠ " if nv == "aviso" else "✔ ") + txt)
            lb.setWordWrap(True)
            lb.setStyleSheet(f"color: {CORES.get(nv, '#37474f')};")
            self.v.addWidget(lb)
            self.rotulos.append(lb)
            if txt not in antigos:
                self._deslizar(lb)

    def _deslizar(self, lb: QLabel):
        alvo = max(lb.sizeHint().height(), 16)
        lb.setMaximumHeight(0)

        def passo(t, lb=lb):
            try:
                lb.setMaximumHeight(int(round(alvo * t)) if t < 1 else 16777215)
            except RuntimeError:                              # rótulo já trocado
                pass
        animar(lb, 220, passo)


class BarraRazao(QWidget):
    """Barra horizontal 0 → valor/limite (verde até 1, vermelha acima), preenchendo com animação."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(18)
        self.valor, self.mostrado, self.rotulo = 0.0, 0.0, ""

    def definir(self, valor: float, rotulo: str = ""):
        de = self.mostrado
        self.valor, self.rotulo = float(valor), rotulo
        if not math.isfinite(self.valor):                       # ∞ (sem armadura): barra cheia, sem NaN na animação
            self.valor = 1.5 if self.valor > 0 else 0.0

        def passo(t):
            self.mostrado = de + (self.valor - de) * t
            self.update()
        animar(self, 300, passo)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        p.setPen(QColor("#90a4ae"))
        p.setBrush(QColor("#eceff1"))
        p.drawRoundedRect(r, 3, 3)
        f = min(max(self.mostrado, 0.0), 1.5) / 1.5
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#c62828") if self.valor > 1 else QColor("#43a047"))
        p.drawRoundedRect(QRectF(1, 1, (self.width() - 2) * f, self.height() - 2), 3, 3)
        p.setPen(QColor("#90a4ae"))
        x1 = (self.width() - 2) / 1.5 + 1
        p.drawLine(int(x1), 1, int(x1), self.height() - 1)
        p.setPen(QColor("#263238"))
        p.drawText(r, Qt.AlignCenter, self.rotulo)
        p.end()
