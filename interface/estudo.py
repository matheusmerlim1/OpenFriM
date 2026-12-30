"""Estudo no estilo do SOLIDWORKS Simulation.

- ArvoreEstudo: árvore do estudo (Peças por perfil, Acessórios de fixação, Cargas externas por padrão, Combinações).
  Clique = mostra/destaca na vista 3D; duplo clique ou botão direito › Editar = abre o PropertyManager;
  caixa de cada padrão = mostra ou esconde as cargas dele na vista "Cargas (todas)".
- PainelPM: PropertyManager com ✓ / ✗ no topo para Link, Área, Vento (barras atingidas), Material e Girar perfil. Seleção feita
  clicando nos nós/barras da vista 3D (clicar de novo tira da lista). Força, momento, distribuída, concentrada e
  fixação ficam no painel de cargas (interface/janela/carga_clique.py, 18/dez).
"""

from __future__ import annotations
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QFormLayout, QGridLayout,
    QGroupBox, QHBoxLayout, QLabel, QListWidget, QPushButton, QRadioButton, QStyle, QToolButton, QVBoxLayout, QWidget)
from nucleo import modelador as M
from nucleo.conversor_sap import DIRECOES, CargaBarra, Padrao  # noqa: F401 (reexportado)
from interface.estudo_pm.constantes import CORES_PADRAO, GDL  # noqa: F401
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
    texto_ponto)
from nucleo.memoria_calculo.calculos import texto_resultante  # noqa: F401 (reexportado)
from interface.estudo_pm.arvore import ArvoreEstudo  # noqa: F401
from interface.estudo_pm.arvore_excluir import excluir  # noqa: F401
from interface.estudo_pm.pm_abrir import AbrirPMMixin
from interface.estudo_pm.pm_selecao import SelecaoPMMixin
from interface.estudo_pm.pm_aplicar import AplicarPMMixin
from interface.estudo_pm.pm_material import MaterialPMMixin
from interface.estudo_pm.pm_cinta import CintaPMMixin
from interface.estudo_pm.pm_girar import GirarPMMixin
from interface.tema import ajuda as ajuda_tema


class PainelPM(AbrirPMMixin, SelecaoPMMixin, AplicarPMMixin, MaterialPMMixin, CintaPMMixin, GirarPMMixin, QWidget):
    """PropertyManager: um painel por comando (link, área, vento, material, girar perfil)."""
    ok = Signal()
    cancelar = Signal()
    aplicar_continuar = Signal()      # ⟳: aplica e deixa o painel aberto para a próxima carga (16/dez)
    selecao_mudou = Signal()
    apoio_mudou = Signal()            # tipo/graus de liberdade do link mudaram (prévia na vista)

    TITULOS = {"link": "Link (prender nós sem barra)",
               "area": "Área (laje, piso, chapa)", "vento": "Vento — barras atingidas",
               "material": "Material dos perfis", "girar": "Girar perfil"}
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
        self.bt_aplicar.setIcon(icone("aplicar_continuar", 24))   # não o Recarregar
        self.bt_aplicar.setToolTip("Aplicar e continuar: grava esta carga e deixa o painel aberto para a próxima "
                                   "— a vista já mostra o que foi aplicado (Ctrl+Enter)")
        self.bt_aplicar.clicked.connect(lambda: self.aplicar_continuar.emit())
        topo.addWidget(self.bt_aplicar)
        topo.addWidget(self.bt_ok)
        topo.addWidget(self.bt_x)
        v.addLayout(topo)
        self.lb_ajuda = QLabel()
        self.lb_ajuda.setWordWrap(True)
        ajuda_tema(self.lb_ajuda)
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
        self.cb_area_dir.addItems(AR.OPCOES_DIRECAO)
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
        self._montar_girar(v)                                  # Girar perfil barra a barra (19/dez)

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
        ajuda_tema(lb)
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

        v.addStretch(1)
        for f in self.findChildren(QFormLayout):           # rótulo + lista lado a lado somavam ~400 px de largura
            if f.rowWrapPolicy() == QFormLayout.DontWrapRows:   # mínima e o painel passava da borda: o campo desce
                f.setRowWrapPolicy(QFormLayout.WrapLongRows)    # para a linha de baixo quando não cabe (16/dez)

    # ---- estado ----------------------------------------------------------------------------------------------
    @property
    def alvo(self) -> str:
        return "barras" if self.modo in ("area", "vento", "material", "girar") else "nos"
