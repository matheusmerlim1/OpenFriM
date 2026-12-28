"""Editor das folhas do detalhamento (área central da aba 9 Detalhamento), como o ambiente de desenho do SOLIDWORKS:
à esquerda a árvore (Folhas → Vistas → anotações, interface/detalhe/arvore), no meio a folha numa QGraphicsView
(zoom, pan, seleção, arrastar, menu do clique direito) e embaixo as abas das folhas ("+" = nova folha; arrastar a
aba reordena; clique direito: renomear, duplicar, apagar, propriedades). Edições com desfazer/refazer (QUndoStack).

Toda edição troca o ESTADO de edição do modelo (m.detalhamento, nucleo/detalhe/estado) por uma cópia alterada —
o comando guarda o antes e o depois — e a folha é refeita (nucleo/detalhe/folha.gerar, com as vistas e a lista
guardadas enquanto o modelo não muda). O que se edita aqui fica salvo junto do projeto."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QUndoCommand, QUndoStack
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSplitter, QTabBar, QVBoxLayout, QWidget

from interface.detalhe.cena import CenaFolha
from interface.detalhe.vista_folha import VistaFolha
from nucleo import idioma as I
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
        from interface.detalhe.arvore import Arvore
        self.cena = CenaFolha(self)
        self.cena.ouvinte = self
        self.cena.selectionChanged.connect(self._selecao_cena)
        self.vista = VistaFolha(self.cena)
        self.vista.clicou.connect(self._clique_ferramenta)
        self.vista.tecla.connect(self._tecla)
        self.vista.menu.connect(self._menu)
        self.arvore = Arvore(self)
        self.divisor = QSplitter(Qt.Horizontal)
        self.divisor.addWidget(self.arvore)
        self.divisor.addWidget(self.vista)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([220, 900])
        v.addWidget(self.divisor, 1)
        baixo = QHBoxLayout()
        baixo.setContentsMargins(0, 0, 0, 0)
        self.abas = QTabBar()
        self.abas.setExpanding(False)
        self.abas.setMovable(True)
        self.abas.setShape(QTabBar.RoundedSouth)
        self.abas.setContextMenuPolicy(Qt.CustomContextMenu)
        self.abas.currentChanged.connect(self._trocou_folha)
        self.abas.tabMoved.connect(self._moveu_aba)
        self.abas.customContextMenuRequested.connect(self._menu_aba)
        baixo.addWidget(self.abas)
        self.lb_status = QLabel("")
        baixo.addWidget(self.lb_status, 1)
        v.addLayout(baixo)
        self.pedir_form = None           # (título, {chave: valor}) → dict | None; os testes trocam (dialogos)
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
        self.k = max(0, min(self.k, n - 1))
        self.abas.blockSignals(True)
        while self.abas.count():
            self.abas.removeTab(0)
        for fo in self.des.folhas:
            self.abas.addTab(fo.nome if fo.tipo != "lista" else f"{fo.nome} ({I.t('lista')})")
        self.abas.addTab("+")
        self.abas.setTabToolTip(n, I.t("Nova folha"))
        self.abas.setCurrentIndex(self.k)
        self.abas.blockSignals(False)
        self.cena.montar(self.des, self.k)
        if ajustar:
            self.vista.ajustar()
        self.arvore.atualizar()
        self.lb_status.setText(self._resumo())

    def _resumo(self) -> str:
        ls = self.des.lista
        return I.t("{} folha(s) · {} item(ns) na lista de corte · {} kg").format(
            len(self.des.folhas), len(ls.itens), f"{ls.massa_total:.1f}".replace(".", I.decimal()))

    def _trocou_folha(self, k):
        if self.des is None or k < 0:
            return
        if k >= len(self.des.folhas):                    # aba "+": nova folha em branco
            from interface.detalhe import acoes_folhas as AF
            self.abas.blockSignals(True)
            self.abas.setCurrentIndex(self.k)
            self.abas.blockSignals(False)
            AF.nova_folha(self, "branca", self.des.folhas[self.k].formato)
            return
        self.k = k
        self.cena.montar(self.des, k)
        self.vista.ajustar()
        self.arvore.atualizar()

    def mostrar_folha(self, k: int):
        self.abas.setCurrentIndex(k)

    def mostrar_id(self, fid: str):
        for k, fo in enumerate(self.des.folhas if self.des else ()):
            if fo.id == str(fid):
                self.mostrar_folha(k)
                return

    def _moveu_aba(self, de, para):
        """Arrastou a aba: nova ordem das folhas (as de continuação da lista seguem a folha de conjunto)."""
        from interface.detalhe import acoes_folhas as AF
        n = len(self.des.folhas)
        if de >= n or para >= n:
            self.regenerar()
            return
        ids = [f.id for f in self.des.folhas]
        ids.insert(para, ids.pop(de))
        atual = self.des.folhas[de].id
        AF.reordenar_folhas(self, [i for i in ids if ".L" not in i])
        self.mostrar_id(atual)

    def _menu_aba(self, p):
        k = self.abas.tabAt(p)
        if self.des is None or k < 0 or k >= len(self.des.folhas):
            return
        from interface.detalhe import menus
        menus.menu_folha(self, k, self.abas.mapToGlobal(p))

    def _menu(self, glob, p):
        from interface.detalhe import menus
        menus.menu_cena(self, glob, p)

    def _selecao_cena(self):
        sel = self.selecionados()
        self.arvore.marcar(sel)
        self.selecao.emit(sel)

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
