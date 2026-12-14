"""Lista de opções com caixas de marcar (parâmetro "multi" dos modelos prontos: casos de sobrecarga das normas)."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QListWidget, QListWidgetItem


class CampoMulti(QListWidget):
    """Cada opção é uma linha marcável; `mudou` avisa a cada marcação. Altura para até 8 linhas (rola se houver mais)."""
    mudou = Signal()

    def __init__(self, opcoes: list[str], marcados: list[str]):
        super().__init__()
        self.setWordWrap(True)
        self.setSelectionMode(QAbstractItemView.NoSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        for o in opcoes:
            it = QListWidgetItem(o)
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if o in marcados else Qt.Unchecked)
            it.setToolTip(o)
            self.addItem(it)
        self.setMinimumHeight(min(len(opcoes), 8) * (self.fontMetrics().height() * 2 + 4) + 6)
        self.itemChanged.connect(lambda _: self.mudou.emit())

    def marcados(self) -> list[str]:
        return [self.item(k).text() for k in range(self.count()) if self.item(k).checkState() == Qt.Checked]

    def marcar(self, opcoes: list[str]):
        for k in range(self.count()):
            self.item(k).setCheckState(Qt.Checked if self.item(k).text() in opcoes else Qt.Unchecked)
