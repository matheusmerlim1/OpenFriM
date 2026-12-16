"""Painel do Furo (Hole Wizard do SOLIDWORKS) no PropertyManager do esboço aberto na face da chapa: aba "Tipo"
(parafuso ISO 273 → Ø do furo, passante ou cego com profundidade) e aba "Posições" (botão Posição: o cursor vira o furo
e cada clique põe um ponto; Esc volta às ferramentas do esboço para linhas, cotas e relações)."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QLabel, QPushButton, QTabWidget,
                               QVBoxLayout, QWidget)

from nucleo.chapa_recursos import FUROS_ISO273
from nucleo.furos_esboco import TIPOS


class PainelFuro(QGroupBox):
    mudou = Signal()                 # Ø, tipo, profundidade: a prévia acompanha
    posicao = Signal(bool)           # botão Posição ligado/desligado

    def __init__(self, parent=None):
        super().__init__("Furo", parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        self.abas = QTabWidget()
        v.addWidget(self.abas)
        tipo = QWidget()
        f = QFormLayout(tipo)
        self.cb_parafuso = QComboBox()
        for k, d in FUROS_ISO273.items():
            self.cb_parafuso.addItem(f"{k} — furo {d:g} mm", k)
        self.cb_parafuso.addItem("Outro diâmetro", "outro")
        f.addRow("Parafuso", self.cb_parafuso)
        self.sp_d = QDoubleSpinBox()
        self.sp_d.setRange(1.0, 500.0)
        self.sp_d.setDecimals(1)
        self.sp_d.setSuffix(" mm")
        f.addRow("Ø do furo", self.sp_d)
        self.cb_tipo = QComboBox()
        for k, t in TIPOS.items():
            self.cb_tipo.addItem(t, k)
        f.addRow("Condição final", self.cb_tipo)
        self.sp_prof = QDoubleSpinBox()
        self.sp_prof.setRange(0.0, 1000.0)
        self.sp_prof.setDecimals(1)
        self.sp_prof.setSuffix(" mm")
        f.addRow("Profundidade", self.sp_prof)
        self.abas.addTab(tipo, "Tipo")
        pos = QWidget()
        pv_ = QVBoxLayout(pos)
        self.lb_ajuda = QLabel("Use as cotas e as outras ferramentas do esboço para posicionar os furos.")
        self.lb_ajuda.setWordWrap(True)
        pv_.addWidget(self.lb_ajuda)
        self.bt_posicao = QPushButton("Posição")
        self.bt_posicao.setCheckable(True)
        self.bt_posicao.setToolTip("O cursor vira o furo: cada clique põe um furo (gruda nas linhas e pontos). "
                                   "Esc volta às ferramentas do esboço.")
        pv_.addWidget(self.bt_posicao)
        self.lb_n = QLabel("0 furo(s)")
        pv_.addWidget(self.lb_n)
        self.abas.addTab(pos, "Posições")
        self.cb_parafuso.currentIndexChanged.connect(self._parafuso)
        for s in (self.sp_d.valueChanged, self.sp_prof.valueChanged, self.cb_tipo.currentIndexChanged):
            s.connect(lambda *_: self._mudou())
        self.bt_posicao.toggled.connect(self.posicao.emit)
        self._carregando = False
        self.hide()

    def _parafuso(self, _k):
        d = FUROS_ISO273.get(self.cb_parafuso.currentData())
        if d is not None:
            self.sp_d.setValue(d)
        self._mudou()

    def _mudou(self):
        self.sp_prof.setEnabled(self.cb_tipo.currentData() == "cego")
        if not self._carregando:
            self.mudou.emit()

    def carregar(self, d: float, tipo: str = "passante", prof: float = 0.0):
        self._carregando = True
        par = next((k for k, x in FUROS_ISO273.items() if abs(x - d) < 1e-9), "outro")
        self.cb_parafuso.setCurrentIndex(self.cb_parafuso.findData(par))
        self.sp_d.setValue(d)
        self.cb_tipo.setCurrentIndex(max(0, self.cb_tipo.findData(tipo)))
        self.sp_prof.setValue(prof)
        self._carregando = False
        self._mudou()

    def valores(self) -> dict:
        return {"d": float(self.sp_d.value()), "tipo": self.cb_tipo.currentData(), "prof": float(self.sp_prof.value())}
