"""Campos dos diálogos de concreto: número com unidade, escolha de bitola (série NBR 7480) e a tabela de camadas da
viga (face, quantidade e Ø de até dois grupos por camada — bitolas misturadas —, pôr/tirar camada e "Dividir em
camadas" com a sugestão do espaço livre de 18.3.2.2)."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QHBoxLayout, QHeaderView, QPushButton, QSpinBox,
                               QTableWidget, QVBoxLayout, QWidget)

from nucleo.concreto import armadura as AR


def numero(v: float, minimo: float, maximo: float, sufixo: str = " mm", casas: int = 1, passo: float = 5.0):
    w = QDoubleSpinBox()
    w.setRange(minimo, maximo)
    w.setDecimals(casas)
    w.setSingleStep(passo)
    w.setSuffix(sufixo)
    w.setValue(float(v))
    return w


def inteiro(v: int, minimo: int, maximo: int):
    w = QSpinBox()
    w.setRange(minimo, maximo)
    w.setValue(int(v))
    return w


def bitola(v: float, serie=AR.BITOLAS, vazio: bool = False):
    w = QComboBox()
    if vazio:
        w.addItem("—", 0.0)
    for d in serie:
        w.addItem(f"Ø{AR.fmt(d)}", float(d))
    k = w.findData(float(v))
    w.setCurrentIndex(k if k >= 0 else 0)
    return w


COLUNAS = ["Face", "Nº", "Ø", "Nº (2º grupo)", "Ø (2º grupo)"]


class TabelaCamadas(QWidget):
    """Camadas da viga: [{"face": "sup" | "inf", "barras": [[n, Ø], …]}] (1ª de cada face = a mais externa)."""
    mudou = Signal()

    def __init__(self, camadas: list[dict], parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.t = QTableWidget(0, len(COLUNAS))
        self.t.setHorizontalHeaderLabels(COLUNAS)
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.t.verticalHeader().setVisible(False)
        self.t.setMinimumHeight(110)
        v.addWidget(self.t)
        h = QHBoxLayout()
        self.bt_sup = QPushButton("+ Camada superior", toolTip="Põe uma camada de barras em cima (momento negativo)")
        self.bt_inf = QPushButton("+ Camada inferior", toolTip="Põe uma camada de barras embaixo (momento positivo)")
        self.bt_tirar = QPushButton("− Tirar camada", toolTip="Tira a camada escolhida na tabela")
        self.bt_dividir = QPushButton("Dividir em camadas",
                                      toolTip="Barras que não cabem na largura vão para uma 2ª camada (18.3.2.2)")
        for b in (self.bt_sup, self.bt_inf, self.bt_tirar, self.bt_dividir):
            h.addWidget(b)
        v.addLayout(h)
        self.bt_sup.clicked.connect(lambda: self._nova("sup"))
        self.bt_inf.clicked.connect(lambda: self._nova("inf"))
        self.bt_tirar.clicked.connect(self._tirar)
        self.definir(camadas)

    def definir(self, camadas: list[dict]):
        self.t.blockSignals(True)
        self.t.setRowCount(0)
        for cam in camadas:
            self._linha(cam)
        self.t.blockSignals(False)

    def _linha(self, cam: dict):
        r = self.t.rowCount()
        self.t.insertRow(r)
        face = QComboBox()
        face.addItem("Superior", "sup")
        face.addItem("Inferior", "inf")
        face.setCurrentIndex(0 if cam.get("face") == "sup" else 1)
        g = list(cam.get("barras") or [[2, 10.0]]) + [[0, 0.0]]
        n1, d1 = inteiro(g[0][0], 0, 30), bitola(g[0][1])
        n2, d2 = inteiro(g[1][0], 0, 30), bitola(g[1][1], vazio=True)
        for c, w in enumerate((face, n1, d1, n2, d2)):
            self.t.setCellWidget(r, c, w)
            sinal = w.currentIndexChanged if isinstance(w, QComboBox) else w.valueChanged
            sinal.connect(lambda *_: self.mudou.emit())

    def _nova(self, face: str):
        self._linha({"face": face, "barras": [[2, 10.0 if face == "sup" else 12.5]]})
        self.mudou.emit()

    def _tirar(self):
        r = self.t.currentRow()
        if r < 0:
            r = self.t.rowCount() - 1
        if r >= 0:
            self.t.removeRow(r)
            self.mudou.emit()

    def camadas(self) -> list[dict]:
        out = []
        for r in range(self.t.rowCount()):
            w = [self.t.cellWidget(r, c) for c in range(len(COLUNAS))]
            grupos = [[w[1].value(), w[2].currentData()]]
            if w[3].value() and w[4].currentData():
                grupos.append([w[3].value(), w[4].currentData()])
            grupos = [g for g in grupos if g[0] > 0]
            if grupos:
                out.append({"face": w[0].currentData(), "barras": grupos})
        return out
