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
    """consulta=True (painel Modelo, 22/dez): tabela só de consulta — nenhuma célula editável; o que se insere no
    modelo vai pelo painel de edição da esquerda (duplo clique na linha)."""

    def __init__(self, colunas, so_leitura=(), consulta: bool = False):
        super().__init__(0, len(colunas))
        self.setHorizontalHeaderLabels(colunas)
        from interface.tabela_colunas import configurar
        configurar(self)
        self.horizontalHeader().setStretchLastSection(True)
        self.verticalHeader().setVisible(False)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.so_leitura = set(range(len(colunas))) if consulta else set(so_leitura)
        if consulta:
            self.setEditTriggers(QAbstractItemView.NoEditTriggers)

    def preencher(self, linhas):
        """Linhas da tabela. ComboAdiado: em tabela grande (> LIMITE_COMBOS linhas) a célula mostra o texto e a
        caixa só é criada quando a célula vira a atual (16/dez: 1 000 barras × 4 caixas levavam ~5 s ao abrir um
        modelo do SOLIDWORKS); em tabela pequena vira caixa na hora, como antes."""
        self.blockSignals(True)
        self.setRowCount(0)
        self._adiadas = {}
        self.setRowCount(len(linhas))
        grande = len(linhas) > LIMITE_COMBOS
        if not getattr(self, "_liga_adiadas", False):
            self.currentCellChanged.connect(self._criar_adiada)
            self._liga_adiadas = True
        for i, ln in enumerate(linhas):
            for j, v in enumerate(ln):
                if isinstance(v, ComboAdiado):
                    if not grande:
                        v = v.criar()
                    else:
                        self._adiadas[(i, j)] = v
                        it = QTableWidgetItem(str(v.atual))
                        it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                        self.setItem(i, j, it)
                        continue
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

    def _criar_adiada(self, i, j, *_):
        v = getattr(self, "_adiadas", {}).pop((i, j), None)
        if v is not None:
            self.setCellWidget(i, j, v.criar())

    def caixa(self, i, j) -> QComboBox | None:
        """A caixa da célula (criada agora, se estava adiada)."""
        self._criar_adiada(i, j)
        w = self.cellWidget(i, j)
        return w if isinstance(w, QComboBox) else None

    def texto(self, i, j) -> str:
        w = self.cellWidget(i, j)
        if isinstance(w, QComboBox):
            return w.currentText()
        it = self.item(i, j)
        return it.text() if it else ""

    def linhas_selecionadas(self) -> list[int]:
        return sorted({i.row() for i in self.selectedIndexes()})


LIMITE_COMBOS = 200            # linhas: acima disto as caixas da tabela são criadas só ao entrar na célula


class ComboAdiado:
    """Caixa de escolha a criar depois (Tabela.preencher): itens, valor atual e função ao mudar."""

    def __init__(self, itens, atual=None, ao_mudar=None):
        self.itens, self.atual, self.ao_mudar = list(itens), atual, ao_mudar

    def criar(self) -> QComboBox:
        return combo(self.itens, self.atual, self.ao_mudar)


def combo(itens, atual=None, ao_mudar=None) -> QComboBox:
    c = QComboBox()
    c.addItems(list(itens))
    if atual is not None:
        c.setCurrentText(str(atual))
    if ao_mudar:
        c.currentTextChanged.connect(ao_mudar)
    return c


class ComboPreguicoso(QComboBox):
    """Caixa editável cuja lista só é montada (preencher(caixa)) quando alguém vai usá-la — abrir a lista, entrar
    na caixa ou pedir count/itemText. Rodada 2 de tempo (17/dez): as listas de ~9 000 perfis das abas Seções e Barras
    liam o catálogo do SOLIDWORKS (~0,8 s) ao criar a janela e ordenavam tudo de novo a cada recarregar. O texto
    digitado/definido vale sem a lista."""

    def __init__(self, preencher=None):
        super().__init__()
        self.setEditable(True)
        self._preencher = preencher

    def adiar(self, preencher, texto: str = "") -> None:
        """Troca a lista por outra, montada só quando for usada; texto atual = texto."""
        self.clear()
        self._preencher = preencher
        self.setCurrentText(texto)

    def garantir(self) -> None:
        """Monta a lista agora (uma vez), mantendo o texto atual."""
        if self._preencher is None:
            return
        f, self._preencher = self._preencher, None
        txt = self.currentText()
        self.blockSignals(True)
        f(self)
        self.setCurrentText(txt)
        self.blockSignals(False)

    def showPopup(self):
        self.garantir()
        super().showPopup()

    def focusInEvent(self, ev):
        self.garantir()
        super().focusInEvent(ev)

    def count(self) -> int:
        self.garantir()
        return super().count()

    def itemText(self, i: int) -> str:
        self.garantir()
        return super().itemText(i)


def botao(txt, func) -> QPushButton:
    b = QPushButton(txt)
    b.clicked.connect(func)
    return b
