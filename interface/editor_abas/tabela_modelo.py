"""Tabela do editor sobre um modelo de dados (QTableView + QAbstractTableModel) para as tabelas enormes (17/dez,
rodada 2 de tempo): 100 000 cargas nodais viravam 800 000 QTableWidgetItem e 600 000 textos formatados ao mostrar a
aba Cargas (~3,8 s). Aqui as linhas ficam como estão (números crus) e o texto da célula é formatado só quando a
célula aparece na tela (ou quando alguém pede texto()).

Mesma interface que o editor e os testes usam da Tabela (QTableWidget): preencher, texto, item(i, j).text()/
setText, setItem, cellWidget, setCurrentCell, caixa, linhas_selecionadas, removeRow, rowCount, cellChanged,
itemSelectionChanged e horizontalHeaderItem (menu das colunas). Caixas de escolha (ComboAdiado) como na Tabela:
na hora em tabela pequena, ao entrar na célula em tabela grande."""
from __future__ import annotations

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QComboBox, QTableView, QTableWidgetItem

from interface.editor_abas.util import LIMITE_COMBOS, ComboAdiado
from interface.tabela_como_widget import ComoTabelaWidget

# papéis de texto já resolvidos: ler Qt.DisplayRole custa ~8 µs no PySide6 e o ajuste de colunas chama data() ~8×
# por célula de 1 000 linhas (40 000 chamadas na aba Nós do modelo grande: 0,37 s → 0,03 s; rodada 3 de tempo)
PAPEIS_TEXTO = (Qt.DisplayRole, Qt.EditRole)
_EDITAR = Qt.EditRole


