"""Painéis laterais da janela (Exibição, Árvore do modelo, Modelo, Barra selecionada, Mensagens) — parte da Janela,
base do RibbonMixin (saiu de ribbon.py, rodada 18)."""
from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDockWidget, QDoubleSpinBox, QFormLayout, QLabel,
    QPlainTextEdit, QPushButton, QSlider, QStackedWidget, QTableWidget, QVBoxLayout, QWidget)
from interface.editor import EditorModelo
from interface.estudo import ArvoreEstudo, PainelPM
from interface.estudo_pm.arvore_renomear import renomear_na_janela
from interface.janela.detalhes_verif import botao_detalhes
from interface.janela.constantes import VISTAS


class PaineisMixin:
    """Painéis laterais (docks) da janela. (parte de Janela, base do RibbonMixin)."""
    def _paineis(self):
        from PySide6.QtWidgets import QTabWidget
        self.setTabPosition(Qt.AllDockWidgetAreas, QTabWidget.North)   # abas no alto, como as do FeatureManager
        # exibição
        w = QWidget()
        f = QFormLayout(w)
        self.cb_vista = QComboBox()
        self.cb_vista.addItems(VISTAS)
        self.sp_escala = QDoubleSpinBox()
        self.sp_escala.setRange(0, 1e5)
        self.sp_escala.setValue(self.grafico.escala)
        self.ck_valores = QCheckBox("Mostrar valores")
        self.ck_valores.setChecked(self.cfg.value("vista/valores", "1") != "0")
        self.ck_legenda = QCheckBox("Mostrar legenda (barra de cores)")
        self.ck_legenda.setChecked(self.cfg.value("vista/legenda", "1") != "0")
        self.ck_rotulos = QCheckBox("Números de nós e barras")
        self.ck_apoios = QCheckBox("Símbolos de apoio")
        self.ck_apoios.setChecked(True)
        self.ck_perfis = QCheckBox("Estrutura com perfis em 3D (senão, linhas)")
        self.ck_perfis.setChecked(self.cfg.value("vista/perfis", "1") != "0")
        self.ck_perfis_res = QCheckBox("Resultados nos perfis em 3D (senão, nas linhas)")
        self.ck_perfis_res.setChecked(self.cfg.value("vista/perfis_res", "1") != "0")
        self.sp_fonte = QDoubleSpinBox()
        self.sp_fonte.setRange(6, 40)
        self.sp_fonte.setDecimals(0)
        self.sp_fonte.setValue(14)
        self.cb_modo = QComboBox()
        self.sl_passo = QSlider(Qt.Horizontal)
        self.lb_passo = QLabel("–")
        self.cb_vista.setToolTip("O que a vista mostra: modelo, cargas, deslocamentos, esforços (P, V, T, M), tensões, "
                                 "razão — o mesmo que os botões da aba 7 Resultados")
        f.addRow("Mostrar (resultado)", self.cb_vista)
        f.addRow(self.ck_valores)
        f.addRow(self.ck_legenda)
        f.addRow(self.ck_rotulos)
        f.addRow(self.ck_apoios)
        f.addRow(self.ck_perfis)
        f.addRow(self.ck_perfis_res)
        self._combo_face_casca(f)
        f.addRow("Tamanho do texto", self.sp_fonte)
        f.addRow("Escala da deformada", self.sp_escala)
        self.bt_grafico = QPushButton("Opções do gráfico…")
        self.bt_grafico.setToolTip("Unidades, casas decimais, faixa da legenda (de/até), cores e tamanho da legenda")
        self.bt_grafico.clicked.connect(lambda: self.opcoes_grafico())
        f.addRow(self.bt_grafico)
        f.addRow("Modo", self.cb_modo)
        f.addRow("Passo", self.sl_passo)
        f.addRow("", self.lb_passo)
        self.lb_info = QLabel("Arquivo › Novo modelo, ou abra um modelo .$2k do SAP2000.")
        self.lb_info.setWordWrap(True)
        f.addRow(self.lb_info)
        self.cb_vista.currentTextChanged.connect(lambda _: self._resultado_mudou())
        from interface.filtro_resultado import PainelFiltro
        self.filtro = PainelFiltro(self.barras_realcadas)    # Iso Clipping / região, como no SW Simulation
        self.filtro.mudou.connect(self.desenhar)
        f.addRow(self.filtro)
        for s in (self.cb_vista.currentIndexChanged, self.cb_modo.currentIndexChanged, self.sl_passo.valueChanged):
            s.connect(lambda _: self.desenhar_so_vista())    # tempo-57: só de vista (versao_modelo)
        self.sl_passo.valueChanged.connect(lambda _: self._atualizar_painel_resultados())
        for ck in (self.ck_valores, self.ck_legenda, self.ck_rotulos, self.ck_apoios, self.ck_perfis,
                   self.ck_perfis_res):
            ck.toggled.connect(lambda _: self.desenhar())
        for ck, chave in ((self.ck_valores, "vista/valores"), (self.ck_legenda, "vista/legenda")):
            ck.toggled.connect(lambda on, k=chave: self.cfg.setValue(k, "1" if on else "0"))
        self._ligar_valores_legenda()                         # botões Valores / Legenda da aba Resultados
        self._ligar_alternancia_perfis()                       # botões Estrutura / Resultados: perfis ↔ linhas
        self.sp_escala.editingFinished.connect(self._escala_mudou)
        self.sp_fonte.editingFinished.connect(self.desenhar)
        from interface.esboco.paineis import rolagem
        d_exib = self._dock("Exibição", rolagem(w), Qt.LeftDockWidgetArea)    # rola: sem 592 px fixos (UX A01)
        self.arvore = ArvoreEstudo()
        self.pm = PainelPM()
        from interface.recolher import todas as _recolhiveis
        _recolhiveis(self.pm)                                # caixas do PropertyManager recolhem pelo título
        self.pilha = QStackedWidget()
        self.pilha.addWidget(self.arvore)
        self.pilha.addWidget(rolagem(self.pm))
        self.pilha.addWidget(self.esb.area_pe)
        self.pilha.addWidget(self.esb.area_pmb)
        from interface.grafico_prop import PainelGrafico
        self.pg = PainelGrafico()                                   # propriedades do gráfico (clique no resultado)
        self.pilha.addWidget(rolagem(self.pg))
        from interface.dica_campos import ligar_pilha
        ligar_pilha(self.pilha)                                     # balão animado nos campos (22/dez)
        self._i_pg = self.pilha.count() - 1
        self.pg.ref_limite = lambda vista, est: self._txt_limite.get(vista, "")
        self.pg.mudou.connect(self._grafico_previa)
        self.pg.ok.connect(self._grafico_ok)
        self.pg.cancelar.connect(self._grafico_cancelar)
        self.pg.resultado_mudou.connect(self.mostrar_resultado)
        self.pg.legenda_padrao.connect(lambda: self.mover_legenda(None))
        self.pg.valores_no_lugar.connect(self.rotulos_no_lugar)
        self._txt_limite = {}
        d_est = self._dock("Estudo", self.pilha, Qt.LeftDockWidgetArea)
        d_est.setWindowTitle("Árvore do modelo")                   # FeatureManager: tudo o que foi modelado
        from interface.janela.titulo_dock import ligar as ligar_titulo
        ligar_titulo(self.pilha, d_est)                             # painel aberto: o título é o dele (UX A05)
        from interface.ordem_tab import ligar as ligar_tab          # Tab na ordem da tela em todo painel (UX A18)
        self.pilha.currentChanged.connect(lambda _: ligar_tab(self.pilha.currentWidget()))
        from interface.ajuste_largura import ligar as ligar_largura
        ligar_largura(self.pilha, d_est, d_exib)                    # painéis se ajustam até LARGURA_MIN (23/dez)
        self.tabifyDockWidget(d_exib, d_est)
        d_est.raise_()
        self.arvore.escolheu.connect(self._arvore_escolheu)
        self.pilha.currentChanged.connect(self.atualizar_arvore_flutuante)   # PM aberto: árvore flutuante na vista
        self.arvore.passou.connect(lambda ch: self.esb.passar_plano(ch[1] if isinstance(ch, tuple) and len(ch) >= 2
                                                                    and ch[0] == "plano" else None))
        self.arvore.editar.connect(self._arvore_editar)
        self.arvore.excluir.connect(self._arvore_excluir)
        self.arvore.acao.connect(self._arvore_acao)
        self.arvore.renomear.connect(lambda ch, nome: renomear_na_janela(self, ch, nome))
        self.arvore.marcou.connect(self.desenhar)
        self.pm.ok.connect(self._pm_ok)
        self.pm.aplicar_continuar.connect(lambda: self._pm_ok(continuar=True))
        self.pm.cancelar.connect(self.fechar_pm)
        self.pm.selecao_mudou.connect(self.desenhar)
        self.pm.apoio_mudou.connect(lambda: self.desenhar() if self.pm_ativo else None)
        self.pm.cb_padrao.currentTextChanged.connect(self._pm_padrao)
        # modelo (edição)
        self.editor = EditorModelo()
        self.editor.mudou.connect(self._modelo_mudou)
        self.editor.barra_escolhida.connect(self.selecionar)
        from interface.resultados_painel import PainelResultados
        self.res_painel = PainelResultados()            # aba Resultados: nós e barras com carga da análise mostrada
        self.res_painel.barra_escolhida.connect(self.selecionar)
        self.res_painel.no_escolhido.connect(self._no_escolhido)
        self.res_painel.barra_detalhe.connect(lambda f: self.passo_a_passo(f))
        self.editor._aba(self.res_painel, "Resultados")
        d_mod = self._dock("Modelo", self.editor, Qt.RightDockWidgetArea)

        # barra selecionada
        w2 = QWidget()
        v = QVBoxLayout(w2)
        self.lb_barra = QLabel("Clique numa barra na vista 3D.")
        self.lb_barra.setWordWrap(True)
        self.tb_est = QTableWidget(0, 7)
        from interface.janela.mouse import COLUNAS_ESTACAO
        self.tb_est.setHorizontalHeaderLabels(COLUNAS_ESTACAO)
        from interface.tabela_colunas import configurar as colunas
        colunas(self.tb_est)                                        # arrastar largura/ordem; botão direito
        v.addWidget(self.lb_barra)
        self.bt_passo = QPushButton("Passo a passo da verificação (como o SAP)…")
        self.bt_passo.setToolTip("Ficha da barra como o Steel Stress Check Information do SAP2000, com as contas de "
                                 "flambagem, resistências e interação (também: duplo clique na barra, aba Resultados)")
        self.bt_passo.setEnabled(False)
        self.bt_passo.clicked.connect(lambda: self.passo_a_passo())
        v.addWidget(self.bt_passo)
        v.addWidget(botao_detalhes(self))                    # Detalhes da verificação (parcelas da razão, 17/dez)
        v.addWidget(self.tb_est)
        d_bar = self._dock("Barra selecionada", w2, Qt.RightDockWidgetArea)
        self.tabifyDockWidget(d_mod, d_bar)
        d_mod.raise_()

        self.txt_log = QPlainTextEdit(readOnly=True)
        self.txt_log.setMaximumBlockCount(5000)
        d_log = self._dock("Mensagens", self.txt_log, Qt.BottomDockWidgetArea)
        self.vista.interactor.setMinimumSize(480, 260)       # a vista nunca some; cabe em 1280×720
        self._tamanhos_docks = lambda: (self.resizeDocks([self._docks["Exibição"], d_mod], [360, 380], Qt.Horizontal),
                                        self.resizeDocks([d_log], [80], Qt.Vertical))
        self._tamanhos_docks()

    def _dock(self, titulo, w, area):
        d = QDockWidget(titulo, self)
        if hasattr(self, "menu_vista"):
            self.menu_vista.addAction(d.toggleViewAction())
        d.setObjectName(titulo)
        self.__dict__.setdefault("_docks", {})[titulo] = d
        d.setWidget(w)
        self.addDockWidget(area, d)
        return d
