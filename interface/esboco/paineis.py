"""Painéis do esboço (PropertyManager): esboço e escolha do plano, e utilitários de layout."""
from __future__ import annotations
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QDoubleSpinBox, QGridLayout,
    QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QRadioButton, QToolButton,
    QVBoxLayout, QWidget)
from interface.esboco_dialogos import PainelMultiplo, PainelPropriedades, PainelRelacoes
from nucleo import esboco as S
from interface.esboco.constantes import ACOES, FERRAMENTAS
from interface.icones import icone
from interface.tema import ajuda as ajuda_tema


def _cabecalho(titulo: str, ok, cancelar) -> tuple[QHBoxLayout, QLabel]:
    h = QHBoxLayout()
    lb = QLabel(titulo)
    lb.setStyleSheet("font-size: 12pt; font-weight: 600;")
    h.addWidget(lb, 1)
    for nome, sinal, dica in (("ok", ok, "OK (Enter)"), ("cancelar", cancelar, "Cancelar (Esc)")):
        b = QToolButton()
        b.setIcon(icone(nome, 24))
        b.setToolTip(dica)
        b.clicked.connect(lambda *_, s=sinal, b=b: (confirmar_campos(b.parentWidget()), s.emit()))
        h.addWidget(b)
    return h, lb


def confirmar_campos(painel):
    """Confirma o número ainda sendo digitado nos campos do painel (25/dez): o ✓/Recarregar é QToolButton e o clique
    não tira o foco do campo — com setKeyboardTracking(False) o valor digitado ("5" na distribuída) só entrava no
    editingFinished, DEPOIS de o painel aplicar e fechar, e a carga saía com o valor anterior (1,0 kN/m)."""
    from PySide6.QtWidgets import QAbstractSpinBox
    if painel is None:
        return
    for w in painel.findChildren(QAbstractSpinBox):
        if w.isVisibleTo(painel) and w.isEnabled() and not w.isReadOnly():
            w.interpretText()


DICA_RECARREGAR = "Recarregar — aplica as alterações no modelo sem fechar (Ctrl+B)"
# aceso (houve alteração): fundo âmbar translúcido — legível no tema claro e no escuro; apagado: ícone cinza do Qt
ESTILO_RECARREGAR = ("QToolButton#recarregar { background: rgba(255, 179, 0, 0.30); "
                     "border: 1px solid rgba(255, 143, 0, 0.85); border-radius: 4px; padding: 2px; }")


def botao_recarregar(h: QHBoxLayout, sinal) -> QToolButton:
    """Botão Recarregar (como o Reconstruir do SOLIDWORKS) logo à esquerda do ✓ do cabeçalho de _cabecalho: apagado
    até haver alteração no painel; o clique emite sinal."""
    b = QToolButton()
    b.setObjectName("recarregar")
    b.setIcon(icone("recarregar", 24))
    b.setToolTip(DICA_RECARREGAR)
    acender_recarregar(b, False)
    b.clicked.connect(lambda *_: (confirmar_campos(b.parentWidget()), sinal.emit()))
    b.setText("Recarregar")                                 # só ícone na tela; título do balão animado
    b.setProperty("demo", "recarregar")                     # balão: campo muda, acende, aplica (interface.dica_cenas)
    from interface.dica_animada import instalar
    instalar(b)
    h.insertWidget(h.count() - 2, b)                        # antes do ✓ e do ✗
    return b


def acender_recarregar(b: QToolButton, aceso: bool):
    """Aceso: habilitado e realçado; apagado: o botão comum desabilitado do tema (o estilo próprio só quando aceso —
    no tema escuro o desabilitado com folha de estilo ficava com fundo branco)."""
    b.setEnabled(aceso)
    b.setStyleSheet(ESTILO_RECARREGAR if aceso else "")


def _spin(minimo=-1e7, maximo=1e7, sufixo=" mm", dec=1, valor=0.0):
    """Campo numérico enxuto; em mm aceita vírgula ou ponto decimal e unidade ("2,5m", "1250.5") — SpinComprimento
    (19/dez: no andaime só entravam mm inteiros pelo teclado com o ponto)."""
    if sufixo.strip() == "mm":
        from interface.spin_unidades import SpinComprimento
        s = SpinComprimento()
    else:
        s = QDoubleSpinBox()
    s.setRange(minimo, maximo)
    s.setDecimals(dec)
    s.setSuffix(sufixo)
    s.setValue(valor)
    s.setKeyboardTracking(False)
    s.setButtonSymbols(QDoubleSpinBox.NoButtons)            # campo enxuto (como o PropertyManager do SOLIDWORKS)
    s.setMinimumWidth(50)
    from PySide6.QtWidgets import QSizePolicy
    s.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)  # a largura vem do painel, não do maior valor possível
    return s


