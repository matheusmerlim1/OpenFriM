"""PropertyManager genérico das ferramentas de soldagem (Tampa, Reforço, Cordão de solda, Corte extrudado, Furo,
Chanfro, Aparar/Estender): título com ✓/✗, ajuda, o que foi selecionado na vista e os campos da ferramenta."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QCompleter, QFormLayout, QGroupBox, QLabel, QLineEdit,
                               QVBoxLayout, QWidget)

from interface.esboco.paineis import _cabecalho, botao_recarregar, _spin, estreitar
from interface.seletor_perfil import SeletorPerfil
from interface.tema import ajuda as ajuda_tema


class _Rotulo(QLabel):
    """Rótulo que quebra linha e cresce na altura: no QFormLayout o rótulo de 2 linhas ao lado de um campo numérico
    ficava com a altura de 1 linha e a 2ª saía cortada ("Largura no fim (0 = igual)", 17/dez)."""

    def __init__(self, txt: str):
        super().__init__(txt)
        self.setWordWrap(True)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        h = self.heightForWidth(self.width())
        if h > 0 and h != self.minimumHeight():
            self.setMinimumHeight(h)


class PainelFerramenta(QWidget):
    ok = Signal()
    cancelar = Signal()
    recarregar = Signal()            # Recarregar (Ctrl+B): aplica sem fechar
    mudou = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        h, self.lb_titulo = _cabecalho("Ferramenta", self.ok, self.cancelar)
        self.bt_recarregar = botao_recarregar(h, self.recarregar)
        v.addLayout(h)
        self.lb_ajuda = QLabel("")
        self.lb_ajuda.setWordWrap(True)
        ajuda_tema(self.lb_ajuda)
        v.addWidget(self.lb_ajuda)
        g = QGroupBox("Selecionado")
        gv = QVBoxLayout(g)
        self.lb_sel = QLabel("—")
        self.lb_sel.setWordWrap(True)
        gv.addWidget(self.lb_sel)
        v.addWidget(g)
        self.grupo = QGroupBox("Parâmetros")
        self.form = QFormLayout(self.grupo)
        self.form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        v.addWidget(self.grupo)
        v.addStretch(1)
        self._v, self._extra = v, None
        self.campos: dict = {}
        self.apelidos: dict = {}         # (campo, valor antigo) → [(campo, valor)] — ver definir

    def usar_extra(self, w, apos: str | None = None):
        """Grupos próprios de uma ferramenta (ex.: Aparar/Estender de perfil) abaixo dos parâmetros — ou, com `apos`
        (chave de um campo), dentro dos parâmetros logo depois desse campo (ex.: tabela dos pendurais da Mão
        francesa); o próximo carregar() os tira e esconde."""
        ant = self._extra
        if ant is not None and ant is not w:
            self._tirar_do_form(ant)
            ant.hide()
        if w is not None:
            ref = self.campos.get(apos) if apos else None
            if ref is not None:
                if self.form.indexOf(w) < 0:
                    self._v.removeWidget(w)
                    self.form.insertRow(self.form.getWidgetPosition(ref)[0] + 1, w)
            elif self._v.indexOf(w) < 0:
                self._tirar_do_form(w)
                self._v.insertWidget(self._v.count() - 1, w)
        self._extra = w
        if w is not None:
            w.show()

    def _tirar_do_form(self, w):
        """Tira o grupo extra das linhas dos parâmetros sem apagá-lo (carregar() apaga as linhas)."""
        if self.form.indexOf(w) >= 0:
            self.form.takeRow(w)
            w.setParent(self)

    def carregar(self, titulo: str, ajuda: str, campos: list[tuple], sel: str = "—"):
        """campos = [(chave, rótulo, "num", valor, (mín, máx, sufixo, casas)) | (chave, rótulo, "opcao", valor,
        {dado: texto}) | (chave, rótulo, "perfil", nome, [nomes sugeridos]) — perfil: lista editável (digita o nome)
        | (chave, rótulo, "secao", nome, {tipo: {norma: [nomes]}}) — seção: Tipo › Norma › tamanho (SeletorPerfil)
        | (chave, rótulo, "texto", valor, dica) | (chave, rótulo, "marcar", valor, dado_ligado) — caixa de marcar:
        valores() devolve dado_ligado marcada e "" desmarcada (21/dez)]."""
        self.usar_extra(None)
        self.lb_titulo.setText(titulo)
        self.lb_ajuda.setText(ajuda)
        self.lb_sel.setText(sel)
        while self.form.rowCount():
            self.form.removeRow(0)
        self.campos = {}
        for chave, rotulo, tipo, valor, extra in campos:
            if tipo == "num":
                mn, mx, suf, dec = extra
                w = _spin(mn, mx, suf, dec, float(valor))
                w.valueChanged.connect(lambda _: self.mudou.emit())
            elif tipo == "texto":
                w = QLineEdit(str(valor))
                w.setPlaceholderText(str(extra or ""))
                w.setToolTip(str(extra or ""))
                w.textChanged.connect(lambda _: self.mudou.emit())
            elif tipo == "marcar":                              # caixa de marcar (21/dez); 25/dez: com o texto
                w = QCheckBox(rotulo)                           # próprio — clicar no texto marca (alvo maior)
                w.dado = extra
                w.setChecked(valor == extra or valor is True)
                w.toggled.connect(lambda _: self.mudou.emit())
            elif tipo == "secao":                               # Tipo › Norma/família › tamanho (18/dez)
                w = SeletorPerfil(extra, str(valor))
                for cb in (w.cb_grupo, w.cb_sub, w.cb_perfil):
                    estreitar(cb)
                w.textChanged.connect(lambda _: self.mudou.emit())
            elif tipo == "perfil":
                w = QComboBox()
                w.setEditable(True)
                w.addItems(list(extra))
                w.setInsertPolicy(QComboBox.NoInsert)
                cp = w.completer()                             # digitar um trecho filtra a lista (17/dez)
                cp.setFilterMode(Qt.MatchContains)
                cp.setCaseSensitivity(Qt.CaseInsensitive)
                cp.setCompletionMode(QCompleter.PopupCompletion)
                w.setCurrentText(str(valor))
                w.currentTextChanged.connect(lambda _: self.mudou.emit())
            else:
                w = QComboBox()
                for dado, txt in extra.items():
                    w.addItem(txt, dado)
                w.setCurrentIndex(max(0, w.findData(valor)))
                w.currentIndexChanged.connect(lambda _: self.mudou.emit())
            if isinstance(w, QComboBox):                       # lista não alarga o painel (texto cortado, 15/dez)
                estreitar(w)
            if isinstance(w, QCheckBox):
                self.form.addRow(w)                             # linha inteira: a caixa e o texto clicável
            else:
                self.form.addRow(_Rotulo(rotulo), w)
            self.campos[chave] = w
        self.grupo.setVisible(bool(campos))
        from interface.dica_campos import instalar
        instalar(self.grupo)                                    # balão animado nos rótulos (22/dez)

    def definir_sel(self, txt: str):
        self.lb_sel.setText(txt)

    def valores(self) -> dict:
        return {k: ((w.dado if w.isChecked() else "") if isinstance(w, QCheckBox) else
                    w.text().strip() if isinstance(w, (QLineEdit, SeletorPerfil)) else
                    w.value() if hasattr(w, "value") else
                    w.currentText().strip() if w.isEditable() else w.currentData()) for k, w in self.campos.items()}

    def definir(self, chave: str, valor):
        """Põe o valor no campo. Valor antigo que virou outro campo (self.apelidos[(chave, valor)] = [(campo, v)],
        ex.: direção "comp" → modo "comp", 23/dez) vai para os campos novos; (chave, "*") = o que acompanha
        qualquer outro valor (ex.: direção "X" volta o modo para "eixo"). Sem o apelido, "comp" caía calado na 1ª
        opção (Gravidade) e a carga saía com outra direção/valor."""
        ap = getattr(self, "apelidos", {}) if isinstance(valor, str) else {}
        if (chave, valor) in ap:
            for k, v in ap[(chave, valor)]:
                self.definir(k, v)
            return
        for k, v in ap.get((chave, "*"), ()):
            if k in self.campos:
                self.definir(k, v)
        w = self.campos[chave]
        if isinstance(w, QCheckBox):
            w.setChecked(valor == w.dado or valor is True)
        elif isinstance(w, (QLineEdit, SeletorPerfil)):
            w.setText(str(valor))
        elif hasattr(w, "setValue"):
            w.setValue(float(valor))
        elif w.isEditable():
            w.setCurrentText(str(valor))
        else:
            w.setCurrentIndex(max(0, w.findData(valor)))      # sem a opção: a 1ª (as features antigas contam com isso)
