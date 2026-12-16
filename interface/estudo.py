"""Estudo no estilo do SOLIDWORKS Simulation.

- ArvoreEstudo: árvore do estudo (Peças por perfil, Acessórios de fixação, Cargas externas por padrão, Combinações).
  Clique = mostra/destaca na vista 3D; duplo clique ou botão direito › Editar = abre o PropertyManager;
  caixa de cada padrão = mostra ou esconde as cargas dele na vista "Cargas (todas)".
- PainelPM: PropertyManager com ✓ / ✗ no topo. Seleção feita clicando nos nós/barras da vista 3D (clicar de novo
  tira da lista), tipo de fixação, força/momento nos nós (componentes), carga distribuída nas barras (direção, valor,
  trecho, "por item" ou "total" repartido).
"""

from __future__ import annotations
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QFormLayout, QGridLayout,
    QGroupBox, QHBoxLayout, QLabel, QListWidget, QPushButton, QRadioButton, QStyle, QToolButton, QVBoxLayout, QWidget)
from nucleo import cargas_norma as CN  # noqa: F401 (reexportado)
from nucleo import modelador as M
from nucleo.conversor_sap import DIRECOES, CargaBarra, Padrao  # noqa: F401 (reexportado)
from interface.estudo_pm.constantes import CORES_PADRAO, DIRECOES_TELA, GDL  # noqa: F401
from interface.estudo_pm.textos import (  # noqa: F401
    _spin,
    cor_padrao,
    fmt,
    nome_apoio,
    nome_direcao,
    texto_area,
    texto_dist,
    texto_link,
    texto_nodal,
    texto_ponto,
    texto_resultante)
from interface.estudo_pm.arvore import ArvoreEstudo  # noqa: F401
from interface.estudo_pm.arvore_excluir import excluir  # noqa: F401
from interface.estudo_pm.pm_abrir import AbrirPMMixin
from interface.estudo_pm.pm_selecao import SelecaoPMMixin
from interface.estudo_pm.pm_aplicar import AplicarPMMixin
from interface.estudo_pm.pm_material import MaterialPMMixin
from interface.estudo_pm.pm_cinta import CintaPMMixin