def _grupo(titulo, layout_cls=QGridLayout):
    g = QGroupBox(titulo)
    lay = layout_cls(g)
    lay.setContentsMargins(6, 4, 6, 4)
    lay.setSpacing(4)
    return g, lay


def combo(itens: dict, atual) -> QComboBox:
    """QComboBox com (texto, dado) de itens {dado: texto}, no dado atual (o 1º se não houver) — do Relatório e do
    Chumbador (eram duas cópias iguais)."""
    cb = QComboBox()
    for k, t in itens.items():
        cb.addItem(t, k)
    cb.setCurrentIndex(max(0, cb.findData(atual)))
    return cb


def estreitar(cb) -> None:
    """Lista que não alarga o painel pelo maior item (texto longo cortava à direita, 15/dez): largura mínima pequena,
    a lista aberta mais larga e o texto inteiro na dica."""
    cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    cb.setMinimumContentsLength(8)
    cb.view().setMinimumWidth(320)
    cb.currentTextChanged.connect(cb.setToolTip)


def rolagem(w: QWidget) -> QWidget:
    """Painel com rolagem: nunca empurra a altura mínima da janela nem invade o painel de baixo; as listas do painel
    não alargam ele além da largura visível (estreitar)."""
    from PySide6.QtWidgets import QFrame, QScrollArea
    for cb in w.findChildren(QComboBox):
        if cb.sizeAdjustPolicy() == QComboBox.AdjustToContentsOnFirstShow:
            estreitar(cb)
    sa = QScrollArea()
    sa.setWidget(w)
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    return sa


