"""Editor das folhas do detalhamento (área central da aba 9 Detalhamento): abas das folhas em cima, a folha numa
QGraphicsView (zoom, pan, seleção, arrastar) e as edições como no SOLIDWORKS, com desfazer/refazer (QUndoStack).

Toda edição troca o ESTADO de edição do modelo (m.detalhamento, nucleo/detalhe/estado) por uma cópia alterada —
o comando guarda o antes e o depois — e a folha é refeita (nucleo/detalhe/folha.gerar, com as vistas e a lista
guardadas enquanto o modelo não muda). O que se edita aqui fica salvo junto do projeto."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QUndoCommand, QUndoStack
from PySide6.QtWidgets import QLabel, QTabBar, QVBoxLayout, QWidget

from interface.detalhe.cena import CenaFolha
from interface.detalhe.vista_folha import VistaFolha
from nucleo.detalhe import estado as E, folha as FO


class _Comando(QUndoCommand):
    def __init__(self, ed, antes: dict, depois: dict, texto: str):
        super().__init__(texto)
        self.ed, self.antes, self.depois = ed, antes, depois

    def redo(self):
        self.ed._aplicar(self.depois)

    def undo(self):
        self.ed._aplicar(self.antes)


class EditorDetalhe(QWidget):
    mudou = Signal()                    # o estado mudou (o projeto passa a ter alteração por salvar)
    selecao = Signal(list)              # itens selecionados (ItemGrupo)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.m = None
        self.des = None
        self.k = 0
        self._cache: dict = {}
        self.pilha = QUndoStack(self)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.abas = QTabBar()
        self.abas.setExpanding(False)
        self.abas.currentChanged.connect(self._trocou_folha)
        v.addWidget(self.abas)
        self.cena = CenaFolha(self)
        self.cena.ouvinte = self
        self.cena.selectionChanged.connect(lambda: self.selecao.emit(self.selecionados()))
        self.vista = VistaFolha(self.cena)
        self.vista.clicou.connect(self._clique_ferramenta)
        self.vista.tecla.connect(self._tecla)
        v.addWidget(self.vista, 1)
        self.lb_status = QLabel("")
        self.lb_status.setWordWrap(True)
        v.addWidget(self.lb_status)
        self.pedir_texto = None          # (título, rótulo, texto) → str | None; os testes trocam
        self.ferramentas = None          # interface/detalhe/ferramentas.Ferramentas (cliques na folha)

    # ---- modelo e folhas ---------------------------------------------------------------------------------------
    def abrir(self, m):
        """Mostra as folhas do modelo m (o estado de edição é o dele)."""
        if m is not self.m:
            self.pilha.clear()
            self._cache = {}
        self.m = m
        self.regenerar(ajustar=True)

    @property
    def estado(self) -> dict:
        return E.do_modelo(self.m)

    def regenerar(self, ajustar: bool = False):
        if self.m is None:
            return
        self.des = FO.gerar(self.m, self.estado, cache=self._cache)
        n = len(self.des.folhas)
        self.k = min(self.k, n - 1)
        self.abas.blockSignals(True)
        while self.abas.count() > n:
            self.abas.removeTab(self.abas.count() - 1)
        for i in range(n):
            t = f"Folha {i + 1}"
            if i < self.abas.count():
                self.abas.setTabText(i, t)
            else:
                self.abas.addTab(t)
        self.abas.setCurrentIndex(self.k)
        self.abas.blockSignals(False)
        self.cena.montar(self.des, self.k)
        if ajustar:
            self.vista.ajustar()
        self.lb_status.setText(self._resumo())

    def _resumo(self) -> str:
        ls = self.des.lista
        return (f"{len(self.des.folhas)} folha(s) · {len(ls.itens)} item(ns) na lista de corte · "
                f"{ls.massa_total:.1f} kg").replace(".", ",")

    def _trocou_folha(self, k):
        if self.des is None or k < 0:
            return
        self.k = k
        self.cena.montar(self.des, k)
        self.vista.ajustar()

    def mostrar_folha(self, k: int):
        self.abas.setCurrentIndex(k)

    # ---- edição com desfazer -----------------------------------------------------------------------------------
    def _aplicar(self, est: dict):
        self.m.detalhamento = E.copia(est)
        self.regenerar()
        self.mudou.emit()

    def editar(self, texto: str, func):
        """func(cópia do estado) altera a cópia; vira um comando desfazível."""
        antes = E.copia(self.estado)
        depois = E.copia(antes)
        func(depois)
        if depois != antes:
            self.pilha.push(_Comando(self, antes, depois, texto))

    def desfazer(self):
        self.pilha.undo()

    def refazer(self):
        self.pilha.redo()

    def selecionados(self) -> list:
        try:
            return [it for it in self.cena.selectedItems() if hasattr(it, "g")]
        except RuntimeError:
            return []

    # ---- avisos da cena (itens.ItemGrupo) ----------------------------------------------------------------------
    def soltou(self, it):
        from interface.detalhe import acoes
        acoes.soltou(self, it)

    def duplo(self, it):
        from interface.detalhe import acoes
        acoes.duplo(self, it)

    def _tecla(self, k):
        from interface.detalhe import acoes
        if k == -1:
            self.desfazer()
        elif k == -2:
            self.refazer()
        elif k in (Qt.Key_Delete, Qt.Key_Backspace):
            acoes.ocultar(self, self.selecionados())
        elif k == Qt.Key_Escape and self.ferramentas is not None:
            self.ferramentas.ativar(None)

    def _clique_ferramenta(self, p):
        if self.ferramentas is not None:
            self.ferramentas.clique(p)

    def texto(self, titulo: str, rotulo: str, atual: str = "") -> str | None:
        if self.pedir_texto is not None:
            return self.pedir_texto(titulo, rotulo, atual)
        from PySide6.QtWidgets import QInputDialog
        t, ok = QInputDialog.getMultiLineText(self, titulo, rotulo, atual)
        return t if ok else None