class PainelPM(AbrirPMMixin, SelecaoPMMixin, AplicarPMMixin, MaterialPMMixin, CintaPMMixin, QWidget):
    """PropertyManager: um painel por comando (fixação, força nos nós, distribuída nas barras)."""
    ok = Signal()
    cancelar = Signal()
    aplicar_continuar = Signal()      # ⟳: aplica e deixa o painel aberto para a próxima carga (16/dez)
    selecao_mudou = Signal()
    apoio_mudou = Signal()            # tipo/graus de liberdade da fixação mudaram (prévia na vista)

    TITULOS = {"fixacao": "Acessório de fixação", "nodal": "Força / momento nos nós",
               "dist": "Carga distribuída nas barras", "link": "Link (prender nós sem barra)",
               "area": "Área (laje, piso, chapa)", "vento": "Vento — barras atingidas",
               "material": "Material dos perfis"}
    GDL_LINK = ("U1 (axial)", "U2 (corte)", "U3 (corte)", "R1 (torção)", "R2 (flexão)", "R3 (flexão)")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.modo, self.m, self.editando, self.sel = None, None, None, []
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        topo = QHBoxLayout()
        self.lb_titulo = QLabel()
        self.lb_titulo.setStyleSheet("font-size: 12pt; font-weight: 600;")
        self.lb_titulo.setWordWrap(True)                       # título longo quebra: o ✓ ✗ ficam sempre visíveis
        topo.addWidget(self.lb_titulo, 1)
        self.bt_ok = QToolButton()
        self.bt_ok.setIcon(self.style().standardIcon(QStyle.SP_DialogApplyButton))
        self.bt_ok.setToolTip("OK — aplicar (Enter)")
        self.bt_ok.clicked.connect(lambda: self.ok.emit())
        self.bt_x = QToolButton()
        self.bt_x.setIcon(self.style().standardIcon(QStyle.SP_DialogCancelButton))
        self.bt_x.setToolTip("Cancelar (Esc)")
        self.bt_x.clicked.connect(lambda: self.cancelar.emit())
        from interface.icones import icone
        self.bt_aplicar = QToolButton()                        # ⟳ ao lado do ✓ ✗
        self.bt_aplicar.setIcon(icone("recarregar", 24))
        self.bt_aplicar.setToolTip("Aplicar e continuar: grava esta carga e deixa o painel aberto para a próxima "
                                   "— a vista já mostra o que foi aplicado (Ctrl+Enter)")
        self.bt_aplicar.clicked.connect(lambda: self.aplicar_continuar.emit())
        topo.addWidget(self.bt_aplicar)
        topo.addWidget(self.bt_ok)
        topo.addWidget(self.bt_x)
        v.addLayout(topo)
        self.lb_ajuda = QLabel()
        self.lb_ajuda.setWordWrap(True)
        self.lb_ajuda.setStyleSheet("color: #555;")
        v.addWidget(self.lb_ajuda)

        g = QGroupBox("Seleção")
        gv = QVBoxLayout(g)
        self.lista = QListWidget()
        self.lista.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.lista.setMaximumHeight(130)
        gv.addWidget(self.lista)
        h = QHBoxLayout()
        b1 = QPushButton("Tirar da lista")
        b1.clicked.connect(self._tirar)
        b2 = QPushButton("Limpar")
        b2.clicked.connect(lambda: self.definir_selecao([]))
        h.addWidget(b1)
        h.addWidget(b2)
        gv.addLayout(h)
        v.addWidget(g)

        # fixação
        self.g_fix = QGroupBox("Tipo")
        fl = QVBoxLayout(self.g_fix)
        self.cb_apoio = QComboBox()
        self.cb_apoio.addItems([k for k in M.APOIOS if k != "Livre"] + ["Livre (tirar fixação)", "Personalizado"])
        fl.addWidget(self.cb_apoio)
        grade = QGridLayout()
        self.ck_gdl = []
        for k, nm in enumerate(GDL):
            ck = QCheckBox(nm + (" (transl.)" if k < 3 else " (rot.)"))
            ck.toggled.connect(self._gdl_mudou)
            self.ck_gdl.append(ck)
            grade.addWidget(ck, k % 3, k // 3)
        fl.addLayout(grade)
        ha = QHBoxLayout()                       # apoio deslizante com atrito (nucleo/atrito.py)
        self.ck_atrito = QCheckBox("Deslizante com atrito μ")
        self.ck_atrito.setToolTip("Coulomb: preso enquanto |H| ≤ μ·N; desliza acima disso (atrito μ·N contra o "
                                  "movimento) e levanta se ficaria tracionado. As translações ficam a cargo do contato; "
                                  "as rotações são as marcadas acima. Análise iterada (solver interno e OpenSees).")
        self.sp_mu = _spin("", 0.01, 2.0, 3)
        self.sp_mu.setValue(0.30)
        self.sp_mu.setEnabled(False)
        self.ck_atrito.toggled.connect(self._atrito_mudou)
        ha.addWidget(self.ck_atrito)
        ha.addWidget(self.sp_mu)
        fl.addLayout(ha)
        self.cb_apoio.currentTextChanged.connect(self._apoio_mudou)
        v.addWidget(self.g_fix)

        # área (como Draw › Area do SAP2000, mas clicando nas barras do contorno — pedido 10/dez)
        from nucleo import areas as AR
        self.g_area = QGroupBox("Seção da área")
        fa = QFormLayout(self.g_area)
        self.cb_area_sec = QComboBox()
        self.cb_area_sec.setToolTip("Seção de área que já existe no modelo, ou uma nova com o tipo e a espessura abaixo")
        self.cb_area_tipo = QComboBox()
        for k, t in AR.TIPOS.items():
            self.cb_area_tipo.addItem(t, k)
        self.cb_area_tipo.setToolTip("Só carga = sem rigidez, manda a carga às vigas (None do SAP2000)\n"
                                     "Diafragma rígido = laje rígida no plano\nCorpo rígido = nós andam juntos\n"
                                     "Membrana / Placa / Casca = elemento com espessura (rigidez e tensões)")
        self.sp_area_t = _spin("mm", 0, 5000, 1)
        self.sp_area_t.setValue(10.0)
        fa.addRow("Seção", self.cb_area_sec)
        fa.addRow("Tipo (seção nova)", self.cb_area_tipo)
        fa.addRow("Espessura", self.sp_area_t)
        self.ck_area_carga = QCheckBox("Aplicar carga de área (no padrão escolhido acima)")
        self.sp_area_q = _spin("kN/m²", -1e4, 1e4, 3)
        self.sp_area_q.setValue(2.0)
        self.cb_area_dir = QComboBox()
        self.cb_area_dir.addItems(list(AR.DIRECOES))
        fa.addRow(self.ck_area_carga)
        fa.addRow("q", self.sp_area_q)
        fa.addRow("Direção", self.cb_area_dir)
        self.lb_area = QLabel()
        self.lb_area.setWordWrap(True)
        fa.addRow(self.lb_area)
        self.cb_area_sec.currentIndexChanged.connect(lambda *_: self._area_habilitar())
        self.cb_area_tipo.currentIndexChanged.connect(lambda *_: self._area_habilitar())
        self.ck_area_carga.toggled.connect(lambda *_: self._area_habilitar())
        v.addWidget(self.g_area)
        self._montar_material(v)

        # link (como o Link do SAP2000: prende uma peça a outra por nós que não se tocam)
        self.g_link = QGroupBox("Tipo de link")
        kl = QVBoxLayout(self.g_link)
        self.cb_link = QComboBox()
        self.cb_link.addItems(list(M.TIPOS_LINK) + ["Personalizado"])
        self.cb_link.setToolTip("Rígido: a peça fica presa (forças e momentos). Rotulado: transmite forças e torção, "
                                "gira livre em R2/R3. Personalizado: escolha os graus de liberdade presos.")
        kl.addWidget(self.cb_link)
        grade = QGridLayout()
        self.ck_link = []
        for k, nm in enumerate(self.GDL_LINK):
            ck = QCheckBox(nm)
            ck.toggled.connect(self._link_gdl_mudou)
            self.ck_link.append(ck)
            grade.addWidget(ck, k % 3, k // 3)
        kl.addLayout(grade)
        lb = QLabel("Marcado = preso (rígido); desmarcado = livre. Eixo 1 = do 1º ao 2º nó.")
        lb.setWordWrap(True)
        lb.setStyleSheet("color: #555;")
        kl.addWidget(lb)
        self._montar_cinta(kl)                                   # opção Cinta (só tração), 16/dez
        self.rb_pares = QRadioButton("Em pares (1º com 2º, 3º com 4º…)")
        self.rb_primeiro = QRadioButton("Todos ao 1º nó escolhido")
        self.rb_pares.setChecked(True)
        grp_l = QButtonGroup(self)
        grp_l.addButton(self.rb_pares)
        grp_l.addButton(self.rb_primeiro)
        self.rb_pares.toggled.connect(lambda _: self.selecao_mudou.emit())
        kl.addWidget(self.rb_pares)
        kl.addWidget(self.rb_primeiro)
        self.cb_link.currentTextChanged.connect(self._link_tipo_mudou)
        v.addWidget(self.g_link)

        # padrão (cargas)
        self.g_pad = QGroupBox("Padrão de carga")
        pl = QFormLayout(self.g_pad)
        self.cb_padrao = QComboBox()
        self.cb_padrao.setEditable(True)
        self.cb_padrao.setToolTip("Escolha um padrão ou digite um nome novo (é criado ao aplicar)")
        pl.addRow("Padrão", self.cb_padrao)
        v.addWidget(self.g_pad)

        # carga segundo a norma (distribuída/pontual na barra; força fixa no nó)
        self.g_norma = QGroupBox("Carga segundo a norma")
        self.g_norma.setCheckable(True)
        self.g_norma.setChecked(False)
        self.g_norma.setToolTip("Marque para aplicar uma carga prescrita por norma (com a explicação de qual carga é)")
        nf = QFormLayout(self.g_norma)
        nf.setRowWrapPolicy(QFormLayout.WrapLongRows)          # rótulo longo: campo vai para a linha de baixo
        self.cb_cn_norma = QComboBox()
        self.cb_cn_carga = QComboBox()
        self.cb_cn_dir = QComboBox()
        self.cb_cn_dir.addItems(DIRECOES_TELA)
        nf.addRow("Norma", self.cb_cn_norma)
        nf.addRow("Carga", self.cb_cn_carga)
        self.lb_cn_expl = QLabel()
        self.lb_cn_expl.setWordWrap(True)
        self.lb_cn_expl.setStyleSheet("color: #37474f;")
        nf.addRow(self.lb_cn_expl)
        self.w_cn_par = QWidget()
        self.f_cn_par = QFormLayout(self.w_cn_par)
        self.f_cn_par.setContentsMargins(0, 0, 0, 0)
        self.f_cn_par.setRowWrapPolicy(QFormLayout.WrapLongRows)
        nf.addRow(self.w_cn_par)
        nf.addRow("Direção", self.cb_cn_dir)
        self.lb_cn_memo = QLabel()
        self.lb_cn_memo.setWordWrap(True)
        self.lb_cn_memo.setStyleSheet("color: #1b5e20; font-weight: 600;")
        nf.addRow(self.lb_cn_memo)
        self.w_cn_par_ws: dict = {}
        self.cb_cn_norma.currentTextChanged.connect(lambda *_: self._cn_norma())
        self.cb_cn_carga.currentIndexChanged.connect(lambda *_: self._cn_carga())
        self.g_norma.toggled.connect(self._cn_ligou)
        v.addWidget(self.g_norma)

        # nodal
        self.g_nod = QGroupBox("Força e momento (eixos globais)")
        nl = QFormLayout(self.g_nod)
        self.sp_F = [_spin("kN") for _ in range(3)]
        self.sp_M = [_spin("kN·m") for _ in range(3)]
        for nm, s in zip(("Fx", "Fy", "Fz"), self.sp_F):
            nl.addRow(nm, s)
        for nm, s in zip(("Mx", "My", "Mz"), self.sp_M):
            nl.addRow(nm, s)
        v.addWidget(self.g_nod)

        # distribuída
        self.g_dist = QGroupBox("Carga distribuída")
        dl = QFormLayout(self.g_dist)
        self.cb_dir = QComboBox()
        self.cb_dir.addItems(DIRECOES_TELA)
        self.sp_q = _spin("kN/m")
        self.ck_var = QCheckBox("Variável (trapézio)")
        self.sp_qb = _spin("kN/m")
        self.ck_inteira = QCheckBox("Barra inteira")
        self.ck_inteira.setChecked(True)
        self.sp_a = _spin("mm", 0, 1e7, 1)
        self.sp_b = _spin("mm", 0, 1e7, 1)
        dl.addRow("Direção", self.cb_dir)
        dl.addRow("Valor (início)", self.sp_q)
        dl.addRow(self.ck_var)
        dl.addRow("Valor no fim", self.sp_qb)
        dl.addRow(self.ck_inteira)
        dl.addRow("De (a partir do nó I)", self.sp_a)
        dl.addRow("Até", self.sp_b)
        self.ck_var.toggled.connect(self._habilitar)
        self.ck_inteira.toggled.connect(self._habilitar)
        v.addWidget(self.g_dist)

        self.g_rep = QGroupBox("Aplicar")
        rl = QVBoxLayout(self.g_rep)
        self.rb_item = QRadioButton("Por item")                # textos curtos: o painel não passa da borda (15/dez)
        self.rb_item.setToolTip("Cada nó / cada barra selecionada recebe o valor")
        self.rb_total = QRadioButton("Total repartido")
        self.rb_pressao = QRadioButton("Pressão × área")
        self.rb_pressao.setToolTip("Pressão p (kN/m²) sobre a área carregada A (m²): F = p·A; cada uma das n barras "
                                   "recebe F/n, como carga uniforme F/(n·L) ao longo dela")
        self.sp_area_press = _spin("m²", 0, 1e7, 3)
        self.sp_area_press.setValue(1.0)
        self.lb_pressao = QLabel()
        self.lb_pressao.setWordWrap(True)
        self.rb_item.setChecked(True)
        grp = QButtonGroup(self)
        grp.addButton(self.rb_item)
        grp.addButton(self.rb_total)
        grp.addButton(self.rb_pressao)
        self.rb_pressao.toggled.connect(self._habilitar)
        self.sp_area_press.valueChanged.connect(self._habilitar)
        self.sp_q.valueChanged.connect(self._habilitar)
        self.rb_total.setToolTip("Valor repartido entre os selecionados: força total ÷ nº de nós; distribuída: força total (kN) ÷ soma dos comprimentos")
        self.rb_item.toggled.connect(self._habilitar)
        rl.addWidget(self.rb_item)
        rl.addWidget(self.rb_total)
        rl.addWidget(self.rb_pressao)
        hp = QHBoxLayout()
        hp.addWidget(QLabel("Área carregada"))
        hp.addWidget(self.sp_area_press, 1)
        rl.addLayout(hp)
        rl.addWidget(self.lb_pressao)
        v.addWidget(self.g_rep)
        v.addStretch(1)
        for f in self.findChildren(QFormLayout):           # rótulo + lista lado a lado somavam ~400 px de largura
            if f.rowWrapPolicy() == QFormLayout.DontWrapRows:   # mínima e o painel passava da borda: o campo desce
                f.setRowWrapPolicy(QFormLayout.WrapLongRows)    # para a linha de baixo quando não cabe (16/dez)

    # ---- estado ----------------------------------------------------------------------------------------------
    @property
    def alvo(self) -> str:
        return "barras" if self.modo in ("dist", "area", "vento", "material") else "nos"
