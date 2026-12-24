"""Parte da interface da QTableWidget que as tabelas sobre um modelo de dados (QTableView + QAbstractTableModel)
repetem: rowCount, columnCount, horizontalHeaderItem e item(i, j). Era a mesma em TabelaResultados e no editor
(editor_abas.tabela_modelo.TabelaModelo) — rodada 21. Cada tabela diz a classe da célula em _ITEM."""
from __future__ import annotations

from PySide6.QtWidgets import QTableWidgetItem


class ComoTabelaWidget:
    """Mixin (antes do QTableView): self.modelo tem colunas, rowCount() e columnCount(); _ITEM(tabela, i, j)."""

    _ITEM = None

    def rowCount(self) -> int:
        return self.modelo.rowCount()

    def columnCount(self) -> int:
        return self.modelo.columnCount()

    def horizontalHeaderItem(self, c: int):
        return QTableWidgetItem(self.modelo.colunas[c]) if 0 <= c < len(self.modelo.colunas) else None

    def item(self, i: int, j: int):
        return self._ITEM(self, i, j) if 0 <= i < self.rowCount() and 0 <= j < self.columnCount() else None
