"""CommandManager (abas de comandos como no SOLIDWORKS) e painéis laterais."""
from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDockWidget, QDoubleSpinBox, QFormLayout, QLabel,
    QPlainTextEdit, QPushButton, QSlider, QStackedWidget, QTableWidget, QToolBar, QVBoxLayout, QWidget)
from interface.editor import EditorModelo
from interface.estudo import ArvoreEstudo, PainelPM
from interface.estudo_pm.arvore_renomear import renomear_na_janela
from interface.janela.ribbon_cargas import botoes_entradas
from interface.janela.verificar_modelo import botao_verificar
from interface.janela.detalhes_verif import botao_detalhes
from interface.janela.ribbon_soldagem import aba_pau_de_carga, botoes as botoes_soldagem
from interface.janela.constantes import TENSAO_VISTA, VISTAS


class RibbonMixin:
    """CommandManager (abas de comandos como no SOLIDWORKS) e painéis laterais. (parte de Janela)."""
    def _command_manager(self):
        """CommandManager do SOLIDWORKS: abas embaixo, na ordem do trabalho; em cada aba, da esquerda p/ a direita."""
        from interface.command_manager import CommandManager
        from interface.esboco.constantes import FERRAMENTAS
        from nucleo.esboco import ESBOCO_3D
        self._acoes_cm: dict[str, QAction] = {}
        cm = self.cm = CommandManager()
        c = self._cmd
        f = self._ferr
        # 1) ESBOÇO
        p = cm.aba("1 Esboço", "Planos e linhas: o desenho que depois vira membro estrutural")
        self.ac_esboco = c("esboco", "Esboço", lambda: self.esb.sair(True) if self.esb.ativo else self.esb.iniciar(),
                           "Editar esboço: escolha o plano (ou o esboço 3D) e desenhe", "S")
        e3 = c("esboco3d", "Esboço 3D", lambda: self.esb.entrar(plano=ESBOCO_3D),
               "Esboço 3D: desenha no espaço, ligando pontos de planos diferentes (Tab troca o plano seguido)")
        p.grande(self.ac_esboco, [self.ac_esboco, e3])
        p.grande(c("plano", "Plano", lambda: self.esb.abrir_plano_pm(),
                   "Plano de referência (como no SOLIDWORKS): escolha plano, nó ou linha como referência — distância, "
                   "paralelo, perpendicular, ângulo, plano médio, por 3 pontos. Com um plano marcado na árvore, ele "
                   "já entra como 1ª referência"))
        p.separador()
        lin = [c(k, FERRAMENTAS[k], lambda k=k: f(k), FERRAMENTAS[k], at)
               for k, at in (("linha", "L"), ("linha_centro", None), ("linha_meio", None))]
        p.grande(lin[0], lin)
        ret = [c(k, FERRAMENTAS[k], lambda k=k: f(k), FERRAMENTAS[k], at)
               for k, at in (("retangulo", "R"), ("ret_centro", None), ("ret_3p", None))]
        p.grande(ret[0], ret)
        arc = [c(k, FERRAMENTAS[k], lambda k=k: f(k), FERRAMENTAS[k])
               for k in ("circulo", "arco_centro", "arco_3p", "arco_tangente")]
        p.grande(arc[0], arc)
        from interface.janela.ribbon_esboco import botoes_editar
        botoes_editar(self, p, c, f)                             # Ponto | Aparar, Estender, Espelhar…
        p.separador()
        p.grande(c("cota", "Cota inteligente", lambda: f("cota"),
                   "Cota: comprimento, raio, distância entre pontos/linhas paralelas, ângulo", "D"))
        p.grande(c("relacao", "Relações", lambda: f("selecionar"),
                   "Selecione entidades: o painel mostra as relações que cabem (horizontal, paralela, tangente…)"))
        p.grande(c("selecionar", "Selecionar", lambda: f("selecionar"), "Selecionar / arrastar pontos"))
        p.separador()
        p.grande(c("normal", "Normal a", lambda: self.esb.normal_a() if self.esb.ativo else None,
                   "Vista de frente para o plano do esboço"))
        # 2) PERFIL
        p = cm.aba("2 Perfil", "Membro estrutural: perfil, ponto de inserção e rotação nas linhas do esboço")
        p.grande(c("membro", "Membro estrutural", lambda: self.esb.abrir_membro(),
                   "Barras com perfil: pelas linhas do esboço ou por coordenadas (escolha no topo do painel); perfil, "
                   "alinhamento (topo, centro…) e rotação", "M"))      # 22/dez: Membro por coordenadas veio para cá
        botoes_soldagem(self, p, c)                            # Chapa, Tratamento de canto
        p.separador()
        # Seções, Barras e Tabela de áreas saíram da faixa (16/dez): são abas do painel direito (botão Painel direito)
        p.grande(c("material", "Materiais", lambda: self.abrir_pm("material"), "Escolha o material e clique nos perfis"))
        # Áreas virou a Chapa / Área (16/dez): De = esboço ou barras clicadas; tipo na análise vai de só carga a casca
        p.separador()
        self.ac_perfis = c("estr_perfil", "Estrutura: perfis", lambda: None,
                           "Trocar entre mostrar a estrutura com os PERFIS (forma real) ou só com LINHAS")
        p.grande(c("meus_perfis", "Meus perfis…", lambda: self.meus_perfis(),
                   "Criar, editar e remover perfis do seu catálogo — depois escolha-os no seletor de perfis "
                   "(norma 'Meus perfis'), em qualquer modelo, como no SAP2000"))
        self.ac_cores = c("cores", "Cores das linhas…", lambda: self.cores_linhas(),
                          "Cor das linhas e dos perfis: mesma cor por perfil, por material ou uma só; clique para trocar")
        self.tb_principal.insertSeparator(self.ac_mola_tb)
        from interface.janela.valores_cargas import acao_legenda_perfis, acao_valores_cargas
        for a in (self.ac_perfis, self.ac_cores, acao_valores_cargas(self), acao_legenda_perfis(self)):  # barra de cima
            self.tb_principal.insertAction(self.ac_mola_tb, a)
        aba_pau_de_carga(self, cm, c)                          # 3) TRELIÇA E PAU DE CARGA (aba própria, 16/dez)
        p = cm.aba("4 Fixações e cargas", "Apoios, cargas e combinações")
        botoes_entradas(self, p, c)                            # Fixação, Link | Cargas ▾, Conferir entradas (18/dez)
        p.separador()
        p.grande(c("carga_area", "Carga de área", lambda: self.esb.abrir_carga_area(),
                   "Clique nas barras que fecham o piso e dê a carga (kN/m²): vai às vigas (aba Áreas: a tabela)"))
        p.grande(c("vento", "Vento NBR 6123", self.abrir_vento,
                   "Vento pela NBR 6123 como força nas barras: direção, plano e perfis atingidos"))
        from interface.en12811_ui import abrir as abrir_en12811
        p.grande(c("abracadeira", "Cargas EN 12811-1", lambda: abrir_en12811(self),
                   "Andaime pela EN 12811-1: classe de carga, níveis de trabalho, vento, item içado, guarda-corpo e "
                   "imperfeição → padrões EN_ e combinações ENU (cálculo) / ENK (característica)"))
        p.grande(c("gravidade", "Gravidade", lambda: self._arvore_acao("peso_proprio", None),
                   "Peso próprio num padrão de carga"))
        p.separador()
        p.coluna([c("padrao", "Padrões de carga", self.editar_padroes, "Padrões e tipos de carga (painel à esquerda)"),
                  c("combinacao", "Combinações", lambda: self.editor.editar("Combinações"), "Combinações de carga"),
                  c("tabela", "Ver todas as cargas", lambda: self.cb_vista.setCurrentText("Cargas (todas)"),
                    "Mostrar todas as cargas na vista")])
        # 5) ANÁLISE E AJUSTES
        p = cm.aba("5 Análise e ajustes", "Rodar a análise e ajustar parâmetros")
        p.widget(self.cb_combo, "Combinação / padrão")
        self.ac_nova_combo = c("combinacao", "Combinações", lambda: self.nova_combinacao(),
                               "Criar combinação de cargas (padrões × fatores); a seta abre editar / gerar pela norma")
        self.bt_combos = p.grande(self.ac_nova_combo, [
            c("tabela", "Nova combinação…", lambda: self.nova_combinacao(),
              "Criar combinação de cargas: escolher os padrões e o fator de cada um"),
            c("tabela", "Editar a combinação escolhida…", lambda: self.nova_combinacao(self.cb_combo.currentText()),
              "Editar a combinação escolhida em Combinação / padrão"),
            c("norma", "Gerar combinações pela norma", self.gerar_combinacoes_norma,
              "Criar todas as combinações da norma do modelo (aba Norma) a partir do tipo de cada padrão"),
            c("norma", "Sugestão de combinações…", lambda: self.sugestao_combinacoes(),
              "Ver antes como ficariam as combinações da norma com os carregamentos do modelo (fator de cada "
              "padrão, de onde vem) e criar só as escolhidas"),
            c("tabela", "Tabela de combinações", lambda: self.mostrar_aba("Combinações"),
              "Ver todas as combinações no painel Modelo (consulta; duplo clique edita à esquerda)")])
        p.widget(self.cb_analise, "Análise")
        p.widget(self.cb_motor, "Motor")
        p.separador()
        botao_verificar(self, p, c)                            # Verificar modelo antes do Rodar (22/dez)
        self.ac_rodar = c("rodar", "Rodar", self.rodar, "Rodar a análise", "F5")
        p.grande(self.ac_rodar)
        p.separador()
        self.ac_relatorio = c("relatorio", "Relatório", lambda: self.relatorio(),
                              "Relatório da análise: Word, SMath Studio e PowerPoint com imagens")
        p.grande(self.ac_relatorio, [c("relatorio", f, lambda k=k: self.relatorio([k]), f"Só o {f}")
                                     for k, f in (("word", "Word (.docx)…"), ("smath", "SMath Studio (.sm)…"),
                                                  ("pptx", "PowerPoint com imagens (.pptx)…"))]
                 + [c("relatorio", "Memória do andaime (SMath)…", lambda: self.memoria_andaime(), "Pior caso de cada tubo "
                      "e abraçadeira, como a memória de andaime; no fim, as análises do programa")])
        p.separador()
        p.coluna([c("norma", "Norma e parâmetros", lambda: self.editor.editar("Norma"),
                    "Norma, método, parâmetros (presets) e geração de combinações (painel à esquerda)"),
                  c("tabela", "Nós", lambda: self.mostrar_aba("Nós"), "Tabela de nós"),
                  c("tabela", "Exibição", lambda: (self._docks["Exibição"].show(), self._docks["Exibição"].raise_()),
                    "Vista, escala da deformada, textos"),
                  c("opcoes_grafico", "Opções do gráfico", self.opcoes_grafico,
                    "Unidades, casas decimais, faixa e tamanho da legenda, escala da deformada (como o SOLIDWORKS "
                    "Simulation)")])
        # 6) RESULTADOS (como a pasta Resultados do SOLIDWORKS Simulation): o que mostrar na vista
        p = cm.aba("6 Resultados", "Resultado mostrado (deslocamentos, esforços, tensões, razão da norma) e verificação pela norma")
        self.cb_combo_res = QComboBox(toolTip="Combinação / caso cujo resultado aparece na vista")
        self.cb_combo_res.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self.cb_combo_res.setModel(self.cb_combo.model())      # mesma lista da aba 4 (sempre igual)
        self.cb_combo.currentIndexChanged.connect(
            lambda k: self.cb_combo_res.setCurrentIndex(k) if self.cb_combo_res.currentIndex() != k else None)
        self.cb_combo_res.currentIndexChanged.connect(
            lambda k: self.cb_combo.setCurrentIndex(k) if self.cb_combo.currentIndex() != k else None)
        p.widget(self.cb_combo_res, "Combinação")
        p.separador()
        self.ac_res = {}
        from interface.janela import abracadeiras as jab, chumbador_res as jch, diagnostico as jdg

        def res(chave, icone_, nome, vista, dica, variantes=()):
            a = c(icone_, nome, lambda v=vista: self.mostrar_resultado(v), dica)
            a.setCheckable(True)
            self.ac_res[chave] = a
            p.grande(a, [c(icone_, t, lambda v=v: self.mostrar_resultado(v), f"Mostrar: {v}") for t, v in variantes])
        res("desloc", "res_desloc", "Deslocamentos", "Deformada", "Deformada colorida pelo deslocamento |δ| (mm)")
        res("esforco", "res_esforco", "Esforços", "Esforço M3",
            "Força normal, cortantes, torção e momentos nas barras (seta: escolher qual)",
            [(t, f"Esforço {k}") for t, k in (("P — força normal", "P"), ("V2 — cortante", "V2"),
                                               ("V3 — cortante", "V3"), ("T — torção", "T"),
                                               ("M2 — momento (eixo 2)", "M2"), ("M3 — momento (eixo 3)", "M3"))])
        res("tensao", "res_tensao", "Tensões", "Tensão de von Mises",
            "Tensões nas barras (seta: normal, axial, flexão, von Mises)",
            [(v, v) for v in TENSAO_VISTA])
        p.grande(jch.acao_chumbador(self, c))                      # apoios em concreto: atende? (21/dez)
        res("razao", "razao", "Razão (norma)", "Razão (norma)", "Utilização de cada barra pela norma (rode Verificar norma)")
        res("modelo", "sem_resultado", "Sem resultado", "Modelo (seções)", "Volta a mostrar só o modelo")
        self.botao_animar(p, c)                                     # Animar a deformada (SW Simulation)
        p.separador()
        self.ac_aisc = c("norma", "Verificar norma", self.verificar, "Verificar as barras pela norma escolhida", "F6")
        p.grande(self.ac_aisc)
        self.ac_comparar = c("comparar", "Comparar normas…", self.comparar_normas,
                             "Verificar por várias normas e ver o parecer comparando os resultados", "Shift+F6")
        p.grande(self.ac_comparar)
        self.ac_fig_u = c("figura_u", "Figura de utilização", lambda: self.figura_utilizacao(mostrar=True, escolher=True),
                          "Planta com o índice de utilização de cada barra (faixas de cor, apoios, pilares) — "
                          "PNG para a memória de cálculo")
        p.grande(self.ac_fig_u)
        p.coluna([c("fadiga", "Fadiga…", self.fadiga, "Fadiga pela AISC 360 Apêndice 3: espectro de combinações e ciclos"),
                  c("icamento", "Içamento…", self.icamento, "Modelo pendurado no gancho (API RP 2A / DNV-ST-N001) e verificação")])
        p.grande(c("abracadeira", "Analisar abraçadeiras", self.abracadeiras,
                   "Abraçadeiras do andaime pela EN 12811-1 (Tabela C.1): fator de 0 a 1 em cada conexão (seta: todas, "
                   "só a maior, clicar num ponto ou verificar/editar)"), jab.menu_abracadeiras(self, c))
        p.separador()
        p.coluna([c("filtro", "Filtro do resultado…", self.abrir_filtro,
                    "Colorir só acima/abaixo de um valor ou numa região (o resto fica cinza), como no SOLIDWORKS"),
                  c("opcoes_grafico", "Opções do gráfico…", self.opcoes_grafico, "Unidades, casas decimais, legenda, escala"),
                  c("dividir", "Dividir a tela", lambda: self.dividir_tela("1" if self.vista2 is not None else "h"),
                    "Duas vistas do mesmo modelo, cada uma com o seu resultado (como no SAP2000)")])
        p.grande(jdg.acao_diagnostico(self, c))                    # o que falha e o que fazer (18/dez)
        p.grande(c("relatorio", "Relatório", lambda: self.relatorio(), "Word, SMath e PowerPoint da análise"))
        p.grande(c("tabela", "Tabelas", self.mostrar_tabelas,
                   "Tabelas de resultados com os nomes e campos do SAP2000 (Display › Show Tables): deslocamentos, "
                   "reações, reação na base, esforços, forças nas pontas, flambagem e aço; exporta para Excel", "Ctrl+T"))
        p.separador()
        self.ac_perfis_res = c("res_perfil", "Resultados: perfis", lambda: None,
                               "Trocar entre mostrar os resultados (cores) nos PERFIS 3D ou só nas LINHAS das barras")
        p.grande(self.ac_perfis_res)
        self.ac_diagrama = c("diagrama", "Esforços: diagrama", lambda: None,
                             "Esforços (P, V, T, M) como no SAP2000: faixa preenchida ao longo de cada barra, com a "
                             "largura proporcional ao valor (momento do lado tracionado); desligado = barras coloridas")
        self.ac_diagrama.setCheckable(True)
        self.ac_diagrama.setChecked(self.cfg.value("vista/diagrama", "1") != "0")
        self.ac_diagrama.toggled.connect(lambda on: (self.cfg.setValue("vista/diagrama", "1" if on else "0"),
                                                     self.desenhar()))
        p.grande(self.ac_diagrama)
        self.ac_valores = c("valores", "Valores", lambda: None,
                            "Mostrar/ocultar os números na vista (a legenda de cores continua) — como no SAP2000")
        self.ac_legenda = c("legenda", "Legenda", lambda: None, "Mostrar/ocultar a barra de cores (legenda) do resultado")
        for a in (self.ac_valores, self.ac_legenda):
            a.setCheckable(True)
            p.grande(a)
        # 7) REFERÊNCIA: cada norma (equações, fatores de carga, passo a passo das contas) — pedido 09/dez
        p = cm.aba("7 Referência", "Normas usadas: a matemática, os fatores de carga e o passo a passo das contas")
        from nucleo.normas import NORMAS as _NORMAS
        p.grande(c("tabela", "Como o programa calcula", lambda: self.abrir_referencia("Como o programa calcula"),
                   "Análise, tensões e o fator 0 a 1 da escala de cores"))
        p.grande(c("combinacao", "Fatores de carga", lambda: self.abrir_referencia("Combinações e fatores de carga"),
                   "γ, ψ0 e combinações de cada norma; as combinações do modelo em padrão × fator"))
        p.separador()
        for _n in _NORMAS:
            p.grande(c("norma", _n, lambda n=_n: self.abrir_referencia(n),
                       f"{_NORMAS[_n]['titulo']}: fatores, equações e o passo a passo da barra mais solicitada"))
        from nucleo.normas import en12811 as _EN
        p.grande(c("norma", _EN.NOME, lambda: self.abrir_referencia(_EN.NOME),
                   f"{_EN.TITULO}: andaime de tubo e abraçadeira — coeficientes, abraçadeiras (Anexo C), tubos (9), flechas"))
        from interface.janela.ribbon_concreto import aba_concreto
        aba_concreto(self, cm, c)                                  # 8) CONCRETO: tudo de concreto (22/dez)
        tr = QToolBar("CommandManager", objectName="command_manager")
        tr.setMovable(False)
        tr.addWidget(cm)
        self.addToolBarBreak()
        self.addToolBar(tr)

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
        self.cb_vista.setToolTip("O que a vista mostra: modelo, cargas, deslocamentos, esforços (P, V, T, M), tensões, razão "
                                 "— o mesmo que os botões da aba 6 Resultados")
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
            s.connect(lambda _: self.desenhar())
        self.sl_passo.valueChanged.connect(lambda _: self._atualizar_painel_resultados())
        for ck in (self.ck_valores, self.ck_legenda, self.ck_rotulos, self.ck_apoios, self.ck_perfis, self.ck_perfis_res):
            ck.toggled.connect(lambda _: self.desenhar())
        for ck, chave in ((self.ck_valores, "vista/valores"), (self.ck_legenda, "vista/legenda")):
            ck.toggled.connect(lambda on, k=chave: self.cfg.setValue(k, "1" if on else "0"))
        self._ligar_valores_legenda()                         # botões Valores / Legenda da aba Resultados
        self._ligar_alternancia_perfis()                       # botões Estrutura / Resultados: perfis ↔ linhas
        self.sp_escala.editingFinished.connect(self._escala_mudou)
        self.sp_fonte.editingFinished.connect(self.desenhar)
        d_exib = self._dock("Exibição", w, Qt.LeftDockWidgetArea)
        self.arvore = ArvoreEstudo()
        self.pm = PainelPM()
        from interface.recolher import todas as _recolhiveis
        _recolhiveis(self.pm)                                # caixas do PropertyManager recolhem pelo título
        self.pilha = QStackedWidget()
        self.pilha.addWidget(self.arvore)
        from interface.esboco.paineis import rolagem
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
        self.tb_est.setHorizontalHeaderLabels(__import__("interface.janela.mouse", fromlist=["x"]).COLUNAS_ESTACAO)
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
        self.vista.interactor.setMinimumSize(500, 350)       # a vista 3D nunca some atrás dos painéis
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
