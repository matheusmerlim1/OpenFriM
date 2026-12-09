"""Filtro dos resultados, como no SOLIDWORKS Simulation (Iso Clipping / "mostrar só nas entidades selecionadas" /
corte por região): colore só onde o valor passa do limite e/ou só numa região; o resto fica cinza (09/dez: "permita
adicionar um filtro na análise para mostrar colorido apenas onde tiver uma tensão acima de tal valor ou apenas uma
região analisada igual no SOLIDWORKS")."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QPushButton, QWidget)

REGIOES = ["Modelo todo", "Barras escolhidas", "Faixa de coordenadas"]
EIXOS = {"X": 0, "Y": 1, "Z": 2}
COR_FORA = "#b0b0b0"                       # fora do filtro: cinza (como o SW)


def mascara(escalares, barra_de, meios, limite=None, modo=">=", barras=None, eixo=None, faixa=None):
    """Elementos que ficam coloridos (bool por elemento) ou None quando não há filtro.
    escalares = valor por elemento (já na unidade da legenda); barra_de = barra de cada elemento; meios = ponto
    médio de cada elemento (mm); barras = conjunto de barras da região; eixo/faixa = (mín, máx) no eixo (mm)."""
    n = len(barra_de)
    if limite is None and barras is None and faixa is None:
        return None
    m = np.ones(n, bool)
    if limite is not None and escalares is not None:
        v = np.asarray(escalares, float)
        m &= (v >= limite) if modo == ">=" else (v <= limite)
    if barras is not None:
        m &= np.isin(np.asarray(barra_de), list(barras))
    if faixa is not None and eixo is not None:
        c = np.asarray(meios, float)[:, eixo]
        lo, hi = min(faixa), max(faixa)
        m &= (c >= lo - 1e-6) & (c <= hi + 1e-6)
    return m


class PainelFiltro(QGroupBox):
    mudou = Signal()

    def __init__(self, barras_selecionadas=lambda: set()):
        super().__init__("Filtro do resultado (como o SOLIDWORKS)")
        self.setCheckable(True)
        self.setChecked(False)
        self.setToolTip("Colore só onde o valor passa do limite e/ou só na região escolhida; o resto fica cinza")
        self._sel = barras_selecionadas
        self.barras: set = set()
        f = QFormLayout(self)
        h = QHBoxLayout()
        self.ck_lim = QCheckBox("Só onde o valor for")
        self.cb_modo = QComboBox()
        self.cb_modo.addItems(["≥", "≤"])
        self.sp_lim = QDoubleSpinBox()
        self.sp_lim.setRange(-1e9, 1e9)
        self.sp_lim.setDecimals(3)
        self.sp_lim.setToolTip("Na unidade da legenda (MPa, kN·m, mm…)")
        for w in (self.ck_lim, self.cb_modo, self.sp_lim):
            h.addWidget(w)
        f.addRow(h)
        self.cb_regiao = QComboBox()
        self.cb_regiao.addItems(REGIOES)
        f.addRow("Região", self.cb_regiao)
        self.w_barras = QWidget()
        hb = QHBoxLayout(self.w_barras)
        hb.setContentsMargins(0, 0, 0, 0)
        self.bt_usar = QPushButton("Usar a seleção atual")
        self.bt_usar.setToolTip("Barras clicadas na vista, a seção ou o membro escolhido na árvore")
        self.bt_usar.clicked.connect(self.usar_selecao)
        self.lb_barras = QLabel("nenhuma barra")
        hb.addWidget(self.bt_usar)
        hb.addWidget(self.lb_barras, 1)
        f.addRow(self.w_barras)
        self.w_faixa = QWidget()
        hf = QHBoxLayout(self.w_faixa)
        hf.setContentsMargins(0, 0, 0, 0)
        self.cb_eixo = QComboBox()
        self.cb_eixo.addItems(list(EIXOS))
        self.cb_eixo.setCurrentText("Z")
        self.sp_min, self.sp_max = QDoubleSpinBox(), QDoubleSpinBox()
        for sp in (self.sp_min, self.sp_max):
            sp.setRange(-1e9, 1e9)
            sp.setDecimals(1)
            sp.setSuffix(" mm")
        self.sp_max.setValue(1000.0)
        for w in (self.cb_eixo, QLabel("de"), self.sp_min, QLabel("a"), self.sp_max):
            hf.addWidget(w)
        f.addRow(self.w_faixa)
        self.toggled.connect(lambda _: self.mudou.emit())
        self.ck_lim.toggled.connect(lambda _: self.mudou.emit())
        self.cb_modo.currentIndexChanged.connect(lambda _: self.mudou.emit())
        self.cb_eixo.currentIndexChanged.connect(lambda _: self.mudou.emit())
        for sp in (self.sp_lim, self.sp_min, self.sp_max):
            sp.editingFinished.connect(self.mudou.emit)
        self.cb_regiao.currentIndexChanged.connect(self._regiao)
        self._regiao()

    def _regiao(self, *_):
        r = self.cb_regiao.currentText()
        self.w_barras.setVisible(r == "Barras escolhidas")
        self.w_faixa.setVisible(r == "Faixa de coordenadas")
        self.mudou.emit()

    def usar_selecao(self):
        self.barras = set(self._sel())
        n = len(self.barras)
        self.lb_barras.setText(f"{n} barra(s): " + ", ".join(map(str, sorted(self.barras)[:8]))
                               + ("…" if n > 8 else "") if n else "nenhuma barra")
        self.mudou.emit()

    def parametros(self) -> dict | None:
        """None = sem filtro; senão os argumentos de `mascara`."""
        if not self.isChecked():
            return None
        r = self.cb_regiao.currentText()
        p = {"limite": self.sp_lim.value() if self.ck_lim.isChecked() else None,
             "modo": ">=" if self.cb_modo.currentText() == "≥" else "<=",
             "barras": set(self.barras) if r == "Barras escolhidas" else None,
             "eixo": EIXOS[self.cb_eixo.currentText()] if r == "Faixa de coordenadas" else None,
             "faixa": (self.sp_min.value(), self.sp_max.value()) if r == "Faixa de coordenadas" else None}
        if p["limite"] is None and p["barras"] is None and p["faixa"] is None:
            return None
        return p

    def descricao(self, unidade: str = "") -> str:
        p = self.parametros()
        if not p:
            return ""
        partes = []
        if p["limite"] is not None:
            partes.append(f"{'≥' if p['modo'] == '>=' else '≤'} {p['limite']:g} {unidade}".strip())
        if p["barras"] is not None:
            partes.append(f"{len(p['barras'])} barra(s)")
        if p["faixa"] is not None:
            partes.append(f"{self.cb_eixo.currentText()} de {min(p['faixa']):g} a {max(p['faixa']):g} mm")
        return "filtro: " + ", ".join(partes)
