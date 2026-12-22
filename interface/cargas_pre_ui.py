"""Janela Cargas pré-estabelecidas (pedido de 22/dez, aba Concreto — vale também para modelo de aço): árvore de
categorias com busca (nucleo/cargas_pre), cartão do item (valor, unidade, norma e item ou "valor típico — ajustar"),
valor/espessura editáveis, vento simplificado da NBR 6123, padrão sugerido (DEAD/LIVE/WIND), alvo (barras com
largura de influência, nós, áreas) e Aplicar. Favoritos e "Meus itens" ficam na configuração do usuário.

Animações (interface/cargas_pre_anim): árvore abre/fecha animada, filtro e cartão em fade, aviso ao aplicar.
Balão animado nos rótulos (interface/dica_campos + interface/dicas_campos_cargas_pre). Contas e gravação:
interface/cargas_pre_acoes.py (parte desta janela) e nucleo/cargas_pre_calc.py."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QFormLayout, QFrame, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QPushButton, QScrollArea, QSplitter, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from interface import cargas_pre_anim as A
from interface.cargas_pre_acoes import AcoesCargasPre
from interface.esboco.paineis import _spin, estreitar
from interface.esboco.painel_ferramenta import _Rotulo
from nucleo import cargas_pre as CP
from nucleo import cargas_pre_calc as C
from nucleo import idioma as I

TITULO = "Cargas pré-estabelecidas"
FAVORITOS = "★ Favoritos"
PAPEL = Qt.UserRole
ESCOLHER = {"vista": "Clicando na vista", "numeros": "Pelos números"}


def _t(s: str) -> str:
    return I.t(s)


class DialogoCargasPre(AcoesCargasPre, QDialog):
    """Biblioteca de cargas padrão: escolher, ajustar e aplicar (janela não modal)."""

    def __init__(self, j=None, cfg=None):
        super().__init__(j if isinstance(j, QWidget) else None)
        from interface.dicas_campos_cargas_pre import registrar
        registrar()
        self.j, self.cfg = j, (cfg if cfg is not None else getattr(j, "cfg", None))
        self.setWindowTitle(TITULO)
        self.setModal(False)
        self.resize(880, 640)
        self._pendente = None                          # (padrão, tipo, criado?) esperando o ✓ do painel Cargas
        self._ligado_pcc = False
        raiz = QHBoxLayout(self)
        self.split = QSplitter(Qt.Horizontal)
        raiz.addWidget(self.split)
        self.split.addWidget(self._montar_arvore())
        self.split.addWidget(self._montar_direita())
        self.split.setSizes([360, 520])
        self.preencher_arvore()
        from interface.dica_campos import instalar
        instalar(self)
        self.selecionar(CP.CATALOGO[0].id)

    # ---- montagem ----------------------------------------------------------------------------------------------
    def _montar_arvore(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        f = QFormLayout()
        self.ed_busca = QLineEdit()
        self.ed_busca.setPlaceholderText(_t("concreto, escada, N-0279, telha…"))
        self.ed_busca.setClearButtonEnabled(True)
        self.ed_busca.textChanged.connect(lambda *_: self.preencher_arvore(animar=True))
        f.addRow(_Rotulo("Buscar"), self.ed_busca)
        v.addLayout(f)
        self.arvore = QTreeWidget()
        self.arvore.setHeaderHidden(True)
        self.arvore.setAnimated(A.ligadas(self.cfg))             # abrir/fechar categoria animado
        self.arvore.setTextElideMode(Qt.ElideNone)             # nome inteiro: rola de lado em vez de cortar com …
        self.arvore.header().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.arvore.header().setStretchLastSection(False)
        self.arvore.currentItemChanged.connect(lambda it, _ant: self._escolhido(it))
        v.addWidget(self.arvore, 1)
        self.lb_total = QLabel("")
        self.lb_total.setWordWrap(True)
        v.addWidget(self.lb_total)
        return w

    def _montar_direita(self) -> QWidget:
        conteudo = QWidget()
        v = QVBoxLayout(conteudo)
        self.cartao = QFrame()
        self.cartao.setObjectName("cartao")
        self.cartao.setStyleSheet("QFrame#cartao { border: 1px solid palette(mid); border-radius: 6px; "
                                  "background: palette(base); }")
        cv = QVBoxLayout(self.cartao)
        self.lb_titulo, self.lb_valor, self.lb_fonte, self.lb_tipico, self.lb_nota = (_Rotulo("") for _ in range(5))
        self.lb_titulo.setStyleSheet("font-weight: 700; font-size: 11pt;")
        self.lb_valor.setStyleSheet("font-weight: 600;")
        self.lb_tipico.setStyleSheet("color: #ef6c00; font-weight: 600;")
        for lb in (self.lb_titulo, self.lb_valor, self.lb_fonte, self.lb_tipico, self.lb_nota):
            lb.setTextInteractionFlags(Qt.TextSelectableByMouse)
            cv.addWidget(lb)
        v.addWidget(self.cartao)
        v.addWidget(self._montar_vento())
        v.addWidget(self._montar_form())
        self.lb_memo = _Rotulo("")
        self.lb_memo.setStyleSheet("font-weight: 600;")
        v.addWidget(self.lb_memo)
        v.addLayout(self._montar_botoes())
        v.addStretch(1)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)        # rótulos quebram linha em vez de rolar
        sc.setWidget(conteudo)
        return sc

    def _linha(self, form, rotulo: str, w):
        form.addRow(_Rotulo(rotulo), w)
        if isinstance(w, QComboBox):
            estreitar(w)
            w.currentIndexChanged.connect(lambda *_: self.atualizar())
        elif isinstance(w, QLineEdit):
            w.textChanged.connect(lambda *_: self.atualizar())
        elif hasattr(w, "valueChanged"):
            w.valueChanged.connect(lambda *_: self.atualizar())
        return w

    def _montar_vento(self) -> QGroupBox:
        from nucleo import vento_nbr6123 as V
        self.gr_vento = QGroupBox(_t("Vento — NBR 6123 (simplificado)"))
        f = QFormLayout(self.gr_vento)
        f.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.sp_v0 = self._linha(f, "Velocidade básica V0", _spin(0, 100, " m/s", 1, 35.0))
        self.sp_s1 = self._linha(f, "Fator topográfico S1", _spin(0, 3, "", 2, 1.0))
        self.cb_s3 = self._linha(f, "Fator estatístico S3", QComboBox())
        for rot, val in V.S3_GRUPOS.items():
            self.cb_s3.addItem(rot, val)
        self.cb_s3.setCurrentIndex(1)
        self.cb_cat = self._linha(f, "Categoria de rugosidade", QComboBox())
        for k, rot in V.CATEGORIAS.items():
            self.cb_cat.addItem(rot, k)
        self.cb_cat.setCurrentIndex(1)
        self.cb_classe = self._linha(f, "Classe da edificação", QComboBox())
        for k, rot in V.CLASSES.items():
            self.cb_classe.addItem(rot, k)
        self.cb_classe.setCurrentIndex(1)
        self.sp_z = self._linha(f, "Altura z acima do terreno", _spin(0, 500, " m", 2, 10.0))
        self.sp_cp = self._linha(f, "Coeficiente Cp / Ca", _spin(-5, 5, "", 2, 1.0))
        return self.gr_vento

    def _montar_form(self) -> QGroupBox:
        from nucleo import carga_clique as CC
        g = QGroupBox(_t("Aplicação"))
        f = self.form = QFormLayout(g)
        f.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.sp_valor = self._linha(f, "Valor", _spin(-1e5, 1e5, " kN/m²", 3, 0.0))
        self.sp_esp = self._linha(f, "Espessura da camada", _spin(0, 10, " m", 3, 0.05))
        self.cb_alvo = self._linha(f, "Aplicar em", QComboBox())
        for k, rot in C.ALVOS.items():
            self.cb_alvo.addItem(rot, k)
        self.cb_escolher = self._linha(f, "Escolher", QComboBox())
        for k, rot in ESCOLHER.items():
            self.cb_escolher.addItem(rot, k)
        self.ed_ids = self._linha(f, "Números", QLineEdit())
        self.ed_ids.setPlaceholderText(_t("ex.: 1, 4, 7-10"))
        self.sp_larg = self._linha(f, "Largura de influência", _spin(0, 1e3, " m", 3, 1.0))
        self.sp_area = self._linha(f, "Área de influência", _spin(0, 1e5, " m²", 3, 1.0))
        self.sp_comp = self._linha(f, "Comprimento de influência", _spin(0, 1e4, " m", 3, 1.0))
        self.cb_padrao = QComboBox()
        self.cb_padrao.setEditable(True)
        self._linha(f, "Padrão de carga", self.cb_padrao)
        self.cb_padrao.currentTextChanged.connect(lambda *_: self.atualizar())
        self.cb_dir = self._linha(f, "Direção", QComboBox())
        for k, rot in CC.DIRECOES.items():
            self.cb_dir.addItem(rot, k)
        return g

    def _montar_botoes(self) -> QVBoxLayout:
        v, h, h2 = QVBoxLayout(), QHBoxLayout(), QHBoxLayout()           # 2 linhas: cabe sem rolar de lado
        self.bt_fav = QPushButton(_t("★ Favorito"))
        self.bt_fav.setCheckable(True)
        self.bt_fav.setToolTip(_t("Marca o item para aparecer no topo da árvore (fica na sua configuração)"))
        self.bt_fav.clicked.connect(lambda *_: self.alternar_favorito())
        self.bt_salvar = QPushButton(_t("Salvar em Meus itens"))
        self.bt_salvar.setToolTip(_t("Guarda o valor atual como um item seu (vale em todos os modelos)"))
        self.bt_salvar.clicked.connect(lambda *_: self.salvar_meu())
        self.bt_remover = QPushButton(_t("Remover"))
        self.bt_remover.setToolTip(_t("Tira o item de Meus itens"))
        self.bt_remover.clicked.connect(lambda *_: self.remover_meu())
        self.bt_aplicar = QPushButton(_t("Aplicar"))
        self.bt_aplicar.setDefault(True)
        self.bt_aplicar.setToolTip(_t("Aplica a carga no alvo escolhido (Ctrl+Z desfaz)"))
        self.bt_aplicar.clicked.connect(lambda *_: self.aplicar())
        self.bt_fechar = QPushButton(_t("Fechar"))
        self.bt_fechar.clicked.connect(self.close)
        for b in (self.bt_fav, self.bt_salvar, self.bt_remover):
            h.addWidget(b)
        h.addStretch(1)
        h2.addStretch(1)
        h2.addWidget(self.bt_aplicar)
        h2.addWidget(self.bt_fechar)
        v.addLayout(h)
        v.addLayout(h2)
        return v

    # ---- árvore ------------------------------------------------------------------------------------------------
    def todos(self) -> list:
        return [*CP.CATALOGO, *self.meus()]

    def preencher_arvore(self, animar: bool = False):
        atual = self.item_atual()
        texto = self.ed_busca.text()
        itens = CP.buscar(texto, self.todos())
        self.arvore.blockSignals(True)
        self.arvore.clear()
        favs = [i for i in itens if i.id in self.favoritos()]
        if favs:
            top = QTreeWidgetItem([_t(FAVORITOS)])
            self.arvore.addTopLevelItem(top)
            for i in favs:
                top.addChild(self._folha(i))
            top.setExpanded(True)
        for cat, subs in CP.arvore(itens).items():
            top = QTreeWidgetItem([_t(cat)])
            self.arvore.addTopLevelItem(top)
            for sub, lista in subs.items():
                s = QTreeWidgetItem([_t(sub)])
                top.addChild(s)
                for i in lista:
                    s.addChild(self._folha(i))
                s.setExpanded(bool(texto.strip()))
            top.setExpanded(bool(texto.strip()))
        self.arvore.blockSignals(False)
        self.lb_total.setText(_t(f"{len(itens)} de {len(self.todos())} itens"))
        if atual is not None and not self.selecionar(atual.id, mostrar=False):
            self.arvore.setCurrentItem(None)
        if animar:
            A.aparecer(self.arvore, "filtro", self.cfg)

    def _folha(self, i: CP.ItemCarga) -> QTreeWidgetItem:
        it = QTreeWidgetItem([f"{_t(i.titulo)} — {C._f(i.valor)} {i.unidade}" if i.valor else _t(i.titulo)])
        it.setData(0, PAPEL, i.id)
        it.setToolTip(0, f"{_t(i.titulo)}\n{_t(i.fonte())}")
        return it

    def _folhas(self):
        pilha = [self.arvore.topLevelItem(k) for k in range(self.arvore.topLevelItemCount())]
        while pilha:
            it = pilha.pop(0)
            if it.data(0, PAPEL):
                yield it
            pilha.extend(it.child(k) for k in range(it.childCount()))

    def selecionar(self, item_id: str, mostrar: bool = True) -> bool:
        for it in self._folhas():
            if it.data(0, PAPEL) == item_id:
                p = it.parent()
                while p is not None:
                    p.setExpanded(True)
                    p = p.parent()
                if not mostrar:
                    self.arvore.blockSignals(True)
                self.arvore.setCurrentItem(it)
                self.arvore.blockSignals(False)
                return True
        return False

    def item_atual(self):
        it = getattr(self, "arvore", None) and self.arvore.currentItem()
        iid = it.data(0, PAPEL) if it else None
        return next((i for i in self.todos() if i.id == iid), None) if iid else None

    def _escolhido(self, it):
        i = self.item_atual()
        if i is None:
            return
        self._carregar_item(i)
        A.aparecer(self.cartao, "cartao", self.cfg)

    def _carregar_item(self, i: CP.ItemCarga):
        self.lb_titulo.setText(_t(i.titulo))
        self.lb_valor.setText(_t(f"Valor: {C._f(i.valor)} {i.unidade}") if i.id != CP.VENTO_ITEM.id else
                              _t("Valor: calculado pelo vento abaixo"))
        self.lb_fonte.setText(_t(f"Fonte: {CP.TIPICO if i.tipico else i.fonte()}"))
        self.lb_tipico.setVisible(i.tipico)
        self.lb_tipico.setText(_t("⚠ Valor típico — ajustar ao seu caso (sem fonte normativa no acervo)"))
        self.lb_nota.setText(_t(i.nota))
        self.lb_nota.setVisible(bool(i.nota))
        for w in (self.sp_valor, self.sp_esp, self.cb_alvo, self.cb_padrao, self.cb_dir):
            w.blockSignals(True)
        self.sp_valor.setSuffix(f" {i.unidade}")
        self.sp_valor.setValue(i.valor)
        if i.espessura:
            self.sp_esp.setValue(i.espessura)
        if i.unidade in ("kN/m", "kN") and self.cb_alvo.currentData() == "areas":
            self.cb_alvo.setCurrentIndex(self.cb_alvo.findData("barras" if i.unidade == "kN/m" else "nos"))
        self.cb_dir.setCurrentIndex(max(0, self.cb_dir.findData(i.direcao)))
        m = getattr(getattr(self.j, "proj", None), "sap", None)
        nomes = list(getattr(m, "padroes", {}) or {})
        sug = C.padrao_sugerido(m, i) if m is not None else i.padrao
        self.cb_padrao.clear()
        self.cb_padrao.addItems(list(dict.fromkeys([sug, *nomes])))
        self.cb_padrao.setCurrentText(sug)
        for w in (self.sp_valor, self.sp_esp, self.cb_alvo, self.cb_padrao, self.cb_dir):
            w.blockSignals(False)
        self.bt_fav.setChecked(i.id in self.favoritos())
        self.bt_remover.setVisible(i.categoria == CP.MEUS)
        self.atualizar()


def abrir(j):
    """Botão da faixa: abre (ou traz para a frente) a janela, guardada na janela principal."""
    d = getattr(j, "_dlg_cargas_pre", None)
    if d is None:
        d = j._dlg_cargas_pre = DialogoCargasPre(j)
    else:
        d.preencher_arvore()
    d.show()
    d.raise_()
    d.activateWindow()
    A.aparecer(d.cartao, "cartao", d.cfg)
    return d
