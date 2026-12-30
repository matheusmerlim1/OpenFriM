"""Menus, atalhos, barra de ferramentas e o menu ⚙ Configurações da janela."""
from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QHeaderView, QPushButton, QTableWidget,
    QTableWidgetItem, QToolBar, QVBoxLayout, QWidget)
from interface.icones import icone
from nucleo.projeto import ANALISES, motores_instalados
from interface.janela.constantes import CAMERAS


class MenusMixin:
    """Menus, atalhos, barra de ferramentas e o menu ⚙ Configurações da janela. (parte de Janela)."""

    # ---- montagem da tela --------------------------------------------------------------------------------------
    def _acao(self, menu, nome, func, atalho=None):
        a = QAction(nome, self)
        a.triggered.connect(lambda *_: func())
        if atalho:
            a.setShortcut(QKeySequence(atalho))
        menu.addAction(a)
        return a

    def _menus(self):
        mb = self.menuBar()
        m = mb.addMenu("&Arquivo")
        self._acao(m, "Novo modelo…", self.novo_assistente, "Ctrl+N")
        self._acao(m, "Abrir modelo (.$2k, .s2k ou .sdb do SAP2000)…", self._pedir_arquivo, "Ctrl+O")
        self._acao(m, "Importar linhas IGES (SOLIDWORKS)…", self.importar_iges, "Ctrl+I")
        self._acao(m, "Importar peça soldada ou montagem do SOLIDWORKS (.sldprt/.sldasm)…", self.importar_sw, "Ctrl+Shift+I")
        self._acao(m, "Atualizar do arquivo de origem (SOLIDWORKS, IGES ou SAP2000)…", self.atualizar_origem_manual)
        self._acao(m, "Atualizar do arquivo de origem usando os perfis do arquivo…", self.atualizar_origem_perfis_manual)
        self._acao(m, "Salvar", self.salvar, "Ctrl+S")
        self._acao(m, "Salvar como…", lambda: self.salvar(como=True), "Ctrl+Shift+S")
        self._acao(m, "Exportar para o SAP2000 (.sdb ou .s2k)…", self.exportar_sap, "Ctrl+E")
        self._acao(m, "Exportar para o SOLIDWORKS (peça soldada .sldprt)…", lambda: self.exportar_sw())
        m.addSeparator()
        self._acao(m, "Configurar OpenSees…", self._pedir_exe)
        self._acao(m, "Configurar Code_Aster (run_aster)…", self._pedir_aster)
        m.addSeparator()
        self._acao(m, "Sair", self.close)
        # ordem do Windows/SOLIDWORKS (UX A13, 25/dez): Arquivo, Editar, Vista, Estudo, Imagens, Ajuda (no fim)
        m = mb.addMenu("E&ditar")                       # Desfazer/Refazer no topo, como no Windows (UX A13)
        self._acao(m, "Desfazer", lambda: self.desfazer(), "Ctrl+Z")
        self._acao(m, "Refazer", lambda: self.refazer(), "Ctrl+Y")
        self.ac_recarregar = self._acao(m, "Recarregar (aplica o painel aberto sem fechar)",
                                        lambda: self.esb.recarregar() if self.proj else None, "Ctrl+B")
        m.addSeparator()
        self._acao(m, "Meus perfis (catálogo)…", lambda: self.meus_perfis())
        self._acao(m, "Importar biblioteca de perfis do SOLIDWORKS", lambda: self.importar_biblioteca_sw())
        self.menu_vista = mb.addMenu("&Vista")
        from interface.navegacao import TECLA_VISTA
        self._acao(self.menu_vista, "Cores das linhas (perfil / material)…", lambda: self.cores_linhas())
        mo = self.menu_vista.addMenu("Orientação (como no SOLIDWORKS)")
        for k, nome in TECLA_VISTA.items():
            self._acao(mo, nome, lambda n=nome: self.nav.vista(n) if self.proj else None, f"Ctrl+{int(k) - int(Qt.Key_0)}")
        self._acao(mo, "Enquadrar (F na vista)", lambda: self.nav.enquadrar() if self.proj else None)
        self.menu_vista.addSeparator()
        for nome, cam in CAMERAS.items():
            self._acao(self.menu_vista, nome, lambda c=cam: self.camera(c))
        self.menu_vista.addSeparator()
        self._acao(self.menu_vista, "Opções do gráfico (unidades, decimais, legenda)…", self.opcoes_grafico)
        self.ac_max = self._acao(self.menu_vista, "Maximizar a vista 3D (recolher painéis)", self.maximizar_vista, "F11")
        self.ac_max.setCheckable(True)
        self.ac_escuro = self._acao(self.menu_vista, "Tema escuro", lambda: self.definir_tema(
            "escuro" if self.ac_escuro.isChecked() else "claro"), "Ctrl+Shift+T")
        self.ac_escuro.setCheckable(True)
        self.ac_escuro.setChecked(self.tema == "escuro")
        from interface.vista_dupla import MODOS
        md = self.menu_vista.addMenu("Dividir a tela (como no SAP2000)")
        self.ac_tela = {}
        for k, nome in MODOS.items():
            a = self._acao(md, nome, lambda m=k: self.dividir_tela(m), {"1": "Ctrl+Alt+1", "h": "Ctrl+Alt+2",
                                                                         "v": "Ctrl+Alt+3"}[k])
            a.setCheckable(True)
            a.setChecked(k == "1")
            self.ac_tela[k] = a
        self.menu_vista.addSeparator()
        m = mb.addMenu("&Estudo")
        self._acao(m, "Acessório de fixação…", lambda: self.abrir_carga_clique("apoio"), "Ctrl+Shift+F")
        self._acao(m, "Link (prender nós sem barra)…", lambda: self.abrir_pm("link"), "Ctrl+Shift+L")
        self._acao(m, "Força / momento nos nós…", lambda: self.abrir_carga_clique("no"), "Ctrl+Shift+N")
        self._acao(m, "Carga distribuída nas barras…", lambda: self.abrir_carga_clique("dist"), "Ctrl+Shift+D")
        self._acao(m, "Carga concentrada na barra…", lambda: self.abrir_carga_clique("ponto"))
        self._acao(m, "Gravidade (peso próprio)…", lambda: self._arvore_acao("peso_proprio", None))
        self._acao(m, "Novo padrão de carga…", lambda: self._arvore_acao("novo_padrao", None))
        m = mb.addMenu("&Imagens")
        self._acao(m, "Print da janela…", self.print_janela, "F12")
        self._acao(m, "Imagem da vista 3D (alta resolução)…", lambda: self.salvar_figura(perguntar=True), "Ctrl+P")
        self._acao(m, "Gerar memória (.docx)…", self.gerar_memoria)
        ma = mb.addMenu("Aj&uda")
        self._acao(ma, "Atalhos (mouse e teclado)…", self.mostrar_atalhos, "F1")
        self._acao(ma, "Personalizar atalhos de teclado…", self.personalizar_atalhos)
        ma.addSeparator()
        self._acao(ma, "Procurar atualizações…", lambda: self.procurar_atualizacao(manual=True))
        self._acao(ma, "Página do OpenFriM", self._abrir_pagina)
        self._acao(ma, "Registro de erros…", lambda: self.registro_erros())

    def mostrar_atalhos(self):
        from interface.navegacao import ATALHOS
        d = QDialog(self)
        d.setWindowTitle("Atalhos (como no SOLIDWORKS)")
        v = QVBoxLayout(d)
        t = QTableWidget(len(ATALHOS), 3)
        t.setHorizontalHeaderLabels(["Grupo", "Atalho", "O que faz"])
        for r, linha in enumerate(ATALHOS):
            for c, txt in enumerate(linha):
                t.setItem(r, c, QTableWidgetItem(txt))
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        t.verticalHeader().hide()
        v.addWidget(t)
        bt = QPushButton("Personalizar atalhos de teclado…")
        bt.clicked.connect(lambda: (d.close(), self.personalizar_atalhos()))
        v.addWidget(bt)
        d.resize(620, 640)
        d.show()
        return d

    def personalizar_atalhos(self, exec_=True):
        """Criar / trocar / remover atalhos de qualquer comando (Ferramentas › Personalizar › Teclado do SW)."""
        from interface.atalhos import DialogoAtalhos
        d = DialogoAtalhos(self, self.cfg)
        if exec_:
            d.exec()
        return d

    def _barra_ferramentas(self):
        self._barra_arquivo()                     # ícones como os do SOLIDWORKS (interface/janela/barra_arquivo.py)
        tb = QToolBar("Vista")
        tb.setObjectName("principal")
        self.addToolBar(tb)
        self.cb_combo = QComboBox()
        self.cb_combo.setMinimumContentsLength(10)
        self.cb_analise = QComboBox()
        for k, v in ANALISES.items():
            self.cb_analise.addItem(v, k)
        from interface.dicas_analise import aplicar as dicas_analise
        dicas_analise(self.cb_analise)                   # o que é e quando usar
        self.cb_motor = QComboBox()
        for k, nome in motores_instalados().items():
            self.cb_motor.addItem(nome, k)
        dicas_analise(self.cb_motor, motor=True)
        tb.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        for nome, cam in CAMERAS.items():                       # ícone: cubo com a face vista e os eixos do plano
            a = self._acao(tb, nome, lambda c=cam: self.camera(c))
            a.setIcon(icone("vista_" + cam))
        tb.addSeparator()
        self.ac_desenhar = QAction("Desenhar barra (clique)", self)   # modo antigo (sem esboço); fora da barra
        self.ac_desenhar.setCheckable(True)
        self.ac_desenhar.triggered.connect(lambda *_: self.alternar_desenho())
        self.sp_plano = QDoubleSpinBox(self)
        self.sp_plano.setRange(-1e6, 1e6)
        self.sp_plano.setDecimals(0)
        self.sp_plano.setSuffix(" mm")
        self.sp_plano.setToolTip("Clique fora de um nó: o ponto cai neste plano horizontal, arredondado na grade")
        self.sp_plano.hide()
        self.sp_grade = QDoubleSpinBox(self)
        self.sp_grade.setRange(1, 1e5)
        self.sp_grade.setDecimals(0)
        self.sp_grade.setValue(100)
        self.sp_grade.setSuffix(" mm")
        self.sp_grade.hide()
        self.ac_max_tb = tb.addAction("Maximizar vista")
        self.ac_max_tb.setCheckable(True)
        self.ac_max_tb.toggled.connect(lambda v: self.maximizar_vista(v))
        self._acao(tb, "Print da janela", self.print_janela)
        self.ac_direita = QAction(icone("painel_direito"), "Painel direito", self)
        self.ac_direita.setCheckable(True)
        self.ac_direita.setChecked(True)
        self.ac_direita.setToolTip("Mostrar / esconder o painel da direita (Modelo, Barra selecionada) — Ctrl+Shift+R")
        self.ac_direita.setShortcut(QKeySequence("Ctrl+Shift+R"))
        self.ac_direita.toggled.connect(lambda v: self.esconder_direita(not v))
        tb.addAction(self.ac_direita)
        from PySide6.QtWidgets import QSizePolicy, QToolButton, QMenu
        mola = QWidget()
        mola.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.tb_principal = tb
        self.ac_mola_tb = tb.addWidget(mola)                 # o botão fica no canto, no fim da barra
        self.bt_config = QToolButton()
        self.bt_config.setText("⚙ Configurações")
        self.bt_config.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.bt_config.setPopupMode(QToolButton.InstantPopup)
        self.bt_config.setToolTip("Todas as opções de exibição num lugar só: valores, legenda, rótulos, apoios, "
                                  "perfis, diagrama, cores das linhas, opções do gráfico, atalhos…")
        self.menu_config = QMenu(self.bt_config)
        self.menu_config.aboutToShow.connect(self._montar_menu_config)
        self.bt_config.setMenu(self.menu_config)
        tb.addWidget(self.bt_config)
        self._command_manager()
        self.cb_combo.currentIndexChanged.connect(lambda _: self._rodada_mudou())
        self.cb_analise.currentIndexChanged.connect(lambda _: self._rodada_mudou())

    def _cmd(self, ic: str, nome: str, func, dica: str = "", atalho: str | None = None,
             demo: str | None = None) -> QAction:
        """Ação do CommandManager (também na janela, para o atalho valer com qualquer aba aberta). demo = roteiro do
        balão animado quando não é o nome do ícone (o ícone ficou próprio, a animação continua a de antes)."""
        a = QAction(icone(ic), nome, self)
        a.setProperty("demo", demo or ic)              # roteiro do balão animado (interface.dica_roteiro)
        a.triggered.connect(lambda *_: func())
        if dica:
            a.setToolTip(dica + (f" ({atalho})" if atalho else ""))
        if atalho:
            a.setShortcut(QKeySequence(atalho))
        self.addAction(a)
        self._acoes_cm[nome] = a
        return a

    def _ferr(self, chave):
        """Ferramenta de esboço: entra no esboço se preciso e já deixa a ferramenta ativa."""
        self.esb.iniciar(chave)                   # fora do esboço: pede o plano antes (como no SOLIDWORKS)

    def _acao_esboco(self, nome):
        if not self.esb.ativo:
            self.esb.entrar(ferramenta="selecionar")
        getattr(self.esb, "acao_" + nome)()

    def _montar_menu_config(self):
        """Menu do botão ⚙ Configurações: as mesmas opções do painel Exibição e da faixa (outro lugar para achá-las)."""
        m = self.menu_config
        m.clear()
        m.addSection("Vista")
        for ck in (self.ck_valores, self.ck_legenda, self.ck_rotulos, self.ck_apoios, self.ck_perfis,
                   self.ck_perfis_res):
            a = m.addAction(ck.text())
            a.setCheckable(True)
            a.setChecked(ck.isChecked())
            a.toggled.connect(ck.setChecked)
        if getattr(self, "ac_diagrama", None) is not None:
            a = m.addAction("Esforços como diagrama (SAP2000)")
            a.setCheckable(True)
            a.setChecked(self.ac_diagrama.isChecked())
            a.toggled.connect(self.ac_diagrama.setChecked)
        m.addAction("Valores: voltar à posição automática", self.rotulos_no_lugar)
        m.addSection("Aparência")
        from interface.animacao_cfg import acao_menu
        acao_menu(self, m)                                    # Animações liga/desliga (22/dez)
        from PySide6.QtGui import QActionGroup
        mt = m.addMenu("Tema")
        grupo = QActionGroup(mt)
        from interface.tema import TEMAS
        for nome, c in TEMAS.items():
            a = mt.addAction(c["nome"])
            a.setCheckable(True)
            a.setChecked(self.tema == nome)
            grupo.addAction(a)
            a.triggered.connect(lambda _=False, n=nome: self.definir_tema(n))
        from interface import fundo_vista
        fundo_vista.menu(self, m)                        # fundo da vista 3D (16/dez)
        m.addAction("Opções do gráfico (unidades, casas, legenda)…", lambda: self.opcoes_grafico())
        m.addAction("Cores das linhas (por perfil / material)…", lambda: self.cores_linhas())
        m.addSection("Catálogo e programa")
        m.addAction("Meus perfis (catálogo)…", lambda: self.meus_perfis())
        m.addAction("Atalhos de teclado…", lambda: self.mostrar_atalhos())
        m.addAction("Personalizar atalhos de teclado…", lambda: self.personalizar_atalhos())
        from interface import idioma_ui
        idioma_ui.menu(self, m)                            # Português / English / Español (vale ao reiniciar)
        a = m.addAction("Pasta de trabalho ao lado do arquivo (figuras, relatórios)")
        a.setCheckable(True)                               # padrão: pasta local do programa (nucleo.pasta_trabalho)
        a.setChecked(self.trabalho_ao_lado())
        a.toggled.connect(self.definir_trabalho_ao_lado)
        m.addSeparator()
        m.addAction("Registro de erros…", lambda: self.registro_erros())
        m.addAction("Saiba mais…", lambda: self.saiba_mais())
        return m

    def registro_erros(self, exec_: bool = True):
        """⚙ › Registro de erros: os erros anotados (agrupados), com o detalhe para corrigir."""
        from interface.erros_ui import DialogoErros
        d = DialogoErros(self)
        if exec_:
            d.exec()
        return d

    def saiba_mais(self, exec_: bool = True):
        """⚙ › Saiba mais: o projeto, o autor e a página no GitHub."""
        from interface.sobre_ui import DialogoSobre
        d = DialogoSobre(self)
        if exec_:
            d.exec()
        return d

    def _ligar_valores_legenda(self):
        """Botões Valores/Legenda (aba Resultados) ↔ caixas do painel Exibição: um espelha o outro."""
        for a, ck in ((getattr(self, "ac_valores", None), self.ck_valores),
                      (getattr(self, "ac_legenda", None), self.ck_legenda)):
            if a is None:
                continue
            a.setChecked(ck.isChecked())
            a.toggled.connect(ck.setChecked)
            ck.toggled.connect(lambda on, a=a: a.isChecked() != on and a.setChecked(on))
