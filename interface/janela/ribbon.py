"""CommandManager (abas de comandos como no SOLIDWORKS) e painéis laterais."""
from __future__ import annotations
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QComboBox, QToolBar
from interface.janela.ribbon_cargas import botoes_entradas
from interface.janela.verificar_modelo import botao_verificar
from interface.janela.otimizada import botao_otimizada
from interface.janela.salvar_como import botao_relatorio
from interface.janela.lista_material import botao_lista
from interface.janela.ribbon_soldagem import botoes as botoes_soldagem
from interface.janela.ribbon_trelica import aba_pau_de_carga
from interface.janela.constantes import TENSAO_VISTA
from interface.icones_unicos2 import VARIANTE
from interface.janela.paineis_laterais import PaineisMixin


class RibbonMixin(PaineisMixin):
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
        # Barras e Tabela de áreas saíram da faixa (16/dez): são abas do painel direito (botão Painel direito)
        p.grande(c("material", "Materiais", lambda: self.abrir_pm("material"),
                   "Escolha o material e clique nos perfis"))
        # Seções e Norma na ordem do projeto (UX A16, 25/dez): geometria → seções/material → norma → apoios → cargas
        p.grande(c("secao", "Seções", lambda: self.editor.editar("Seções"),
                   "Seções (perfis) do modelo: criar, editar e trocar (painel à esquerda; tabela no painel Modelo)"))
        p.grande(c("norma", "Norma e parâmetros", lambda: self.editor.editar("Norma"),
                   "Norma, método, parâmetros (presets) e geração de combinações (painel à esquerda)"))
        # Áreas virou a Chapa / Área (16/dez): De = esboço ou barras clicadas; tipo na análise vai de só carga a casca
        p.separador()
        self.ac_perfis = c("estr_perfil", "Estrutura: perfis", lambda: None,
                           "Trocar entre mostrar a estrutura com os PERFIS (forma real) ou só com LINHAS")
        p.grande(c("meus_perfis", "Meus perfis…", lambda: self.meus_perfis(),
                   "Criar, editar e remover perfis do seu catálogo — depois escolha-os no seletor de perfis "
                   "(norma 'Meus perfis'), em qualquer modelo, como no SAP2000"))
        self.ac_cores = c("cores", "Cores das linhas…", lambda: self.cores_linhas(),
                          "Cor das linhas e dos perfis: mesma cor por perfil, por material ou uma só; "
                          "clique para trocar")
        self.tb_principal.insertSeparator(self.ac_mola_tb)
        from interface.janela.valores_cargas import acao_legenda_perfis, acao_valores_cargas
        for a in (self.ac_perfis, self.ac_cores, acao_valores_cargas(self), acao_legenda_perfis(self)):  # barra de cima
            self.tb_principal.insertAction(self.ac_mola_tb, a)
        aba_pau_de_carga(self, cm, c)                          # 3) TRELIÇA E PAU DE CARGA (aba própria, 16/dez)
        from interface.janela.ribbon_concreto import aba_concreto
        aba_concreto(self, cm, c)                              # 4) CONCRETO: antes das cargas e da análise (23/dez)
        p = cm.aba("5 Fixações e cargas", "Apoios, cargas e combinações")
        botoes_entradas(self, p, c)                            # Fixação, Link | Cargas ▾, Conferir entradas (18/dez)
        p.separador()
        p.grande(c("carga_area", "Carga de área", lambda: self.esb.abrir_carga_area(),
                   "Clique nas barras que fecham o piso e dê a carga (kN/m²): vai às vigas (aba Áreas: a tabela)"))
        p.grande(c("vento", "Vento NBR 6123", self.abrir_vento,
                   "Vento pela NBR 6123 como força nas barras: direção, plano e perfis atingidos"))
        # Cargas EN 12811-1 (só de andaime) foi para a aba 3 (23/dez)
        p.grande(c("gravidade", "Gravidade", lambda: self._arvore_acao("peso_proprio", None),
                   "Peso próprio num padrão de carga"))
        p.separador()
        p.coluna([c("padrao", "Padrões de carga", self.editar_padroes, "Padrões e tipos de carga (painel à esquerda)"),
                  c("combinacao", "Combinações", lambda: self.editor.editar("Combinações"), "Combinações de carga"),
                  c("tabela_cargas", "Ver todas as cargas", lambda: self.cb_vista.setCurrentText("Cargas (todas)"),
                    "Mostrar todas as cargas na vista", demo="tabela")])
        # 5) ANÁLISE E AJUSTES
        p = cm.aba("6 Análise e ajustes", "Analisar o modelo e ajustar parâmetros")
        p.widget(self.cb_combo, "Combinação / padrão")
        self.ac_nova_combo = c("combinacao", "Combinações", lambda: self.nova_combinacao(),
                               "Criar combinação de cargas (padrões × fatores); a seta abre editar / gerar pela norma")
        self.bt_combos = p.grande(self.ac_nova_combo, [
            c("combo_nova", "Nova combinação…", lambda: self.nova_combinacao(),
              "Criar combinação de cargas: escolher os padrões e o fator de cada um"),
            c("combo_editar", "Editar a combinação escolhida…",
              lambda: self.nova_combinacao(self.cb_combo.currentText()),
              "Editar a combinação escolhida em Combinação / padrão"),
            c("combo_norma", "Gerar combinações pela norma", self.gerar_combinacoes_norma,
              "Criar todas as combinações da norma do modelo (aba Norma) a partir do tipo de cada padrão"),
            c("combo_sugestao", "Sugestão de combinações…", lambda: self.sugestao_combinacoes(),
              "Ver antes como ficariam as combinações da norma com os carregamentos do modelo (fator de cada "
              "padrão, de onde vem) e criar só as escolhidas"),
            c("combo_tabela", "Tabela de combinações", lambda: self.mostrar_aba("Combinações"),
              "Ver todas as combinações no painel Modelo (consulta; duplo clique edita à esquerda)")])
        from interface.janela import casca_ribbon as _CR      # Modelo de análise Barras | Cascas (27/dez)
        _CR.combo_modelo(self, p)
        _CR.botoes(self, p, c)                                 # Configurar cascas…, Ver malha (junto do Modelo)
        p.widget(self.cb_analise, "Análise")
        p.widget(self.cb_motor, "Motor")
        p.separador()
        botao_verificar(self, p, c)                            # Verificar modelo antes do Analisar (22/dez)
        self.ac_rodar = c("rodar", "Analisar", self.rodar, "Analisar: rodar a análise das combinações escolhidas", "F5")
        p.grande(self.ac_rodar)
        botao_otimizada(self, p, c)                            # Análise otimizada (22/dez); Relatório: só na aba 7
        p.separador()
        p.coluna([c("tabela_nos", "Nós", lambda: self.mostrar_aba("Nós"), "Tabela de nós", demo="tabela"),
                  c("exibicao", "Exibição",
                    lambda: (self._docks["Exibição"].show(), self._docks["Exibição"].raise_()),
                    "Vista, escala da deformada, textos", demo="tabela"),
                  c("opcoes_grafico", "Opções do gráfico", self.opcoes_grafico,
                    "Unidades, casas decimais, faixa e tamanho da legenda, escala da deformada (como o SOLIDWORKS "
                    "Simulation)")])
        # 6) RESULTADOS (como a pasta Resultados do SOLIDWORKS Simulation): o que mostrar na vista
        p = cm.aba("7 Resultados", "Resultado mostrado (deslocamentos, esforços, tensões, razão da norma) "
                                   "e verificação pela norma")
        self.cb_combo_res = QComboBox(toolTip="Combinação / caso cujo resultado aparece na vista")
        self.cb_combo_res.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self.cb_combo_res.setModel(self.cb_combo.model())      # mesma lista da aba 5 (sempre igual)
        self.cb_combo.currentIndexChanged.connect(
            lambda k: self.cb_combo_res.setCurrentIndex(k) if self.cb_combo_res.currentIndex() != k else None)
        self.cb_combo_res.currentIndexChanged.connect(
            lambda k: self.cb_combo.setCurrentIndex(k) if self.cb_combo.currentIndex() != k else None)
        p.widget(self.cb_combo_res, "Combinação")
        p.separador()
        self.ac_res = {}
        from interface.janela import chumbador_res as jch, diagnostico as jdg

        def res(chave, icone_, nome, vista, dica, variantes=()):
            a = c(icone_, nome, lambda v=vista: self.mostrar_resultado(v), dica)
            a.setCheckable(True)
            self.ac_res[chave] = a
            p.grande(a, [c(VARIANTE.get(t, icone_), t, lambda v=v: self.mostrar_resultado(v), f"Mostrar: {v}")
                         for t, v in variantes])
        res("desloc", "res_desloc", "Deslocamentos", "Deformada", "Deformada colorida pelo deslocamento |δ| (mm)")
        res("esforco", "res_esforco", "Esforços", "Esforço M3",
            "Força normal, cortantes, torção e momentos nas barras (seta: escolher qual)",
            [(t, f"Esforço {k}") for t, k in (("P — força normal", "P"), ("V2 — cortante", "V2"),
                                               ("V3 — cortante", "V3"), ("T — torção", "T"),
                                               ("M2 — momento (eixo 2)", "M2"), ("M3 — momento (eixo 3)", "M3"))])
        res("tensao", "res_tensao", "Tensões", "Tensão de von Mises",
            "Tensões nas barras (seta: normal, axial, flexão, von Mises)",
            [(v, v) for v in TENSAO_VISTA])
        from interface.janela.casca_face import combo_resultados
        combo_resultados(self, p)                                   # Face da casca (só em Cascas; casca-4)
        p.grande(jch.acao_chumbador(self, c))                      # apoios em concreto: atende? (21/dez)
        res("razao", "razao", "Razão (norma)", "Razão (norma)",
            "Utilização de cada barra pela norma (rode Verificar norma)")
        res("modelo", "sem_resultado", "Sem resultado", "Modelo (seções)", "Volta a mostrar só o modelo")
        self.botao_animar(p, c)                                     # Animar a deformada (SW Simulation)
        p.separador()
        self.ac_aisc = c("verificar_norma", "Verificar norma", self.verificar,
                         "Verificar as barras pela norma escolhida", "F6", demo="norma")
        p.grande(self.ac_aisc)
        self.ac_comparar = c("comparar", "Comparar normas…", self.comparar_normas,
                             "Verificar por várias normas e ver o parecer comparando os resultados", "Shift+F6")
        p.grande(self.ac_comparar)
        self.ac_fig_u = c("figura_u", "Figura de utilização",
                          lambda: self.figura_utilizacao(mostrar=True, escolher=True),
                          "Planta com o índice de utilização de cada barra (faixas de cor, apoios, pilares) — "
                          "PNG para a memória de cálculo")
        p.grande(self.ac_fig_u)
        p.coluna([c("fadiga", "Fadiga…", self.fadiga,
                    "Fadiga pela AISC 360 Apêndice 3: espectro de combinações e ciclos"),
                  c("icamento", "Içamento…", self.icamento,
                    "Modelo pendurado no gancho (API RP 2A / DNV-ST-N001) e verificação")])
        # Analisar abraçadeiras (só de andaime) foi para a aba 3, grupo Verificar (23/dez)
        p.separador()
        p.coluna([c("filtro", "Filtro do resultado…", self.abrir_filtro,
                    "Colorir só acima/abaixo de um valor ou numa região (o resto fica cinza), como no SOLIDWORKS"),
                  c("opcoes_grafico", "Opções do gráfico…", self.opcoes_grafico,
                    "Unidades, casas decimais, legenda, escala"),
                  c("dividir_tela", "Dividir a tela",
                    lambda: self.dividir_tela("1" if self.vista2 is not None else "h"),
                    "Duas vistas do mesmo modelo, cada uma com o seu resultado (como no SAP2000)")])
        p.grande(jdg.acao_diagnostico(self, c))                    # o que falha e o que fazer (18/dez)
        botao_relatorio(self, p, c)                                # Relatório ▾ Salvar resultados como…
        botao_lista(self, p, c)                                    # Lista de material ▾ (25/dez, ao lado)
        p.grande(c("tabela", "Tabelas", self.mostrar_tabelas,
                   "Tabelas de resultados com os nomes e campos do SAP2000 (Display › Show Tables): deslocamentos, "
                   "reações, reação na base, esforços, forças nas pontas, flambagem e aço; exporta para Excel",
                   "Ctrl+T"))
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
        self.ac_legenda = c("legenda", "Legenda", lambda: None,
                            "Mostrar/ocultar a barra de cores (legenda) do resultado")
        for a in (self.ac_valores, self.ac_legenda):
            a.setCheckable(True)
            p.grande(a)
        # 7) REFERÊNCIA: cada norma (equações, fatores de carga, passo a passo das contas) — pedido 09/dez
        p = cm.aba("8 Referência", "Normas usadas: a matemática, os fatores de carga e o passo a passo das contas")
        from nucleo.normas import NORMAS as _NORMAS
        p.grande(c("como_calcula", "Como o programa calcula", lambda: self.abrir_referencia("Como o programa calcula"),
                   "Análise, tensões e o fator 0 a 1 da escala de cores", demo="tabela"))
        p.grande(c("fatores_carga", "Fatores de carga",
                   lambda: self.abrir_referencia("Combinações e fatores de carga"),
                   "γ, ψ0 e combinações de cada norma; as combinações do modelo em padrão × fator",
                   demo="combinacao"))
        p.separador()
        for _i, _n in enumerate(_NORMAS):                      # cada norma com a sua capa (ícone próprio, 29/dez)
            p.grande(c(f"ref_norma_{_i}", _n, lambda n=_n: self.abrir_referencia(n),
                       f"{_NORMAS[_n]['titulo']}: fatores, equações e o passo a passo da barra mais solicitada",
                       demo="norma"))
        # EN 12811-1 (norma de andaime) foi para a aba 3, grupo Norma (23/dez); a janela de referência lista todas
        from interface.detalhe.aba import aba_detalhamento
        aba_detalhamento(self, cm, c)                          # 9) DETALHAMENTO: folhas de desenho (28/dez)
        tr = QToolBar("CommandManager", objectName="command_manager")
        tr.setMovable(False)
        tr.addWidget(cm)
        self.addToolBarBreak()
        self.addToolBar(tr)
