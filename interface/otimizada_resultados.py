"""Resultados da Análise otimizada (22/dez): tabela ordenável (variante, valor de cada variável, massa, razão máxima
por norma, barra que governa, atende ao fator, deslocamento, reação e tensão máximos) com a ótima em destaque. O
gráfico (GraficoOtim) mora em interface/otimizada_grafico (29/dez: opções em linha)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableWidget, QTableWidgetItem

from interface.otimizada_grafico import VERDE, VERMELHO
from nucleo.otimizacao import relatorio as RL
from nucleo.otimizacao.rodar import otimo


class _Item(QTableWidgetItem):
    """Célula que ordena pelo número guardado (None vai para o fim)."""

    def __init__(self, texto: str, num=None):
        super().__init__(texto)
        self.num = num
        self.setFlags(self.flags() & ~Qt.ItemIsEditable)
        if num is not None:
            self.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

    def __lt__(self, o):
        a, b = self.num, getattr(o, "num", None)
        if a is None or b is None:
            return (a is None, self.text()) < (b is None, o.text())
        return a < b


class TabelaResultados(QTableWidget):
    """Uma linha por variante; linha.data(UserRole) = índice da variante nos resultados."""

    def __init__(self, parent=None):
        super().__init__(0, 0, parent)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setAlternatingRowColors(True)
        self.verticalHeader().setVisible(False)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.resultados: list = []
        self.i_otimo = None

    def preencher(self, resultados, variaveis, normas, fator):
        self.setSortingEnabled(False)
        self.resultados = list(resultados)
        self.i_otimo = otimo(self.resultados, fator)
        por = {v["chave"]: v for v in variaveis}
        chaves = list(self.resultados[0]["valores"]) if self.resultados else []
        cab = ["Variante"] + [por[k]["rotulo"] if k in por else k for k in chaves] + ["Massa (kg)"] \
            + [f"Razão {n}" for n in normas] + ["Governa", f"Atende (≤ {RL.br(fator, 2)})", "δmáx (mm)",
                                                  "Reação máx. (kN)", "σmáx (MPa)"]
        self.clear()
        self.setColumnCount(len(cab))
        self.setHorizontalHeaderLabels(cab)
        self.setRowCount(len(self.resultados))
        for i, r in enumerate(self.resultados):
            g = r.get("governa")
            cel = [_Item(r.get("nome", ""), i)]
            cel[0].setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            for k in chaves:
                x = r["valores"].get(k)
                cel.append(_Item(RL.valor(x), x if isinstance(x, (int, float)) else None))
            cel.append(_Item(RL.br(r.get("massa"), 1), r.get("massa")))
            for n in normas:
                x = (r["normas"].get(n) or {}).get("razao")
                it = _Item(RL.br(x), x)
                if x is not None and x > fator + 1e-9:
                    it.setForeground(QBrush(QColor(VERMELHO)))
                cel.append(it)
            cel.append(_Item(f"{g[1]} ({g[2]}, {g[0]})" if g else (r.get("erro") or "–")))
            ok = bool(r.get("atende"))
            it = _Item("sim" if ok else "não", 1 if ok else 0)
            it.setForeground(QBrush(QColor(VERDE if ok else VERMELHO)))
            cel.append(it)
            cel.append(_Item(RL.br(r.get("desloc"), 2), r.get("desloc")))
            cel.append(_Item(RL.br(r.get("reacao"), 1), r.get("reacao")))
            cel.append(_Item(RL.br(r.get("tensao"), 1), r.get("tensao")))
            for c, it in enumerate(cel):
                it.setData(Qt.UserRole, i)
                if i == self.i_otimo:
                    f = QFont(it.font())
                    f.setBold(True)
                    it.setFont(f)
                    it.setBackground(QBrush(QColor(46, 125, 50, 60)))
                    if c == 0:
                        it.setText(f"{r.get('nome', '')} ★ ótima")
                        it.setToolTip("A mais leve que atende todas as normas com razão ≤ fator")
                self.setItem(i, c, it)
        self.setSortingEnabled(True)
        self.resizeColumnsToContents()
        for c in range(self.columnCount()):                    # negrito da ótima: folga para não cortar
            self.setColumnWidth(c, self.columnWidth(c) + 16)
        if self.i_otimo is not None:
            self.selecionar(self.i_otimo)

    def selecionar(self, i: int):
        for row in range(self.rowCount()):
            it = self.item(row, 0)
            if it is not None and it.data(Qt.UserRole) == i:
                self.selectRow(row)
                self.scrollToItem(it)
                return

    def escolhida(self) -> int | None:
        """Índice (nos resultados) da linha selecionada; sem seleção, a ótima."""
        rows = self.selectionModel().selectedRows() if self.selectionModel() else []
        if rows:
            it = self.item(rows[0].row(), 0)
            if it is not None:
                return it.data(Qt.UserRole)
        return self.i_otimo
