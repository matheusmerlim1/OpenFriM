"""Janela "Tabelas de resultados" — como o Display › Show Tables do SAP2000: escolhe a tabela à esquerda e vê as
linhas à direita (mesmos nomes e campos do SAP), filtra pela combinação e exporta para Excel (todas) ou CSV (a
mostrada)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QListWidget, QPushButton,
                               QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from nucleo import tabelas_sap as T

VERMELHO = "#d32f2f"                         # razão acima de 1 (colunas "Razão …")


def texto(v) -> str:
    if isinstance(v, (float, np.floating)):
        v = float(v)
        if not np.isfinite(v):
            return "∞" if v > 0 else "-∞" if v < 0 else "—"
        if abs(v) < 5e-10:
            return "0"
        return f"{v:.6g}".replace(".", ",")
    return str(v)


class _Item(QTableWidgetItem):
    """Ordena pelo número (UserRole) quando houver, não pelo texto."""
    def __lt__(self, outro):
        a, b = self.data(Qt.UserRole), outro.data(Qt.UserRole)
        if a is not None and b is not None:
            return a < b
        return super().__lt__(outro)


class DialogoTabelas(QDialog):
    def __init__(self, pai, tabs: list, pasta: Path | None = None):
        super().__init__(pai)
        self.setWindowTitle("Tabelas de resultados (como o SAP2000: Display › Show Tables)")
        self.resize(1100, 600)
        self.tabs = tabs
        self.pasta = Path(pasta) if pasta else Path.home()
        v = QVBoxLayout(self)
        sp = QSplitter(Qt.Horizontal)
        self.lista = QListWidget()
        self.lista.setMinimumWidth(280)
        for nome, _, lin in tabs:
            self.lista.addItem(f"{nome}  ({len(lin)})")
        sp.addWidget(self.lista)
        dir_ = QWidget()
        vd = QVBoxLayout(dir_)
        vd.setContentsMargins(0, 0, 0, 0)
        h = QHBoxLayout()
        h.addWidget(QLabel("Combinação:"))
        self.cb_caso = QComboBox()
        h.addWidget(self.cb_caso, 1)
        self.lb = QLabel()
        h.addWidget(self.lb)
        vd.addLayout(h)
        self.tabela = QTableWidget()
        self.tabela.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabela.setSortingEnabled(True)
        vd.addWidget(self.tabela)
        sp.addWidget(dir_)
        sp.setSizes([300, 800])
        sp.setStretchFactor(1, 1)
        v.addWidget(sp, 1)
        hb = QHBoxLayout()
        self.bt_excel = QPushButton("Exportar todas para Excel…")
        self.bt_csv = QPushButton("Exportar esta para CSV…")
        bt_f = QPushButton("Fechar")
        hb.addWidget(self.bt_excel)
        hb.addWidget(self.bt_csv)
        hb.addStretch(1)
        hb.addWidget(bt_f)
        v.addLayout(hb)
        self.bt_excel.clicked.connect(lambda: self.exportar_excel())
        self.bt_csv.clicked.connect(lambda: self.exportar_csv())
        bt_f.clicked.connect(self.accept)
        self.lista.currentRowChanged.connect(self._escolheu)
        self.cb_caso.currentIndexChanged.connect(lambda *_: self._mostrar())
        if tabs:
            self.lista.setCurrentRow(0)

    def _col_caso(self, cols) -> int | None:
        for nome in ("OutputCase", "Combo"):
            if nome in cols:
                return cols.index(nome)
        return None

    def _escolheu(self, k: int):
        if k < 0:
            return
        _, cols, lin = self.tabs[k]
        ic = self._col_caso(cols)
        self.cb_caso.blockSignals(True)
        self.cb_caso.clear()
        self.cb_caso.addItem("Todas")
        if ic is not None:
            for c in dict.fromkeys(str(l[ic]) for l in lin):
                self.cb_caso.addItem(c)
        self.cb_caso.setEnabled(ic is not None)
        self.cb_caso.blockSignals(False)
        self._mostrar()

    def linhas_mostradas(self) -> list:
        k = self.lista.currentRow()
        if k < 0:
            return []
        _, cols, lin = self.tabs[k]
        ic = self._col_caso(cols)
        caso = self.cb_caso.currentText()
        if ic is None or self.cb_caso.currentIndex() <= 0:
            return lin
        return [l for l in lin if str(l[ic]) == caso]

    def _mostrar(self):
        k = self.lista.currentRow()
        if k < 0:
            return
        nome, cols, _ = self.tabs[k]
        lin = self.linhas_mostradas()
        t = self.tabela
        t.setSortingEnabled(False)
        t.clear()
        t.setColumnCount(len(cols))
        t.setRowCount(len(lin))
        t.setHorizontalHeaderLabels(cols)
        for i, l in enumerate(lin):
            for j, v in enumerate(l):
                it = _Item(texto(v))
                if isinstance(v, (int, float, np.integer, np.floating)):
                    it.setData(Qt.UserRole, float(v))
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    if ("Ratio" in str(cols[j]) or str(cols[j]).startswith("Razão")) and float(v) > 1.0:
                        it.setForeground(QBrush(QColor(VERMELHO)))          # razão > 1: vermelho (22/dez)
                t.setItem(i, j, it)
        t.setSortingEnabled(True)
        t.resizeColumnsToContents()
        self.lb.setText(f"TABLE: {nome} — {len(lin)} linha(s)")

    def exportar_excel(self, arq: str | None = None) -> Path | None:
        if arq is None:
            arq, _ = QFileDialog.getSaveFileName(self, "Exportar tabelas", str(self.pasta / "tabelas.xlsx"),
                                                 "Excel (*.xlsx)")
            if not arq:
                return None
        return T.exportar_excel(self.tabs, arq)

    def exportar_csv(self, arq: str | None = None) -> Path | None:
        k = self.lista.currentRow()
        if k < 0:
            return None
        nome, cols, _ = self.tabs[k]
        if arq is None:
            arq, _ = QFileDialog.getSaveFileName(self, "Exportar tabela", str(self.pasta / f"{nome.replace('/', '-')}.csv"),
                                                 "CSV (*.csv)")
            if not arq:
                return None
        return T.exportar_csv((nome, cols, self.linhas_mostradas()), arq)
