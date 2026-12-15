"""Utilitários do editor: formatação, fatores de combinação, tabela, combo e botão."""
from __future__ import annotations
import re
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QPushButton, QTableWidget,
    QTableWidgetItem, QWidget)


def num(txt) -> float:
    return float(str(txt).strip().replace(",", ".")) if str(txt).strip() else 0.0


def fmt(v: float, casas: int = 3) -> str:
    s = f"{v:.{casas}f}".rstrip("0").rstrip(".") if casas else f"{v:.0f}"
    return (s if s not in ("-0", "") else "0").replace(".", ",")


def ler_fatores(txt: str) -> list[tuple[str, float]]:
    """'1,2 DEAD + 1,6 LIVE - 0,5 X' → [("DEAD", 1.2), ("LIVE", 1.6), ("X", -0.5)]."""
    t = txt.replace(",", ".").replace("×", " ").replace("*", " ")
    casos = []
    for m in re.finditer(r"([+-]?)\s*(\d+(?:\.\d*)?)?\s*([A-Za-z_][\w\-.]*)", t):
        f = float(m.group(2)) if m.group(2) else 1.0
        casos.append((m.group(3), -f if m.group(1) == "-" else f))
    if not casos:
        raise ValueError(f"combinação vazia: '{txt}'")
    return casos


def escrever_fatores(casos) -> str:
    partes = []
    for k, (c, f) in enumerate(casos):
        sinal = "-" if f < 0 else ("+" if k else "")
        partes.append(f"{sinal} {fmt(abs(f))} {c}".strip())
    return " ".join(partes)


class Tabela(QTableWidget):
    def __init__(self, colunas, so_leitura=()):
        super().__init__(0, len(colunas))
        self.setHorizontalHeaderLabels(colunas)
        from interface.tabela_colunas import configurar
        configurar(self)
        self.horizontalHeader().setStretchLastSection(True)
        self.verticalHeader().setVisible(False)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.so_leitura = set(so_leitura)

    def preencher(self, linhas):
        self.blockSignals(True)
        self.setRowCount(len(linhas))
        for i, ln in enumerate(linhas):
            for j, v in enumerate(ln):
                if isinstance(v, QWidget):
                    self.setCellWidget(i, j, v)
                    continue
                it = QTableWidgetItem(str(v))
                if j in self.so_leitura:
                    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                self.setItem(i, j, it)
        self.blockSignals(False)
        from interface.tabela_colunas import ajustar
        ajustar(self)

    def texto(self, i, j) -> str:
        w = self.cellWidget(i, j)
        if isinstance(w, QComboBox):
            return w.currentText()
        it = self.item(i, j)
        return it.text() if it else ""

    def linhas_selecionadas(self) -> list[int]:
        return sorted({i.row() for i in self.selectedIndexes()})


def combo(itens, atual=None, ao_mudar=None) -> QComboBox:
    c = QComboBox()
    c.addItems(list(itens))
    if atual is not None:
        c.setCurrentText(str(atual))
    if ao_mudar:
        c.currentTextChanged.connect(ao_mudar)
    return c


def botao(txt, func) -> QPushButton:
    b = QPushButton(txt)
    b.clicked.connect(func)
    return b
