"""Caixas de GRUPOS e de ITENS selecionados (23/dez), como as do Membro estrutural (interface/esboco/membro_grupos.py:
lista "Grupos" com Novo grupo / Excluir grupo e a lista das linhas do grupo), num widget próprio para qualquer
PropertyManager: o painel de cargas e o de Fixação usam estas.

CaixaGrupos: lista dos grupos (texto livre por linha), Novo grupo, Excluir grupo (Del), duplo clique = renomear.
CaixaItens: os nós/barras do grupo ativo (texto + dado); clique = realçar na vista; Del ou botão direito › Remover;
botão direito › Mover para › outro grupo; botão direito › Mostrar na vista."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QGroupBox, QHBoxLayout, QInputDialog, QListWidget, QListWidgetItem,
                               QMenu, QPushButton, QVBoxLayout)


class CaixaGrupos(QGroupBox):
    """Lista de grupos + Novo grupo / Excluir grupo. Sinais: escolheu(i), novo(), excluir(i), renomear(i, nome)."""
    escolheu = Signal(int)
    novo = Signal()
    excluir = Signal(int)
    renomear = Signal(int, str)

    def __init__(self, titulo: str = "Grupos", parent=None):
        super().__init__(titulo, parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 4, 6, 6)
        self.lista = QListWidget()
        self.lista.setMaximumHeight(110)
        self.lista.setToolTip("Cada grupo tem a sua configuração. Clique num grupo para ver e editar os itens e os "
                              "parâmetros dele; o clique na vista põe no grupo ativo. Duplo clique: renomear.")
        self.lista.currentRowChanged.connect(lambda i: self.escolheu.emit(i) if i >= 0 else None)
        self.lista.itemDoubleClicked.connect(lambda it: self.pedir_nome(self.lista.row(it)))
        v.addWidget(self.lista)
        h = QHBoxLayout()
        self.bt_novo = QPushButton("Novo grupo")
        self.bt_novo.setToolTip("Grupo novo com a sua própria configuração (começa com a do grupo ativo)")
        self.bt_excluir = QPushButton("Excluir grupo")
        self.bt_excluir.setToolTip("Tira o grupo selecionado e o que ele aplicou (Del na lista); ✓ confirma")
        self.bt_novo.clicked.connect(self.novo.emit)
        self.bt_excluir.clicked.connect(lambda: self.excluir.emit(self.lista.currentRow()))
        h.addWidget(self.bt_novo)
        h.addWidget(self.bt_excluir)
        v.addLayout(h)
        QShortcut(QKeySequence(Qt.Key_Delete), self.lista, context=Qt.WidgetShortcut).activated.connect(
            self.bt_excluir.click)
        self.nome_hook = None                       # testes: função(nome atual) → nome novo (sem diálogo)

    def encher(self, textos: list[str], ativo: int):
        self.lista.blockSignals(True)
        self.lista.clear()
        for t in textos:
            it = QListWidgetItem(t)
            it.setToolTip(t)
            self.lista.addItem(it)
        self.lista.setCurrentRow(ativo)
        self.lista.blockSignals(False)
        self.bt_excluir.setEnabled(len(textos) > 0)

    def pedir_nome(self, i: int):
        it = self.lista.item(i)
        if it is None:
            return
        atual = it.data(Qt.UserRole) or it.text().split(" — ")[0]
        if self.nome_hook is not None:
            nome, ok = self.nome_hook(atual), True
        else:
            nome, ok = QInputDialog.getText(self, "Renomear grupo", "Nome do grupo", text=atual)
        if ok and str(nome).strip():
            self.renomear.emit(i, str(nome).strip())


class CaixaItens(QListWidget):
    """Itens (nós/barras) do grupo ativo. Sinais: clicou(dado), remover([dados]), mover([dados], grupo)."""
    clicou = Signal(object)
    remover = Signal(list)
    mover = Signal(list, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setMaximumHeight(150)
        self.setToolTip("Itens do grupo ativo. Clique: realça na vista. Del ou botão direito › Remover: tira do grupo. "
                        "Botão direito › Mover para: passa para outro grupo.")
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)
        self.itemClicked.connect(lambda it: self.clicou.emit(it.data(Qt.UserRole)))
        QShortcut(QKeySequence(Qt.Key_Delete), self, context=Qt.WidgetShortcut).activated.connect(
            lambda: self.remover.emit(self.marcados()))
        self.grupos: list[str] = []                 # nomes dos grupos (Mover para)
        self.ativo = 0

    def encher(self, itens: list[tuple[str, object]], grupos: list[str], ativo: int):
        self.blockSignals(True)
        self.clear()
        for txt, dado in itens:
            it = QListWidgetItem(txt)
            it.setData(Qt.UserRole, dado)
            it.setToolTip(txt)
            self.addItem(it)
        self.blockSignals(False)
        self.grupos, self.ativo = list(grupos), ativo

    def marcados(self) -> list:
        return [it.data(Qt.UserRole) for it in self.selectedItems()]

    def montar_menu(self, it=None) -> QMenu:
        """Menu do botão direito (sem abrir — testável)."""
        mn = QMenu(self)
        if it is not None and not it.isSelected():
            self.setCurrentItem(it)
        ds = self.marcados()
        if not ds:
            return mn
        mn.addAction("Remover", lambda: self.remover.emit(ds))
        mv = mn.addMenu("Mover para")
        for k, nome in enumerate(self.grupos):
            if k != self.ativo:
                mv.addAction(nome, lambda k=k: self.mover.emit(ds, k))
        mv.setEnabled(len(self.grupos) > 1)
        mn.addAction("Mostrar na vista", lambda: self.clicou.emit(ds[0]))
        return mn

    def _menu(self, pos):
        mn = self.montar_menu(self.itemAt(pos))
        if not mn.isEmpty():
            mn.popup(self.mapToGlobal(pos))
