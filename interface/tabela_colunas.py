"""Colunas das tabelas como no Excel/SAP2000 (pedido 15/dez): largura arrastável na borda do cabeçalho, colunas que
mudam de lugar arrastando o cabeçalho e menu do botão direito no cabeçalho (mover, ocultar, mostrar, ajustar)."""
from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHeaderView, QMenu


def configurar(tabela, largura_max: int = 260) -> None:
    """Liga tudo numa QTableWidget/QTableView. largura_max: teto do ajuste automático (texto longo não estica o painel)."""
    hh = tabela.horizontalHeader()
    hh.setSectionResizeMode(QHeaderView.Interactive)
    hh.setSectionsMovable(True)
    hh.setMinimumSectionSize(30)
    hh.setContextMenuPolicy(Qt.CustomContextMenu)
    hh.customContextMenuRequested.connect(lambda pos: menu(tabela, hh.logicalIndexAt(pos)).exec(hh.mapToGlobal(pos)))
    tabela._largura_max = largura_max
    tabela._ajustada = False


def ajustar(tabela, sempre: bool = False) -> None:
    """Largura pelo conteúdo (com teto). Sem 'sempre', só na 1ª vez: depois fica a largura que o usuário arrastou."""
    if getattr(tabela, "_ajustada", False) and not sempre:
        return
    tabela.resizeColumnsToContents()
    hh = tabela.horizontalHeader()
    for c in range(hh.count()):
        if hh.sectionSize(c) > getattr(tabela, "_largura_max", 260):
            hh.resizeSection(c, tabela._largura_max)
    tabela._ajustada = tabela.rowCount() > 0


def mover(tabela, coluna: int, passo: int) -> None:
    """Move a coluna (índice lógico) passo posições na tela (−1 esquerda, +1 direita)."""
    hh = tabela.horizontalHeader()
    vis = hh.visualIndex(coluna)
    alvo = vis + passo
    if 0 <= alvo < hh.count():
        hh.moveSection(vis, alvo)


def menu(tabela, coluna: int) -> QMenu:
    hh = tabela.horizontalHeader()
    mn = QMenu(tabela)
    nome = tabela.horizontalHeaderItem(coluna).text() if coluna >= 0 and tabela.horizontalHeaderItem(coluna) else ""
    if coluna >= 0:
        vis = hh.visualIndex(coluna)
        a = mn.addAction(f"Mover “{nome}” para a esquerda", lambda: mover(tabela, coluna, -1))
        a.setEnabled(vis > 0)
        a = mn.addAction(f"Mover “{nome}” para a direita", lambda: mover(tabela, coluna, +1))
        a.setEnabled(vis < hh.count() - 1)
        mn.addAction("Mover para o início", lambda: mover(tabela, coluna, -hh.visualIndex(coluna)))
        mn.addAction("Mover para o fim", lambda: mover(tabela, coluna, hh.count() - 1 - hh.visualIndex(coluna)))
        mn.addSeparator()
        a = mn.addAction(f"Ocultar “{nome}”", lambda: hh.setSectionHidden(coluna, True))
        a.setEnabled(sum(not hh.isSectionHidden(c) for c in range(hh.count())) > 1)
        mn.addAction("Ajustar largura desta coluna", lambda: tabela.resizeColumnToContents(coluna))
    ocultas = [c for c in range(hh.count()) if hh.isSectionHidden(c)]
    sub = mn.addMenu("Mostrar coluna")
    sub.setEnabled(bool(ocultas))
    for c in ocultas:
        it = tabela.horizontalHeaderItem(c)
        sub.addAction(it.text() if it else str(c), lambda c=c: hh.setSectionHidden(c, False))
    mn.addAction("Ajustar todas as larguras", lambda: ajustar(tabela, True))
    mn.addAction("Ordem e colunas originais", lambda: original(tabela))
    return mn


def original(tabela) -> None:
    hh = tabela.horizontalHeader()
    for c in range(hh.count()):
        hh.setSectionHidden(c, False)
        vis = hh.visualIndex(c)
        if vis != c:
            hh.moveSection(vis, c)
    ajustar(tabela, True)
