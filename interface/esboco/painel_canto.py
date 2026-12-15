"""PropertyManager Canto (o "Tratamento de canto" dos Weldments do SOLIDWORKS): no encontro de perfis, o acabamento
(nenhum, meia-esquadria, topo 1, topo 2), a folga, qual barra é a 1ª (passa / continua) e a ligação na análise."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QFormLayout, QGroupBox, QLabel, QVBoxLayout, QWidget

from interface.esboco.paineis import _cabecalho, _spin
from nucleo import cantos as K


class PainelCanto(QWidget):
    ok = Signal()
    cancelar = Signal()
    mudou = Signal()                 # a prévia na vista acompanha

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        h, self.lb_titulo = _cabecalho("Tratamento de canto", self.ok, self.cancelar)
        v.addLayout(h)
        self.lb_ajuda = QLabel("Como os perfis se encontram neste nó: o acabamento dos perfis 3D e a ligação usada "
                               "na análise.")
        self.lb_ajuda.setWordWrap(True)
        self.lb_ajuda.setStyleSheet("color: #555;")
        v.addWidget(self.lb_ajuda)
        g = QGroupBox("Encontro")
        f = QFormLayout(g)
        self.lb_no = QLabel("—")
        f.addRow("Nó", self.lb_no)
        self.cb_primeira = QComboBox()
        self.cb_primeira.setToolTip("1ª barra: no Topo 1 é a que passa; na ligação rotulada é a que continua "
                                    "(as outras ficam rotuladas nela)")
        f.addRow("1ª barra", self.cb_primeira)
        v.addWidget(g)
        g = QGroupBox("Tratamento de canto")
        f = QFormLayout(g)
        self.cb_trat = QComboBox()
        for k, t in K.TRATAMENTOS.items():
            self.cb_trat.addItem(t, k)
        f.addRow("Acabamento", self.cb_trat)
        self.sp_folga = _spin(0.0, 1000.0, " mm", 1, 0.0)
        self.sp_folga.setToolTip("Folga entre os perfis (para a solda), como a folga do Tratamento de canto do SW")
        f.addRow("Folga", self.sp_folga)
        v.addWidget(g)
        g = QGroupBox("Ligação na análise")
        f = QFormLayout(g)
        self.cb_ligacao = QComboBox()
        for k, t in K.LIGACOES.items():
            self.cb_ligacao.addItem(t, k)
        self.cb_ligacao.setToolTip("Rígida: as barras transmitem momento. Rotulada: as barras que chegam ficam "
                                   "articuladas na 1ª (M2 e M3 liberados, como a liberação do SAP2000)")
        f.addRow("Ligação", self.cb_ligacao)
        v.addWidget(g)
        v.addStretch(1)
        for s in (self.cb_primeira.currentIndexChanged, self.cb_trat.currentIndexChanged,
                  self.cb_ligacao.currentIndexChanged, self.sp_folga.valueChanged):
            s.connect(lambda _: self.mudou.emit())

    def carregar(self, c: dict, nomes: dict):
        """c = canto (cantos.padrao/do_no); nomes = {barra: texto} das barras que chegam ao nó."""
        for w in (self.cb_primeira, self.cb_trat, self.cb_ligacao, self.sp_folga):
            w.blockSignals(True)
        self.lb_no.setText(str(nomes.get("_no", c["no"])))
        self.cb_primeira.clear()
        for f in c["ordem"]:
            self.cb_primeira.addItem(nomes.get(f, f"Barra {f}"), f)
        self.cb_trat.setCurrentIndex(self.cb_trat.findData(c["tratamento"]))
        self.cb_ligacao.setCurrentIndex(self.cb_ligacao.findData(c["ligacao"]))
        self.sp_folga.setValue(float(c.get("folga", 0.0)))
        self._ordem = list(c["ordem"])
        for w in (self.cb_primeira, self.cb_trat, self.cb_ligacao, self.sp_folga):
            w.blockSignals(False)

    def valores(self) -> dict:
        p = self.cb_primeira.currentData()
        return {"tratamento": self.cb_trat.currentData(), "folga": float(self.sp_folga.value()),
                "ligacao": self.cb_ligacao.currentData(), "ordem": [p] + [f for f in self._ordem if f != p]}