class PainelEsboco(QWidget):
    """PropertyManager do esboço (à esquerda, como no SOLIDWORKS) — compacto."""
    ok = Signal()
    cancelar = Signal()
    recarregar = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 2, 4, 4)
        v.setSpacing(4)
        h, self.lb_titulo = _cabecalho("Esboço", self.ok, self.cancelar)
        self.bt_recarregar = botao_recarregar(h, self.recarregar)
        v.addLayout(h)
        self.lb_ajuda = QLabel()
        self.lb_ajuda.setWordWrap(True)
        ajuda_tema(self.lb_ajuda, "font-size: 8pt;")
        v.addWidget(self.lb_ajuda)

        self.g_prop, gv = _grupo("Propriedades", QVBoxLayout)        # clicou numa entidade: Propriedades da linha
        self.prop = PainelPropriedades()
        gv.addWidget(self.prop)
        self.multi = PainelMultiplo()                                  # várias entidades / um ponto (como no SW)
        self.multi.hide()
        gv.addWidget(self.multi)
        self.g_prop.hide()
        v.addWidget(self.g_prop)

        g, gl = _grupo("Plano")
        self.cb_plano = QComboBox()
        self.cb_plano.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.cb_plano.setMinimumContentsLength(8)
        self.bt_novo_plano = QToolButton()
        self.bt_novo_plano.setIcon(icone("plano", 22))
        self.bt_novo_plano.setToolTip("Novo plano… (paralelo a XY/XZ/YZ numa cota, deslocado, por 3 nós)")
        self.bt_normal = QToolButton()
        self.bt_normal.setIcon(icone("normal", 22))
        self.bt_normal.setToolTip("Normal a (vista de frente para o plano)")
        gl.addWidget(self.cb_plano, 0, 0)
        gl.addWidget(self.bt_novo_plano, 0, 1)
        gl.addWidget(self.bt_normal, 0, 2)
        gl.setColumnStretch(0, 1)
        hf = QGridLayout()
        hf.setSpacing(1)
        self.grupo_ferr = QButtonGroup(self)
        self.bt_ferr = {}
        por_linha = 8
        for k, (chave, nome) in enumerate(FERRAMENTAS.items()):
            b = QToolButton()
            b.setIcon(icone(chave, 24))
            b.setToolTip(nome)
            b.setCheckable(True)
            b.setAutoRaise(True)
            self.grupo_ferr.addButton(b, k)
            self.bt_ferr[chave] = b
            hf.addWidget(b, k // por_linha, k % por_linha)
        n0 = len(FERRAMENTAS)
        self.bt_acao = {}
        for i, (chave, nome) in enumerate(ACOES.items()):
            k = (n0 // por_linha + 1) * por_linha + i
            b = QToolButton()
            b.setIcon(icone(chave, 24))
            b.setToolTip(nome)
            b.setAutoRaise(True)
            self.bt_acao[chave] = b
            hf.addWidget(b, k // por_linha, k % por_linha)
        self.grade_ferr = QWidget()                             # as ferramentas estão no CommandManager (aba Esboço);
        self.grade_ferr.setLayout(hf)                           # aqui ficam só as opções, como no PropertyManager
        self.grade_ferr.hide()
        gl.addWidget(self.grade_ferr, 1, 0, 1, 3)
        self.ck_construcao = QCheckBox("Para construção (o que for desenhado agora)")
        self.ck_construcao.setToolTip("Como no SOLIDWORKS: geometria de construção é tracejada e não vira membro")
        gl.addWidget(self.ck_construcao, 2, 0, 1, 3)
        self.bt_arestas = QPushButton("Arestas dos perfis (referência)")
        self.bt_arestas.setToolTip("Faces dos perfis no plano do esboço viram linhas de referência (cinza tracejado): "
                                   "snap, cotas e relações até a face do perfil, como as arestas do SOLIDWORKS")
        gl.addWidget(self.bt_arestas, 3, 0, 1, 3)
        v.addWidget(g)

        g, gl = _grupo("Valores exatos")
        self.sp_u0, self.sp_v0 = _spin(), _spin()
        self.bt_inicio = QToolButton()
        self.bt_inicio.setText("▶")
        self.bt_inicio.setToolTip("Começar a linha neste ponto (u, v)")
        gl.addWidget(QLabel("Início u, v"), 0, 0)
        gl.addWidget(self.sp_u0, 0, 1)
        gl.addWidget(self.sp_v0, 0, 2)
        gl.addWidget(self.bt_inicio, 0, 3)
        self.rb_delta = QRadioButton("Δu, Δv")
        self.rb_polar = QRadioButton("L, ângulo")
        self.rb_delta.setChecked(True)
        gl.addWidget(self.rb_delta, 1, 1)
        gl.addWidget(self.rb_polar, 1, 2)
        self.sp_du, self.sp_dv = _spin(), _spin()
        self.sp_comp = _spin(0, 1e7)
        self.sp_ang = _spin(-360, 360, "°", 2)
        self.lb_par = QLabel("Δu, Δv")
        gl.addWidget(self.lb_par, 2, 0)
        for c, w in ((1, self.sp_du), (2, self.sp_dv), (1, self.sp_comp), (2, self.sp_ang)):
            gl.addWidget(w, 2, c)
        self.bt_inserir = QToolButton()
        self.bt_inserir.setText("↵")
        self.bt_inserir.setToolTip("Inserir o ponto (Enter)")
        gl.addWidget(self.bt_inserir, 2, 3)
        gl.setColumnStretch(1, 1)
        gl.setColumnStretch(2, 1)
        self.rb_delta.toggled.connect(lambda _: self._modo_param())
        self._modo_param()
        v.addWidget(g)

        g, gl = _grupo("Encaixes")
        self.sp_grade = _spin(1, 1e5, " mm", 0, 100)
        self.ck_grade = QCheckBox("Encaixar na grade")
        self.ck_grade.setChecked(True)
        self.ck_ver_grade = QCheckBox("Mostrar grade")
        self.ck_ver_grade.setToolTip("Liga/desliga o desenho da grade (o SOLIDWORKS mostra só a origem)")
        self.ck_ver_grade.setChecked(False)
        self.ck_pontos = QCheckBox("Pontas, meios, nós")
        self.ck_pontos.setToolTip("Encaixar em pontas, meios, interseções, nós e sobre as linhas")
        self.ck_pontos.setChecked(True)
        self.ck_hv = QCheckBox("H/V automática")
        self.ck_hv.setChecked(True)
        gl.addWidget(self.ck_grade, 0, 0)
        gl.addWidget(self.sp_grade, 0, 1)
        gl.addWidget(self.ck_pontos, 1, 0, 1, 2)
        gl.addWidget(self.ck_hv, 2, 0, 1, 2)
        gl.addWidget(self.ck_ver_grade, 3, 0, 1, 2)
        v.addWidget(g)

        g, gv = _grupo("Relações e cotas", QVBoxLayout)
        self.rel = PainelRelacoes()
        gv.addWidget(self.rel)
        v.addWidget(g, 1)

        g, gv = _grupo("Linhas do esboço", QVBoxLayout)
        self.lista = QListWidget()
        self.lista.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.lista.setMinimumHeight(70)
        gv.addWidget(self.lista, 1)
        hb = QHBoxLayout()
        self.bt_apagar = QPushButton(icone("apagar", 16), "Apagar")
        self.bt_apagar.setToolTip("Apagar as linhas selecionadas (Del)")
        self.bt_membro = QPushButton(icone("membro", 16), "Membro…")
        self.bt_membro.setToolTip("Membro estrutural: dar perfil às linhas selecionadas")
        self.bt_cota = QPushButton(icone("cota", 16), "Cota…")
        self.bt_cota.setToolTip("Cota inteligente da linha selecionada: comprimento e ângulo (ou duplo clique na linha)")
        hb.addWidget(self.bt_apagar)
        hb.addWidget(self.bt_cota)
        hb.addWidget(self.bt_membro, 1)
        gv.addLayout(hb)
        v.addWidget(g, 1)
        for s in (self.sp_du, self.sp_dv, self.sp_comp, self.sp_ang):
            s.lineEdit().returnPressed.connect(self.bt_inserir.click)

    def _modo_param(self):
        delta = self.rb_delta.isChecked()
        for w in (self.sp_du, self.sp_dv):
            w.setVisible(delta)
        for w in (self.sp_comp, self.sp_ang):
            w.setVisible(not delta)
        self.lb_par.setText("Δu, Δv" if delta else "L, ângulo")


class PainelEscolherPlano(QWidget):
    """PropertyManager "Editar esboço" do SOLIDWORKS: só ✗, a mensagem amarela "Selecione um plano…" e os planos
    (como a árvore que abre por cima da vista): passar o mouse realça o plano; clique escolhe."""
    cancelar = Signal()
    passou = Signal(object)
    escolheu = Signal(str)
    editar = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 2, 4, 4)
        v.setSpacing(6)
        h = QHBoxLayout()
        lb = QLabel("Editar esboço")
        lb.setStyleSheet("font-size: 12pt; font-weight: 600;")
        h.addWidget(lb, 1)
        b = QToolButton()
        b.setIcon(icone("cancelar", 24))
        b.setToolTip("Cancelar (Esc)")
        b.clicked.connect(lambda *_: self.cancelar.emit())
        h.addWidget(b)
        v.addLayout(h)
        g, gv = _grupo("Mensagem", QVBoxLayout)
        self.lb_msg = QLabel("Selecione um plano para criar o esboço (na vista ou na lista abaixo).")
        self.lb_msg.setWordWrap(True)
        self.lb_msg.setStyleSheet("background: #ffff8d; color: #212121; padding: 4px;")
        gv.addWidget(self.lb_msg)
        v.addWidget(g)
        g, gv = _grupo("Planos", QVBoxLayout)
        self.lista = QListWidget()
        self.lista.setMouseTracking(True)
        self.lista.itemEntered.connect(lambda it: self.passou.emit(it.data(Qt.UserRole)))
        self.lista.itemClicked.connect(lambda it: self.escolheu.emit(it.data(Qt.UserRole)))
        gv.addWidget(self.lista)
        v.addWidget(g, 1)
        self.g_esb, gv = _grupo("Esboços existentes (clique para editar)", QVBoxLayout)
        self.lista_esb = QListWidget()
        self.lista_esb.itemClicked.connect(lambda it: self.editar.emit(it.data(Qt.UserRole)))
        gv.addWidget(self.lista_esb)
        v.addWidget(self.g_esb, 1)
        self.g_esb.hide()

    def carregar_esbocos(self, nomes: list[str]):
        """Esboços que já existem: além de um plano novo, o usuário pode abrir um deles para editar."""
        self.lista_esb.clear()
        for n in nomes:
            it = QListWidgetItem(icone("esboco", 16), n)
            it.setData(Qt.UserRole, n)
            it.setToolTip(f"Editar o esboço {n}")
            self.lista_esb.addItem(it)
        self.g_esb.setVisible(bool(nomes))
        self.lb_msg.setText("Selecione um plano para criar o esboço (na vista ou na lista abaixo)"
                            + (" ou um esboço existente para editar." if nomes else "."))

    def carregar(self, nomes: list[str]):
        self.lista.clear()
        for n in nomes:
            it = QListWidgetItem(icone("esboco3d" if n == S.ESBOCO_3D else "plano", 16), n)
            it.setData(Qt.UserRole, n)
            self.lista.addItem(it)

    def realcar(self, nome: str | None):
        """Plano sob o cursor na vista: a linha dele fica selecionada na lista (sem emitir escolha)."""
        self.lista.blockSignals(True)
        self.lista.setCurrentRow(-1)
        for i in range(self.lista.count()):
            if self.lista.item(i).data(Qt.UserRole) == nome:
                self.lista.setCurrentRow(i)
        self.lista.blockSignals(False)

    def leaveEvent(self, ev):
        self.passou.emit(None)
        super().leaveEvent(ev)
