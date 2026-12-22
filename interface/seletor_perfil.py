"""Seletor de perfil em 3 níveis (pedido de 18/dez: "faz aquela separação de perfil igual tem no outro de escolher se
é tubo, cantoneira, aí sim coloca as subcategorias").

[nível 1 ▾] › [nível 2 ▾] › [tamanho ▾ editável] (+ Buscar opcional). Os grupos são {nível 1: {nível 2: [nomes]}}:
- Treliça, Torre, Combinar em treliça: Tipo (Tubo redondo, Cantoneira, U…) › Norma/família › tamanho
  (grupos_por_tipo: catálogo + perfis PARAMÉTRICOS da treliça + as seções que já estão no modelo, ex. importadas do
  SOLIDWORKS), tamanhos em ordem crescente;
- Membro estrutural: Norma › Tipo › tamanho (interface.esboco.painel_membro.grupos_perfis), como antes.
Mesma interface de um QLineEdit para quem usa: text(), setText() (posiciona os 3 combos no nome dado) e o sinal
textChanged (uma vez por troca). Nome que não está em nenhuma lista (ex. paramétrico digitado) é aceito como está.
Ao lado do tamanho, o botão com ícone de caixa abre "Escolher perfil pelas cotas" (interface.escolher_perfil_ui):
tabela dos tamanhos + desenho cotado; o OK põe o perfil aqui (mesmo sinal textChanged da escolha no combo)."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QFormLayout, QGridLayout, QHBoxLayout, QWidget

from interface import seletor_grupos as G


class SeletorPerfil(QWidget):
    """Seletor nível 1 › nível 2 › tamanho. `forma`: "grade" (2 linhas, para o painel das ferramentas) ou "form"
    (linhas rotuladas Buscar/nível 1/nível 2/Tamanho, com `extra` ao lado do tamanho — Membro estrutural)."""
    textChanged = Signal(str)

    def __init__(self, grupos: dict | None = None, valor: str = "", rotulos=("Tipo", "Norma / família"),
                 busca: bool = False, forma: str = "grade", extra: QWidget | None = None, parent=None):
        super().__init__(parent)
        self.rotulos = tuple(rotulos)
        self.grupos: dict = {}
        self._onde: dict = {}
        self._ultimo = None
        self.cb_grupo, self.cb_sub, self.cb_perfil = QComboBox(), QComboBox(), QComboBox()
        self.cb_grupo.setToolTip(f"{self.rotulos[0]} do perfil")
        self.cb_sub.setToolTip(f"{self.rotulos[1]}: filtra a lista de tamanhos")
        for cb in (self.cb_grupo, self.cb_sub, self.cb_perfil):
            cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(6)
            cb.setMaxVisibleItems(25)
            cb.view().setMinimumWidth(240)
        self.cb_perfil.setEditable(True)                        # dá para digitar o nome direto
        self.cb_perfil.setInsertPolicy(QComboBox.NoInsert)
        self.cb_perfil.setToolTip("Tamanho: escolha na lista ou digite o nome")
        from interface.escolher_perfil_ui import botao_escolher
        self.bt_escolher = botao_escolher(self.abrir_escolha)
        self.busca = None
        if busca:
            from interface.busca_perfil import BuscaPerfil
            self.busca = BuscaPerfil(self)
        if forma == "form":
            f = QFormLayout(self)
            f.setContentsMargins(0, 0, 0, 0)
            if self.busca is not None:
                f.addRow("Buscar", self.busca)
            f.addRow(self.rotulos[0], self.cb_grupo)
            f.addRow(self.rotulos[1], self.cb_sub)
            ht = QHBoxLayout()
            ht.addWidget(self.cb_perfil, 1)
            ht.addWidget(self.bt_escolher)
            if extra is not None:
                ht.addWidget(extra)
            f.addRow("Tamanho", ht)
        else:
            g = QGridLayout(self)
            g.setContentsMargins(0, 0, 0, 0)
            g.setSpacing(3)
            col = 0
            if self.busca is not None:
                g.addWidget(self.busca, 0, 0, 1, 2)
                col = 1
            g.addWidget(self.cb_grupo, col, 0)
            g.addWidget(self.cb_sub, col, 1)
            ht = QHBoxLayout()
            ht.setSpacing(2)
            ht.addWidget(self.cb_perfil, 1)
            ht.addWidget(self.bt_escolher)
            g.addLayout(ht, col + 1, 0, 1, 2)
            g.setColumnStretch(0, 1)
            g.setColumnStretch(1, 1)
        self.cb_grupo.currentTextChanged.connect(self._grupo_mudou)
        self.cb_sub.currentTextChanged.connect(self._sub_mudou)
        self.cb_perfil.currentTextChanged.connect(lambda _: self._emitir())
        if grupos is not None:
            self.carregar(grupos, valor)

    # ---- dados
    def carregar(self, grupos: dict, valor: str | None = None):
        """Troca os grupos ({nível 1: {nível 2: [nomes]}}) e posiciona no valor (ou no atual)."""
        valor = self.text() if valor is None else valor
        self.grupos = grupos
        self._onde = G.indice(grupos)
        self.cb_grupo.blockSignals(True)
        self.cb_grupo.clear()
        self.cb_grupo.addItems(list(grupos))
        self.cb_grupo.blockSignals(False)
        self.setText(valor)

    def abrir_escolha(self, exec_: bool = True):
        """Caixa Escolher perfil pelas cotas; OK → setText (dispara a mesma prévia do combo). exec_=False: o diálogo
        aberto (testes; aplicar com aplicar_escolha)."""
        from interface.escolher_perfil_ui import escolher
        dlg = escolher(self, self.grupos, self.text(), rotulos=self.rotulos, exec_=False)
        if not exec_:
            return dlg
        if dlg.exec():
            self.aplicar_escolha(dlg)
        return dlg.escolhido

    def aplicar_escolha(self, dlg):
        if dlg.escolhido:
            self.setText(dlg.escolhido)

    # ---- mesma interface de um QLineEdit
    def text(self) -> str:
        return self.cb_perfil.currentText().strip()

    def setText(self, nome: str):
        """Posiciona nível 1 › nível 2 › tamanho no nome dado (nome fora das listas: só o texto)."""
        nome = str(nome or "").strip()
        pos = G.localizar(self._onde, nome)
        if pos is not None:
            g, s, nome = pos
            self._posicionar(g, s)
        elif self.cb_perfil.count() == 0 and self.cb_grupo.count():
            self._posicionar(self.cb_grupo.currentText(), None)
        self.cb_perfil.blockSignals(True)
        self.cb_perfil.setCurrentText(nome)
        self.cb_perfil.blockSignals(False)
        self._emitir()

    definir_perfil = setText                                     # BuscaPerfil chama pm.definir_perfil(nome)

    def isEditable(self) -> bool:
        return True

    def findText(self, nome: str) -> int:
        """Índice do nome na lista inteira (todos os grupos); −1 se não está em nenhuma."""
        todos = [n for subs in self.grupos.values() for ns in subs.values() for n in ns]
        return todos.index(nome) if nome in todos else -1

    def perfis_da_lista(self) -> list[str]:
        return [self.cb_perfil.itemText(i) for i in range(self.cb_perfil.count())]

    # ---- internos
    def _posicionar(self, g: str, s: str | None):
        for cb in (self.cb_grupo, self.cb_sub, self.cb_perfil):
            cb.blockSignals(True)
        try:
            self.cb_grupo.setCurrentText(g)
            subs = list(self.grupos.get(g, {}))
            if [self.cb_sub.itemText(i) for i in range(self.cb_sub.count())] != subs:
                self.cb_sub.clear()
                self.cb_sub.addItems(subs)
            if s is not None:
                self.cb_sub.setCurrentText(s)
            nomes = self.grupos.get(g, {}).get(self.cb_sub.currentText(), [])
            atual = self.cb_perfil.currentText()
            if self.perfis_da_lista() != nomes:
                self.cb_perfil.clear()
                self.cb_perfil.addItems(nomes)
                self.cb_perfil.setCurrentText(atual)
        finally:
            for cb in (self.cb_grupo, self.cb_sub, self.cb_perfil):
                cb.blockSignals(False)

    def _grupo_mudou(self, g: str):
        """Trocou o nível 1: mantém o tamanho se ele está no grupo novo, senão o 1º da 1ª subcategoria."""
        atual = self.text()
        pos = self._onde.get("nome", {}).get(atual)
        sub = next((s for s, ns in self.grupos.get(g, {}).items() if atual in ns), None) if pos else None
        self._posicionar(g, sub)
        if sub is None and self.cb_perfil.count():
            self._primeiro()
        self._emitir()

    def _sub_mudou(self, s: str):
        atual = self.text()
        self._posicionar(self.cb_grupo.currentText(), s)
        if atual not in self.perfis_da_lista() and self.cb_perfil.count():
            self._primeiro()
        self._emitir()

    def _primeiro(self):
        self.cb_perfil.blockSignals(True)
        self.cb_perfil.setCurrentIndex(0)
        self.cb_perfil.setCurrentText(self.cb_perfil.itemText(0))
        self.cb_perfil.blockSignals(False)

    def _emitir(self):
        txt = self.text()
        self.cb_perfil.setToolTip(txt or "Tamanho: escolha na lista ou digite o nome")
        if txt != self._ultimo:
            self._ultimo = txt
            self.textChanged.emit(txt)
