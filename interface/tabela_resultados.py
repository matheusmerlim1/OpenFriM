"""Tabela da aba Resultados (nós e barras) sobre um modelo de dados (rodada 3 de tempo, 17/dez): no andaime de
17 000 barras a QTableWidget criava ~400 000 QTableWidgetItem a cada troca de combinação (~2 s). Aqui as linhas
ficam como vieram e o valor da célula (número com 6 algarismos significativos ou texto) sai só quando a célula
aparece. Mesmo valor por célula que a tabela antiga (DisplayRole = int, float(f"{v:.6g}") ou texto), o mesmo
destaque em vermelho, ordenação pela 1ª coluna (decrescente) ou pela clicada no cabeçalho (vazio, números, textos) e a mesma interface usada pelo
painel e pelos testes: preencher, item(i, j).data/text, horizontalHeaderItem, rowCount, setRowCount(0),
cellClicked, cellDoubleClicked, selectRow, scrollToItem, currentRow."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import QAbstractItemView, QTableView

from interface.tabela_como_widget import ComoTabelaWidget

_MOSTRAR = Qt.DisplayRole                       # ler Qt.X a cada chamada custa ~8 µs no PySide6
_EDITAR = Qt.EditRole
_COR = Qt.ForegroundRole
_VERMELHO = QBrush(QColor(Qt.red))
_DESC = Qt.DescendingOrder


def valor_celula(v):
    """O que a célula mostra: inteiro como está, número com 6 algarismos significativos (em m ou kip, 4 casas
    fixas apagariam deslocamentos pequenos), o resto como texto."""
    if isinstance(v, (int, float, np.floating)) and not isinstance(v, bool):
        return v if isinstance(v, int) else float(f"{float(v):.6g}")
    return str(v)


def _chave_ordem(v):
    """Vazio, depois números, depois texto (a QTableWidget punha "" antes dos números ao comparar como texto)."""
    if isinstance(v, (int, float)):
        return (1, v, "")
    return (0 if v == "" else 2, 0, v)


def _ordem_crescente(linhas: list, coluna: int, desc: bool) -> list[int] | None:
    """Coluna de inteiros distintos já em ordem crescente (as linhas vêm por nº de nó/barra): a ordem do sort é a
    própria ou a inversa (chaves distintas: o mesmo resultado do sort estável) — tempo-58, sem a chave de cada linha
    a cada troca de combinação. None = ordenar de verdade."""
    ant = None
    for x in linhas:
        v = x[coluna]
        if type(v) is not int or (ant is not None and v <= ant):
            return None
        ant = v
    return list(range(len(linhas) - 1, -1, -1)) if desc else list(range(len(linhas)))


class _Modelo(QAbstractTableModel):
    def __init__(self, tabela, colunas):
        super().__init__(tabela)
        self.colunas = list(colunas)
        self.linhas: list = []
        self.ordem: list[int] = []               # linha na tela → linha original (ordenação)
        self.destaque = None                     # destaque(i original, j) → vermelho

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.ordem)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.colunas)

    def valor(self, i: int, j: int):
        return valor_celula(self.linhas[self.ordem[i]][j])

    def data(self, ix, role=Qt.DisplayRole):
        if role == _MOSTRAR or role == _EDITAR:
            return self.valor(ix.row(), ix.column())
        if role == _COR and self.destaque is not None and self.destaque(self.ordem[ix.row()], ix.column()):
            return _VERMELHO
        return None

    def headerData(self, sec, ori, role=Qt.DisplayRole):
        if role == _MOSTRAR and ori == Qt.Horizontal and 0 <= sec < len(self.colunas):
            return self.colunas[sec]
        return None

    def sort(self, coluna, ordem=Qt.AscendingOrder):
        if not 0 <= coluna < len(self.colunas):
            return
        self.layoutAboutToBeChanged.emit()
        rapida = _ordem_crescente(self.linhas, coluna, ordem == _DESC)
        if rapida is not None:
            self.ordem = rapida
        else:
            self.ordem.sort(key=lambda i: _chave_ordem(valor_celula(self.linhas[i][coluna])), reverse=ordem == _DESC)
        self.layoutChanged.emit()


class _Item:
    """item(i, j) da QTableWidget: data(DisplayRole) e text() da célula."""

    def __init__(self, t, i, j):
        self.t, self.i, self.j = t, i, j

    def data(self, role=Qt.DisplayRole):
        return self.t.modelo.data(self.t.modelo.index(self.i, self.j), role)

    def text(self) -> str:
        return str(self.t.modelo.valor(self.i, self.j))


class TabelaResultados(ComoTabelaWidget, QTableView):
    _ITEM = _Item
    cellClicked = Signal(int, int)
    cellDoubleClicked = Signal(int, int)

    def __init__(self, colunas):
        super().__init__()
        self.modelo = _Modelo(self, colunas)
        self.setModel(self.modelo)
        from interface.numero_tela import DelegadoNumero
        self.opc = None                                # Opções do gráfico: casas dos números exibidos (UX A12)
        self.setItemDelegate(DelegadoNumero(lambda: self.opc, self))
        from interface.tabela_colunas import configurar
        configurar(self)                               # arrastar largura/ordem; botão direito no cabeçalho
        self.verticalHeader().setVisible(False)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setSortingEnabled(True)                    # como a QTableWidget: 1ª coluna, decrescente, até clicar
        self.clicked.connect(lambda ix: self.cellClicked.emit(ix.row(), ix.column()))
        self.doubleClicked.connect(lambda ix: self.cellDoubleClicked.emit(ix.row(), ix.column()))

    def preencher(self, linhas, destaque=None) -> None:
        m = self.modelo
        m.beginResetModel()
        m.linhas = linhas
        m.ordem = list(range(len(linhas)))
        m.destaque = destaque
        m.endResetModel()
        col = self.horizontalHeader().sortIndicatorSection()
        if 0 <= col < m.columnCount():                  # ordenação escolhida pelo usuário continua
            m.sort(col, self.horizontalHeader().sortIndicatorOrder())
        from interface.tabela_colunas import ajustar
        ajustar(self)

    def sizeHintForColumn(self, coluna: int) -> int:  # noqa: N802 — nome do Qt
        """A mesma largura do Qt sem o sizeHint do delegado em cada uma das ~1 000 linhas (interface/tabela_largura)."""
        if not 0 <= coluna < self.modelo.columnCount():
            return super().sizeHintForColumn(coluna)
        from interface.tabela_largura import largura_coluna
        w = largura_coluna(self, coluna, self.modelo.valor)
        return super().sizeHintForColumn(coluna) if w is None else w     # r48: delegado sem displayText

    def setHorizontalHeaderLabels(self, cols) -> None:
        self.modelo.colunas = list(cols)
        self.modelo.headerDataChanged.emit(Qt.Horizontal, 0, max(len(cols) - 1, 0))

    def setRowCount(self, n: int) -> None:
        """Só para limpar (n = 0), como o painel usa."""
        if n == 0:
            self.preencher([])

    def currentRow(self) -> int:
        return self.currentIndex().row()

    def scrollToItem(self, it) -> None:
        self.scrollTo(self.modelo.index(it.i, it.j))