class _Modelo(QAbstractTableModel):
    def __init__(self, tabela, colunas):
        super().__init__(tabela)
        self.t, self.colunas = tabela, list(colunas)
        self.linhas: list[list] = []
        self.formatos: dict = {}                 # coluna → função valor cru → texto (aplicada só ao mostrar)

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.linhas)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.colunas)

    def texto(self, i: int, j: int) -> str:
        v = self.linhas[i][j]
        if isinstance(v, str):
            return v
        if isinstance(v, ComboAdiado):
            return str(v.atual)
        f = self.formatos.get(j)
        return f(v) if f else str(v)

    def data(self, ix, role=Qt.DisplayRole):
        if role in PAPEIS_TEXTO and ix.isValid():
            return self.texto(ix.row(), ix.column())
        return None

    def setData(self, ix, valor, role=Qt.EditRole):
        if role != _EDITAR or not ix.isValid():
            return False
        self.linhas[ix.row()][ix.column()] = str(valor)
        self.dataChanged.emit(ix, ix)
        if not self.t.signalsBlocked():
            self.t.cellChanged.emit(ix.row(), ix.column())
        return True

    def flags(self, ix):
        f = Qt.ItemIsEnabled | Qt.ItemIsSelectable
        if ix.isValid() and ix.column() not in self.t.so_leitura and not isinstance(
                self.linhas[ix.row()][ix.column()], ComboAdiado):
            f |= Qt.ItemIsEditable
        return f

    def headerData(self, sec, ori, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and ori == Qt.Horizontal and 0 <= sec < len(self.colunas):
            return self.colunas[sec]
        return None

    def removeRows(self, i, n, parent=QModelIndex()):
        self.beginRemoveRows(parent, i, i + n - 1)
        del self.linhas[i:i + n]
        self.endRemoveRows()
        return True


class _Item:
    """item(i, j) da QTableWidget: text() e setText() na célula do modelo."""

    def __init__(self, t, i, j):
        self.t, self.i, self.j = t, i, j

    def text(self) -> str:
        return self.t.texto(self.i, self.j)

    def setText(self, s: str) -> None:
        m = self.t.modelo
        m.setData(m.index(self.i, self.j), s)


class TabelaModelo(ComoTabelaWidget, QTableView):
    _ITEM = _Item
    cellChanged = Signal(int, int)
    currentCellChanged = Signal(int, int, int, int)
    itemSelectionChanged = Signal()

    def __init__(self, colunas, so_leitura=(), formatos: dict | None = None, consulta: bool = False):
        """consulta=True: só consulta (nenhuma célula editável pela tela — edição pelo painel da esquerda)."""
        super().__init__()
        self.so_leitura = set(range(len(colunas))) if consulta else set(so_leitura)
        if consulta:
            self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.modelo = _Modelo(self, colunas)
        self.modelo.formatos = dict(formatos or {})
        self.setModel(self.modelo)
        from interface.tabela_colunas import configurar
        configurar(self)
        self.horizontalHeader().setStretchLastSection(True)
        self.verticalHeader().setVisible(False)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._adiadas: dict = {}
        self.selectionModel().currentChanged.connect(self._mudou_atual)
        self.selectionModel().selectionChanged.connect(lambda *_: self.itemSelectionChanged.emit())

    # ---- preencher / ler -------------------------------------------------------------------------------------
    def preencher(self, linhas) -> None:
        """Linhas (valores crus; texto pela função de formato da coluna, só ao mostrar). ComboAdiado: caixa na hora
        em tabela pequena (≤ LIMITE_COMBOS linhas), ao entrar na célula em tabela grande."""
        self.blockSignals(True)
        self.modelo.beginResetModel()
        self.modelo.linhas = [list(ln) for ln in linhas]
        self.modelo.endResetModel()
        self._com_widgets = False                  # o reset tira as caixas (editores persistentes) das células
        self._adiadas = {}
        for i, ln in enumerate(self.modelo.linhas):
            for j, v in enumerate(ln):
                if isinstance(v, ComboAdiado):
                    self._adiadas[(i, j)] = v
        if len(self.modelo.linhas) <= LIMITE_COMBOS:
            for i, j in list(self._adiadas):
                self._criar_adiada(i, j)
        self.blockSignals(False)
        from interface.tabela_colunas import ajustar
        ajustar(self)

    def texto(self, i: int, j: int) -> str:
        w = self.cellWidget(i, j)
        if isinstance(w, QComboBox):
            return w.currentText()
        return self.modelo.texto(i, j)

    def setItem(self, i: int, j: int, it: QTableWidgetItem) -> None:
        self.modelo.setData(self.modelo.index(i, j), it.text())

    # ---- caixas ------------------------------------------------------------------------------------------------
    def cellWidget(self, i: int, j: int):
        return self.indexWidget(self.modelo.index(i, j))

    def setCellWidget(self, i: int, j: int, w) -> None:
        self.setIndexWidget(self.modelo.index(i, j), w)

    def setIndexWidget(self, ix, w) -> None:  # noqa: N802 — nome do Qt
        if w is not None:
            self._com_widgets = True                   # caixa na célula: a largura vem do Qt (editor persistente)
        super().setIndexWidget(ix, w)

    def sizeHintForColumn(self, coluna: int) -> int:  # noqa: N802 — nome do Qt
        """A mesma largura do Qt sem o sizeHint do delegado em cada uma das ~1 000 linhas (interface/tabela_largura,
        r40); com alguma caixa na tabela, a do Qt (a caixa entra na largura)."""
        if getattr(self, "_com_widgets", False) or not 0 <= coluna < self.modelo.columnCount():
            return super().sizeHintForColumn(coluna)
        from interface.tabela_largura import largura_coluna
        w = largura_coluna(self, coluna, self.modelo.texto)
        return super().sizeHintForColumn(coluna) if w is None else w     # r48: delegado sem displayText

    def _criar_adiada(self, i: int, j: int) -> None:
        v = self._adiadas.pop((i, j), None)
        if v is not None:
            self.setCellWidget(i, j, v.criar())

    def _mudou_atual(self, atual, anterior):
        if atual.isValid():
            self._criar_adiada(atual.row(), atual.column())
        self.currentCellChanged.emit(atual.row(), atual.column(), anterior.row(), anterior.column())

    def setCurrentCell(self, i: int, j: int) -> None:
        self.setCurrentIndex(self.modelo.index(i, j))

    def caixa(self, i: int, j: int) -> QComboBox | None:
        self._criar_adiada(i, j)
        w = self.cellWidget(i, j)
        return w if isinstance(w, QComboBox) else None

    # ---- linhas ------------------------------------------------------------------------------------------------
    def linhas_selecionadas(self) -> list[int]:
        return sorted({ix.row() for ix in self.selectionModel().selectedIndexes()})

    def removeRow(self, i: int) -> None:
        self.modelo.removeRows(i, 1)
        self._adiadas = {(a if a < i else a - 1, b): v for (a, b), v in self._adiadas.items() if a != i}
