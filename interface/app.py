"""OpenFriM (opensees-interface) — janela principal.

Modelar na tela (nós, barras, seções, materiais, apoios, rótulas, cargas, combinações, norma) ou abrir um modelo do
SAP2000 (.$2k) → rodar no OpenSees (ou no solver interno) → ver na vista 3D no estilo do SAP2000 (modelo com apoios,
cargas com setas e valores, deformada com deslocamentos, esforços, razão AISC por barra, modos de flambagem, rótulas
plásticas) → print da janela / imagem da vista → memória de cálculo (.docx).

uso: python -P -m interface.app [arquivo.$2k]      (ou o executável opensees-interface.exe)
"""
from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

import numpy as np
import pyvista as pv
pv.global_theme.allow_empty_mesh = True          # modelo só de cascas: malha de barras vazia
from pyvistaqt import QtInteractor
from PySide6.QtCore import QObject, QSettings, Qt, QThread, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDockWidget,
                               QDoubleSpinBox, QFileDialog, QFormLayout, QHeaderView, QLabel, QListWidget,
                               QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QSlider, QStyle, QStackedWidget, QInputDialog, QGridLayout,
                               QTableWidget, QTableWidgetItem, QToolBar, QVBoxLayout, QWidget)

from interface.editor import EditorModelo, fmt
from interface.esboco_ui import CantoConfirmacao, ControleEsboco, icone
from interface.estudo import ArvoreEstudo, PainelPM, cor_padrao, excluir as excluir_item
from nucleo import memoria
from nucleo.modelador import validar
from nucleo.normas import norma_do_modelo
from nucleo.projeto import ANALISES, Projeto, definir_opensees, opensees_disponivel
from nucleo.grafico import COR_ACIMA_FATOR, MARCAS_FATOR

VERSAO = "0.3.0"
VISTAS = ["Modelo (seções)", "Cargas (todas)", "Cargas", "Deformada", "Esforço P", "Esforço V2", "Esforço V3", "Esforço T", "Esforço M2",
          "Esforço M3", "Tensão normal", "Tensão axial", "Tensão de flexão", "Tensão de von Mises", "Razão (norma)",
          "Modo de flambagem"]
TENSAO_VISTA = {"Tensão normal": "normal", "Tensão axial": "axial", "Tensão de flexão": "flexao",
                "Tensão de von Mises": "von_mises"}
# faixas de cor da razão como no SAP2000 (0–0,5 / 0,5–0,7 / 0,7–0,9 / 0,9–1,0 / > 1,0)
FAIXAS_AISC = [(0.5, "#5ab4e6", "0,00–0,50"), (0.7, "#3cb44b", "0,50–0,70"), (0.9, "#f0e130", "0,70–0,90"),
               (1.0, "#f58231", "0,90–1,00"), (np.inf, "#e6194b", "> 1,00")]
CAMERAS = {"3D": "iso", "Planta XY": "xy", "Elevação XZ": "xz", "Elevação YZ": "yz"}


class _PadraoVazio:
    nos, barras = (), ()


Padrao_vazio = _PadraoVazio()


class DialogoIGES(QDialog):
    """Esboços do IGES (marcar os membros estruturais), perfil e tolerância de ligação."""

    def __init__(self, pai, nome, grupos, linhas, perfis, perfil_atual):
        super().__init__(pai)
        self.setWindowTitle(f"Importar linhas — {nome}")
        self.resize(560, 520)
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Esboços do arquivo, na ordem da árvore do SOLIDWORKS. Marque os que são eixos de "
                           "barras (membros estruturais); guarda-corpo, gradeado, chapas e arestas ficam de fora."))
        self.lista = QListWidget()
        for k, g in enumerate(grupos or [{"nome": f"Todas as linhas — {len(linhas)}", "linhas": []}]):
            it = QListWidgetItem(g["nome"])
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if (k == 0 or not grupos) else Qt.Unchecked)
            self.lista.addItem(it)
        v.addWidget(self.lista)
        f = QFormLayout()
        self.cb_perfil = QComboBox()
        self.cb_perfil.setEditable(True)
        self.cb_perfil.addItems(perfis)
        self.cb_perfil.completer().setFilterMode(Qt.MatchContains)
        self.cb_perfil.setCurrentText(perfil_atual or "W150X29.8")
        self.sp_tol = QDoubleSpinBox()
        self.sp_tol.setRange(0.1, 500)
        self.sp_tol.setValue(30)
        self.sp_tol.setSuffix(" mm")
        self.sp_tol.setToolTip("Pontas mais próximas que isto viram o mesmo nó; ponta a esta distância do vão de outra "
                               "barra a parte (ligação em T). Desenhos com perfis por face/topo precisam de mais.")
        f.addRow("Perfil das barras", self.cb_perfil)
        f.addRow("Tolerância de ligação", self.sp_tol)
        v.addLayout(f)
        from interface.pt import botoes
        bt = botoes(QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel))
        bt.accepted.connect(self.accept)
        bt.rejected.connect(self.reject)
        v.addWidget(bt)

    def resultado(self):
        marcados = [k for k in range(self.lista.count()) if self.lista.item(k).checkState() == Qt.Checked]
        return marcados, self.cb_perfil.currentText().strip(), self.sp_tol.value()


def faixa_aisc(r: float) -> str:
    return next(c for lim, c, _ in FAIXAS_AISC if r <= lim)


class Trabalho(QObject):
    """Roda uma função fora da tela (a janela não trava durante o OpenSees)."""
    terminou = Signal(object)
    falhou = Signal(str)

    def __init__(self, func, *args, **kw):
        super().__init__()
        self.func, self.args, self.kw = func, args, kw

    def executar(self):
        try:
            self.terminou.emit(self.func(*self.args, **self.kw))
        except Exception:  # noqa: BLE001 — qualquer erro vai para o log da janela
            self.falhou.emit(traceback.format_exc())


class Janela(QMainWindow):
    def __init__(self, arquivo: str | None = None, fora_da_tela: bool = False):
        super().__init__()
        self.resize(1500, 900)
        import os
        # OPENFRIM_CONFIG = arquivo .ini próprio (os testes usam um temporário: não mexem nas configurações do usuário)
        if os.environ.get("OPENFRIM_CONFIG"):
            self.cfg = QSettings(os.environ["OPENFRIM_CONFIG"], QSettings.IniFormat)
        else:
            self.cfg = QSettings("opensees-interface", "opensees-interface")
        from nucleo.grafico import OpcoesGrafico
        self.grafico = OpcoesGrafico.de_texto(self.cfg.value("grafico/opcoes", ""))
        self._faixa_atual = None                  # (mín, máx, unidade) do resultado na tela — diálogo de opções
        exe = self.cfg.value("opensees_exe", "")
        if exe and Path(exe).exists():
            definir_opensees(exe)
        self.proj: Projeto | None = None
        self.aisc: dict = {}
        self.figuras: list[tuple[str, str]] = []
        self.barra_sel: int | None = None
        self.modificado = False
        self._threads = []
        self._sem_camera = True
        self._camera = "iso"
        self._lim_camera = None
        self.desenhando = False
        self._ponto_ini = None
        self.pm_ativo = False                              # PropertyManager aberto (seleção por clique)
        self._pm_sob = None                                # fixação: nó/linha sob o cursor (realce)
        self.destaque = None                               # item da árvore do estudo realçado na vista

        self.vista = QtInteractor(self, off_screen=fora_da_tela)
        centro = QWidget()
        self._grade_centro = QGridLayout(centro)
        self._grade_centro.setContentsMargins(0, 0, 0, 0)
        self._grade_centro.setSpacing(0)
        self.alca = self._alca_painel()                     # alça na borda do painel (esconde/mostra, como no SW)
        self._grade_centro.addWidget(self.alca, 0, 0)
        from PySide6.QtWidgets import QSplitter
        self.divisor = QSplitter(Qt.Horizontal)              # tela dividida (2ª vista, como no SAP2000)
        self.divisor.setChildrenCollapsible(False)
        self.divisor.addWidget(self.vista.interactor)
        self._grade_centro.addWidget(self.divisor, 0, 1)
        self.vista2 = None
        self._fora_da_tela = fora_da_tela
        self.alca_direita = self._alca_painel("direita")       # e a do painel da direita
        self._grade_centro.addWidget(self.alca_direita, 0, 2)
        self.setCentralWidget(centro)
        from interface import tema as T
        self.tema = T.valido(self.cfg.value("tema", T.PADRAO))
        self._tema_render = None                            # figuras exportadas: sempre no claro
        if self.tema != T.PADRAO:
            T.aplicar_qt(QApplication.instance(), self.tema)
        T.fundo_vista(self.vista, self.tema)
        self._tag_clique = self._tag_direito = None
        if self.vista.iren is not None:                     # fora da tela (testes) não há interator
            self.vista.enable_element_picking(callback=self._clicou, mode="cell", show=False, show_message=False,
                                              left_clicking=True)
            it = self.vista.iren.interactor
            self._tag_clique = it.AddObserver("LeftButtonPressEvent", self._clique_tela, 10.0)
            self._tag_direito = it.AddObserver("RightButtonPressEvent", self._fim_sequencia, 10.0)
            it.AddObserver("MouseMoveEvent", self._mouse_moveu, 10.0)
            self._tag_soltar = it.AddObserver("LeftButtonReleaseEvent", self._soltou, 10.0)
        self.esb = ControleEsboco(self)
        from interface.navegacao import Navegacao
        self.nav = Navegacao(self)                           # mouse e atalhos do SOLIDWORKS na vista 3D
        self.vista.interactor.installEventFilter(self)      # Esc/Del/Enter com o foco na vista 3D
        self._menus()
        self._barra_ferramentas()
        self._paineis()
        self.canto = CantoConfirmacao(centro, self.esb)     # canto de confirmação (✓ ✗) sobre a vista (posição própria)
        from interface.barra_vista import BarraVista
        self.hud = BarraVista(self)                         # barra de vista heads-up (alto, no centro da vista)
        self._titulo()
        if arquivo:
            self.abrir(arquivo)
        else:                                               # como o SW ao abrir uma peça nova: planos já na árvore
            self._carregar(Projeto.novo())
            self.modificado = False
        self._procurador = None
        from interface.atalhos import aplicar_salvos
        aplicar_salvos(self, self.cfg)                           # atalhos personalizados pelo usuário
        from nucleo import atualizacao as _atu
        if not fora_da_tela and not _atu.desligada():          # ao abrir: procura versão nova no GitHub (2º plano)
            from PySide6.QtCore import QTimer
            QTimer.singleShot(2500, lambda: self.procurar_atualizacao(manual=False))
        if not opensees_disponivel():
            self.log("OpenSees.exe não encontrado — use Arquivo › Configurar OpenSees (o programa não é distribuído "
                     "junto; baixe em opensees.berkeley.edu). Até lá dá para usar o solver interno (1ª/2ª ordem).")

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
        self._acao(m, "Importar peça soldada do SOLIDWORKS (.sldprt)…", self.importar_sw, "Ctrl+Shift+I")
        self._acao(m, "Salvar", self.salvar, "Ctrl+S")
        self._acao(m, "Salvar como…", lambda: self.salvar(como=True), "Ctrl+Shift+S")
        self._acao(m, "Exportar para o SAP2000 (.sdb ou .$2k)…", self.exportar_sap, "Ctrl+E")
        m.addSeparator()
        self._acao(m, "Configurar OpenSees…", self._pedir_exe)
        m.addSeparator()
        self._acao(m, "Sair", self.close)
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
        m = mb.addMenu("&Estudo")
        self._acao(m, "Acessório de fixação…", lambda: self.abrir_pm("fixacao"), "Ctrl+Shift+F")
        self._acao(m, "Link (prender nós sem barra)…", lambda: self.abrir_pm("link"), "Ctrl+Shift+L")
        self._acao(m, "Força / momento nos nós…", lambda: self.abrir_pm("nodal"), "Ctrl+Shift+N")
        self._acao(m, "Carga distribuída nas barras…", lambda: self.abrir_pm("dist"), "Ctrl+Shift+D")
        self._acao(m, "Gravidade (peso próprio)…", lambda: self._arvore_acao("peso_proprio", None))
        self._acao(m, "Novo padrão de carga…", lambda: self._arvore_acao("novo_padrao", None))
        m = mb.addMenu("E&ditar")
        self._acao(m, "Meus perfis (catálogo)…", lambda: self.meus_perfis())
        self._acao(m, "Desfazer", lambda: self.esb.desfazer(), "Ctrl+Z")
        self._acao(m, "Refazer", lambda: self.esb.refazer_(), "Ctrl+Y")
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
        from PySide6.QtWidgets import QStyle
        ta = QToolBar("Arquivo")
        ta.setObjectName("arquivo")
        self.addToolBar(ta)
        for nome, func, ic in [("Novo", self.novo_assistente, QStyle.SP_FileIcon), ("Abrir", self._pedir_arquivo,
                                QStyle.SP_DialogOpenButton), ("Salvar", self.salvar, QStyle.SP_DialogSaveButton)]:
            a = self._acao(ta, nome, func)
            a.setIcon(self.style().standardIcon(ic))
        ta.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        tb = QToolBar("Vista")
        tb.setObjectName("principal")
        self.addToolBar(tb)
        self.cb_combo = QComboBox()
        self.cb_combo.setMinimumContentsLength(10)
        self.cb_analise = QComboBox()
        for k, v in ANALISES.items():
            self.cb_analise.addItem(v, k)
        self.cb_motor = QComboBox()
        self.cb_motor.addItem("OpenSees", "opensees")
        self.cb_motor.addItem("Solver interno", "interno")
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
        tb.addWidget(mola)                                   # o botão fica no canto, no fim da barra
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

    def _cmd(self, ic: str, nome: str, func, dica: str = "", atalho: str | None = None) -> QAction:
        """Ação do CommandManager (também na janela, para o atalho valer com qualquer aba aberta)."""
        a = QAction(icone(ic), nome, self)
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

    def _command_manager(self):
        """CommandManager do SOLIDWORKS: abas embaixo, na ordem do trabalho; em cada aba, da esquerda p/ a direita."""
        from interface.command_manager import CommandManager
        from interface.esboco_ui import FERRAMENTAS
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
        p.grande(c("plano", "Plano", lambda: (None if self.esb.ativo else self.esb.entrar(), self.esb.novo_plano()),
                   "Plano de referência novo (paralelo a XY/XZ/YZ numa cota, deslocado, por 3 nós)"))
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
        p.grande(c("ponto", "Ponto", lambda: f("ponto"), "Ponto de esboço (para cotas e relações)"))
        p.separador()
        p.coluna([c("aparar", "Aparar", lambda: f("aparar"), "Aparar: clique no trecho que sai", "T"),
                  c("estender", "Estender", lambda: f("estender"), "Estender até a próxima entidade"),
                  c("deslocar", "Deslocar…", lambda: self._acao_esboco("deslocar"), "Deslocar (offset) as selecionadas")])
        p.coluna([c("espelhar", "Espelhar", lambda: self._acao_esboco("espelhar"),
                    "Espelhar as selecionadas na linha de centro selecionada"),
                  c("padrao_linear", "Padrão linear…", lambda: self._acao_esboco("padrao_linear"), "Cópias em linha"),
                  c("padrao_circular", "Padrão circular…", lambda: self._acao_esboco("padrao_circular"),
                    "Cópias em volta de um centro")])
        p.coluna([c("converter", "Converter", lambda: self._acao_esboco("converter"),
                    "Converter entidades: linhas/barras de outro plano projetadas neste"),
                  c("construcao", "Construção", lambda: self._acao_esboco("construcao"),
                    "Geometria de construção (liga/desliga nas selecionadas)"),
                  c("apagar", "Apagar", lambda: self.esb.apagar_selecionadas(), "Apagar as selecionadas", None)])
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
                   "Linhas do esboço → barras: escolha o perfil, onde ele se alinha (topo, centro…) e a rotação", "M"))
        p.separador()
        p.grande(c("secao", "Seções", lambda: self.mostrar_aba("Seções"), "Seções do modelo e catálogo de perfis"))
        p.grande(c("material", "Materiais", lambda: self.mostrar_aba("Materiais"), "Aço e outros materiais"))
        p.grande(c("tabela", "Barras", lambda: self.mostrar_aba("Barras"),
                   "Tabela das barras (perfil, ponto de inserção, liberações)"))
        p.grande(c("area", "Áreas", lambda: self.abrir_pm("area"),
                   "Criar área clicando nas barras que fecham o contorno (ou dentro de um painel fechado), como o "
                   "Membro estrutural: só carga (None), diafragma, corpo rígido, membrana, placa ou casca"))
        p.grande(c("tabela", "Tabela de áreas", lambda: self.mostrar_aba("Áreas"),
                   "Tabela das seções de área, das áreas e das cargas de área (como no SAP2000)"))
        p.separador()
        self.ac_perfis = c("estr_perfil", "Estrutura: perfis", lambda: None,
                           "Trocar entre mostrar a estrutura com os PERFIS (forma real) ou só com LINHAS")
        p.grande(self.ac_perfis)
        p.grande(c("meus_perfis", "Meus perfis…", lambda: self.meus_perfis(),
                   "Criar, editar e remover perfis do seu catálogo — depois escolha-os no seletor de perfis "
                   "(norma 'Meus perfis'), em qualquer modelo, como no SAP2000"))
        p.grande(c("tabela", "Cores das linhas…", lambda: self.cores_linhas(),
                   "Cor das linhas e dos perfis: mesma cor por perfil, por material ou uma só; clique para trocar"))
        # 3) FIXAÇÕES E CARGAS
        p = cm.aba("3 Fixações e cargas", "Apoios, cargas e combinações")
        p.grande(c("fixacao", "Fixação", lambda: self.abrir_pm("fixacao"), "Apoios: engaste, rótula, rolete…"))
        p.grande(c("link", "Link", lambda: self.abrir_pm("link"),
                   "Prender uma peça a outra por nós que não se tocam (Link do SAP2000): rígido, rotulado ou "
                   "personalizado"))
        p.separador()
        p.grande(c("forca", "Força nos nós", lambda: self.abrir_pm("nodal"), "Força / momento nos nós"))
        p.grande(c("distribuida", "Carga distribuída", lambda: self.abrir_pm("dist"), "Carga distribuída nas barras"))
        p.grande(c("carga_area", "Carga de área", lambda: self.mostrar_aba("Áreas"),
                   "Carga uniforme nas áreas (kN/m²): vai às vigas (só carga / diafragma) ou à malha da casca"))
        p.grande(c("vento", "Vento NBR 6123", self.abrir_vento,
                   "Vento pela NBR 6123 como força nas barras: direção, plano e perfis atingidos"))
        p.grande(c("gravidade", "Gravidade", lambda: self._arvore_acao("peso_proprio", None),
                   "Peso próprio num padrão de carga"))
        p.separador()
        p.coluna([c("padrao", "Padrões de carga", lambda: self.mostrar_aba("Cargas"), "Padrões e tipos de carga"),
                  c("combinacao", "Combinações", lambda: self.mostrar_aba("Combinações"), "Combinações de carga"),
                  c("tabela", "Ver todas as cargas", lambda: self.cb_vista.setCurrentText("Cargas (todas)"),
                    "Mostrar todas as cargas na vista")])
        # 4) ANÁLISE E AJUSTES
        p = cm.aba("4 Análise e ajustes", "Rodar a análise e ajustar parâmetros")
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
              "Ver / editar todas as combinações no painel Modelo")])
        p.widget(self.cb_analise, "Análise")
        p.widget(self.cb_motor, "Motor")
        p.separador()
        self.ac_rodar = c("rodar", "Rodar", self.rodar, "Rodar a análise", "F5")
        p.grande(self.ac_rodar)
        p.separador()
        self.ac_relatorio = c("relatorio", "Relatório", lambda: self.relatorio(),
                              "Relatório da análise: Word, SMath Studio e PowerPoint com imagens")
        p.grande(self.ac_relatorio, [c("relatorio", f, lambda k=k: self.relatorio([k]), f"Só o {f}")
                                     for k, f in (("word", "Word (.docx)…"), ("smath", "SMath Studio (.sm)…"),
                                                  ("pptx", "PowerPoint com imagens (.pptx)…"))])
        p.separador()
        p.coluna([c("norma", "Norma e parâmetros", lambda: self.mostrar_aba("Norma"),
                    "Norma, método, parâmetros (presets) e geração de combinações"),
                  c("tabela", "Nós", lambda: self.mostrar_aba("Nós"), "Tabela de nós"),
                  c("tabela", "Exibição", lambda: (self._docks["Exibição"].show(), self._docks["Exibição"].raise_()),
                    "Vista, escala da deformada, textos"),
                  c("opcoes_grafico", "Opções do gráfico", self.opcoes_grafico,
                    "Unidades, casas decimais, faixa e tamanho da legenda, escala da deformada (como o SOLIDWORKS "
                    "Simulation)")])
        # 5) RESULTADOS (como a pasta Resultados do SOLIDWORKS Simulation): o que mostrar na vista
        p = cm.aba("5 Resultados", "Resultado mostrado (deslocamentos, esforços, tensões, razão da norma) e verificação pela norma")
        self.cb_combo_res = QComboBox()
        self.cb_combo_res.setToolTip("Combinação / caso cujo resultado aparece na vista")
        self.cb_combo_res.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self.cb_combo_res.setModel(self.cb_combo.model())      # mesma lista da aba 4 (sempre igual)
        self.cb_combo.currentIndexChanged.connect(
            lambda k: self.cb_combo_res.setCurrentIndex(k) if self.cb_combo_res.currentIndex() != k else None)
        self.cb_combo_res.currentIndexChanged.connect(
            lambda k: self.cb_combo.setCurrentIndex(k) if self.cb_combo.currentIndex() != k else None)
        p.widget(self.cb_combo_res, "Combinação")
        p.separador()
        self.ac_res = {}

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
        res("razao", "razao", "Razão (norma)", "Razão (norma)", "Utilização de cada barra pela norma (rode Verificar norma)")
        res("modelo", "sem_resultado", "Sem resultado", "Modelo (seções)", "Volta a mostrar só o modelo")
        # verificação e comparação pela norma: com o resultado (pedido 09/dez)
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
        p.separador()
        p.coluna([c("filtro", "Filtro do resultado…", self.abrir_filtro,
                    "Colorir só acima/abaixo de um valor ou numa região (o resto fica cinza), como no SOLIDWORKS"),
                  c("opcoes_grafico", "Opções do gráfico…", self.opcoes_grafico, "Unidades, casas decimais, legenda, escala"),
                  c("dividir", "Dividir a tela", lambda: self.dividir_tela("1" if self.vista2 is not None else "h"),
                    "Duas vistas do mesmo modelo, cada uma com o seu resultado (como no SAP2000)")])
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
        p.grande(self.ac_perfis)                               # o da estrutura também aqui (ligados em _paineis)
        # 6) REFERÊNCIA: cada norma (equações, fatores de carga, passo a passo das contas) — pedido 09/dez
        p = cm.aba("6 Referência", "Normas usadas: a matemática, os fatores de carga e o passo a passo das contas")
        from nucleo.normas import NORMAS as _NORMAS
        p.grande(c("tabela", "Como o programa calcula", lambda: self.abrir_referencia("Como o programa calcula"),
                   "Análise, tensões e o fator 0 a 1 da escala de cores"))
        p.grande(c("combinacao", "Fatores de carga", lambda: self.abrir_referencia("Combinações e fatores de carga"),
                   "γ, ψ0 e combinações de cada norma; as combinações do modelo em padrão × fator"))
        p.separador()
        for _n in _NORMAS:
            p.grande(c("norma", _n, lambda n=_n: self.abrir_referencia(n),
                       f"{_NORMAS[_n]['titulo']}: fatores, equações e o passo a passo da barra mais solicitada"))
        tr = QToolBar("CommandManager")
        tr.setObjectName("command_manager")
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
                                 "— o mesmo que os botões da aba 5 Resultados")
        f.addRow("Mostrar (resultado)", self.cb_vista)
        f.addRow(self.ck_valores)
        f.addRow(self.ck_legenda)
        f.addRow(self.ck_rotulos)
        f.addRow(self.ck_apoios)
        f.addRow(self.ck_perfis)
        f.addRow(self.ck_perfis_res)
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
        from interface.esboco_ui import rolagem
        self.pilha.addWidget(rolagem(self.pm))
        self.pilha.addWidget(self.esb.area_pe)
        self.pilha.addWidget(self.esb.area_pmb)
        from interface.grafico_prop import PainelGrafico
        self.pg = PainelGrafico()                                   # propriedades do gráfico (clique no resultado)
        self.pilha.addWidget(rolagem(self.pg))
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
        self.arvore.passou.connect(lambda ch: self.esb.passar_plano(ch[1] if isinstance(ch, tuple) and len(ch) >= 2
                                                                    and ch[0] == "plano" else None))
        self.arvore.editar.connect(self._arvore_editar)
        self.arvore.excluir.connect(self._arvore_excluir)
        self.arvore.acao.connect(self._arvore_acao)
        self.arvore.marcou.connect(self.desenhar)
        self.pm.ok.connect(self._pm_ok)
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
        self.tb_est.setHorizontalHeaderLabels(["Estação (mm)", "P (kN)", "V2 (kN)", "V3 (kN)", "T (kN·m)",
                                               "M2 (kN·m)", "M3 (kN·m)"])
        self.tb_est.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        v.addWidget(self.lb_barra)
        self.bt_passo = QPushButton("Passo a passo da verificação (como o SAP)…")
        self.bt_passo.setToolTip("Ficha da barra como o Steel Stress Check Information do SAP2000, com as contas de "
                                 "flambagem, resistências e interação (também: duplo clique na barra, aba Resultados)")
        self.bt_passo.setEnabled(False)
        self.bt_passo.clicked.connect(lambda: self.passo_a_passo())
        v.addWidget(self.bt_passo)
        v.addWidget(self.tb_est)
        d_bar = self._dock("Barra selecionada", w2, Qt.RightDockWidgetArea)
        self.tabifyDockWidget(d_mod, d_bar)
        d_mod.raise_()

        self.txt_log = QPlainTextEdit()
        self.txt_log.setReadOnly(True)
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

    def log(self, txt: str):
        self.txt_log.appendPlainText(txt)
        self.statusBar().showMessage(txt.splitlines()[0] if txt else "", 30000)   # última mensagem numa linha

    def _titulo(self):
        nome = self.proj.arquivo.name if self.proj else "sem modelo"
        self.setWindowTitle(f"{'*' if self.modificado else ''}{nome} — OpenFriM {VERSAO}")

    # ---- arquivo -----------------------------------------------------------------------------------------------
    def _descartar_ok(self) -> bool:
        if not self.modificado or self.vista.iren is None:
            return True
        from interface.pt import perguntar
        r = perguntar(self, "Modelo alterado", "Salvar as alterações antes?",
                      QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save)
        if r == QMessageBox.Save:
            return self.salvar() is not None
        return r == QMessageBox.Discard

    def novo(self, modelo: str = "branco", valores: dict | None = None):
        """Modelo novo em branco ou pronto (nucleo/modelos_prontos: viga, treliça, pórtico, prédio, galpão)."""
        if not self._descartar_ok():
            return
        from nucleo import modelos_prontos as MP
        m = MP.gerar(modelo, valores)
        if m is None:
            self._carregar(Projeto.novo())
            self.editor.abas.setCurrentIndex(2)                # começa pelas seções
            self.log("Modelo novo: defina seções, depois barras (por coordenadas), apoios, cargas e combinações.")
            return
        base = Projeto.novo()
        self._carregar(Projeto(base.arquivo, base.pasta_trabalho, m))
        self.modificado = True
        self._titulo()
        self.log(f"Modelo pronto — {MP.POR_CHAVE[modelo].nome}: {len(m.juntas)} nós, {len(m.barras)} barras, "
                 f"{len(m.restricoes)} apoios, padrões {', '.join(m.padroes)} e combinação COMB1. Rode a análise (F5) "
                 "ou ajuste o que quiser.")

    def novo_assistente(self):
        """Arquivo › Novo (Ctrl+N): escolher em branco ou um modelo pronto, como o New Model do SAP2000."""
        from interface.novo_modelo_ui import DialogoNovo
        if not self._descartar_ok():
            return
        d = DialogoNovo(self, self.cfg.value("novo/ultimo", "branco") or "branco")
        if d.exec() != QDialog.Accepted:
            return
        chave = d.modelo().chave
        self.cfg.setValue("novo/ultimo", chave)
        self.modificado = False                                # já confirmou o descarte acima
        self.novo(chave, d.valores())

    def _pedir_arquivo(self):
        if not self._descartar_ok():
            return
        arq, _ = QFileDialog.getOpenFileName(self, "Modelo do SAP2000 ou do OpenFriM",
                                             self.cfg.value("pasta", ""),
                                             "Modelos (*.$2k *.s2k *.sdb *.sldprt *.igs *.iges);;SAP2000 texto (*.$2k *.s2k);;"
                                             "SAP2000 binário — precisa do SAP2000 instalado (*.sdb);;"
                                             "Peça soldada do SOLIDWORKS — precisa do SOLIDWORKS (*.sldprt);;"
                                             "Linhas IGES do SOLIDWORKS (*.igs *.iges)")
        if arq:
            self.abrir(arq)

    def importar_iges(self, arq: str | None = None, secao: str | None = None, grupos: list[int] | None = None,
                      tol: float | None = None) -> list[int]:
        """Linhas de um IGES exportado do SOLIDWORKS → barras. Um diálogo mostra os esboços do arquivo (o usuário
        marca quais são membros estruturais), o perfil e a tolerância de ligação das pontas."""
        from nucleo.iges import ler_linhas
        from nucleo.modelador import catalogo, importar_linhas, secao_catalogo
        if not self.proj:
            self._carregar(Projeto.novo())
        if arq is None:
            arq, _ = QFileDialog.getOpenFileName(self, "Linhas IGES (SOLIDWORKS: Salvar como › IGES, com esboços)",
                                                 self.cfg.value("pasta", ""), "IGES (*.igs *.iges)")
            if not arq:
                return []
        linhas, info = ler_linhas(arq)
        if not linhas:
            QMessageBox.warning(self, "IGES sem linhas",
                                "Nenhuma linha no arquivo. No SOLIDWORKS: Salvar como › IGES › Opções › marque "
                                "'Exportar entidades de esboço' (os esboços dos membros estruturais viram linhas).")
            return []
        if secao is None or grupos is None or tol is None:
            esc = DialogoIGES(self, Path(arq).name, info["grupos"], linhas, self._perfis_disponiveis(),
                              self.editor.cb_secao_nova.currentText())
            if not esc.exec():
                return []
            grupos, secao, tol = esc.resultado()
        sel = sorted({i for g in grupos for i in info["grupos"][g]["linhas"]}) if info["grupos"] else \
            list(range(len(linhas)))
        m = self.proj.sap
        if secao not in m.secoes:
            if secao not in catalogo():
                QMessageBox.warning(self, "Perfil", f"Perfil '{secao}' não existe no modelo nem no catálogo.")
                return []
            m.secoes[secao] = secao_catalogo(secao, "A36" if "A36" in m.materiais else next(iter(m.materiais)))
        novas = importar_linhas(m, [linhas[i] for i in sel], secao, tol=tol)
        from nucleo.esboco import registrar_importadas
        n_esb = registrar_importadas(m, linhas, info["grupos"], set(sel), secao, tol, f"IGES {Path(arq).stem}")
        self.log(f"IGES {Path(arq).name}: {len(sel)} linha(s) de {len(grupos or [])} esboço(s) → {len(novas)} barras "
                 f"({secao}, tolerância {tol:g} mm). {n_esb} linha(s) entraram no esboço: em Esboço › Membro "
                 f"estrutural dá para trocar o perfil de cada linha ou transformar as outras em barra.")
        self.editor.recarregar()
        self._modelo_mudou()
        self.desenhar(resetar_camera=True)
        return novas

    def importar_sw(self, arq: str | None = None, novo: bool = False, dados: dict | None = None, tol: float = 1.0):
        """Peça soldada do SOLIDWORKS → barras com o perfil, o material, o ângulo e o ponto de inserção de cada
        membro estrutural (nucleo.sw_com lê pelo SOLIDWORKS; nucleo.leitor_sw converte). novo: modelo novo (Abrir);
        senão, entra no modelo aberto (como o IGES). dados: já lidos (sem SOLIDWORKS — testes)."""
        import os
        from nucleo import sw_com
        if arq is None and dados is None:
            arq, _ = QFileDialog.getOpenFileName(self, "Peça soldada do SOLIDWORKS (membros estruturais)",
                                                 self.cfg.value("pasta", ""), "Peça do SOLIDWORKS (*.sldprt)")
            if not arq:
                return None
        self._sw_novo, self._sw_arq, self._sw_tol = novo, arq, tol
        if dados is not None:
            return self._sw_lido(dados)
        if not sw_com.disponivel():
            QMessageBox.warning(self, "SOLIDWORKS", "O SOLIDWORKS não está instalado nesta máquina. Alternativa: "
                                "no SOLIDWORKS, Salvar como › IGES com os esboços e use Importar linhas IGES.")
            return None
        self.cfg.setValue("pasta", str(Path(arq).parent))
        pid = int(os.environ["OPENFRIM_SW_PID"]) if os.environ.get("OPENFRIM_SW_PID") else None
        self.log(f"Lendo {Path(arq).name} pelo SOLIDWORKS (só leitura; a peça não é alterada)…")
        self._em_segundo_plano(sw_com.ler_peca, self._sw_lido, arq, pid)
        return None

    def _sw_lido(self, dados: dict):
        from nucleo import leitor_sw
        arq = self._sw_arq or dados.get("arquivo", "")
        if self._sw_novo or not self.proj:
            proj = Projeto.novo(Path(arq).parent / f"{Path(arq).stem} - opensees" if arq else None)
            if arq:
                proj.arquivo = Path(arq).with_suffix(".$2k")
            self._carregar(proj)
        m = self.proj.sap
        r = leitor_sw.aplicar(m, dados, tol=self._sw_tol)
        nm = len(dados.get("membros", []))
        self.log(f"SOLIDWORKS {Path(arq).name}: {nm} membro(s) estrutural(is) → {len(r['barras'])} barra(s); "
                 f"perfis {', '.join(r['secoes']) or '—'}; material {', '.join(r['materiais']) or '—'}. Ângulo e "
                 "ponto de inserção de cada barra lidos do sólido.")
        for a in r["avisos"]:
            self.log("Aviso (SOLIDWORKS): " + a)
        if self._sw_novo:
            self.modificado = True
            self._titulo()
            self.log(f"Salvar (Ctrl+S) grava {self.proj.arquivo.name}; a peça do SOLIDWORKS não é alterada.")
        self.editor.recarregar()
        self._modelo_mudou()
        self.desenhar(resetar_camera=True)
        return r

    def _perfis_disponiveis(self) -> list[str]:
        from nucleo.modelador import catalogo
        do_modelo = list(self.proj.sap.secoes) if self.proj else []
        return do_modelo + [p for p in sorted(catalogo(), key=EditorModelo._ordem_perfil) if p not in do_modelo]

    def _pedir_exe(self):
        arq, _ = QFileDialog.getOpenFileName(self, "OpenSees.exe", "", "OpenSees (OpenSees*.exe)")
        if arq:
            definir_opensees(arq)
            self.cfg.setValue("opensees_exe", arq)
            self.log(f"OpenSees: {arq}")

    def abrir(self, arquivo: str):
        from PySide6.QtWidgets import QApplication
        if str(arquivo).lower().endswith(".sldprt"):       # peça soldada: modelo novo com os membros dela
            return self.importar_sw(arquivo, novo=True)
        if str(arquivo).lower().endswith((".igs", ".iges")):   # linhas IGES: modelo novo com as barras delas
            self.novo()
            return self.importar_iges(arquivo)
        sdb = str(arquivo).lower().endswith(".sdb")
        if sdb:
            self.log("Abrindo o .sdb numa instância própria e oculta do SAP2000 (a sua não é tocada)…")
            QApplication.setOverrideCursor(Qt.WaitCursor)
            QApplication.processEvents()
        try:
            proj = Projeto.abrir(arquivo)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Erro ao ler o modelo", str(e))
            return
        finally:
            if sdb:
                QApplication.restoreOverrideCursor()
        self.cfg.setValue("pasta", str(Path(arquivo).parent))
        if sdb:                                            # o projeto é gravado em texto ao lado do .sdb
            proj.arquivo = Path(arquivo).with_suffix(".$2k")
            proj.pasta_trabalho = proj.arquivo.parent / f"{proj.arquivo.stem} - opensees"
        self._carregar(proj)
        m = proj.sap
        rot = len(m.rotulos.get("juntas", {})) + len(m.rotulos.get("barras", {}))
        self.log(f"Lido do SAP2000: {len(m.juntas)} nós, {len(m.barras)} barras, {len(m.secoes)} seções, "
                 f"{len(m.padroes)} padrões, {len(m.casos)} casos, {len(m.combos)} combinações "
                 f"(unidades do arquivo: {m.unidades_origem}; convertidas para N, mm"
                 + (f"; {rot} nome(s) de nó/barra em texto mantidos" if rot else "") + ").")
        if sdb:
            self.modificado = True
            self._titulo()
            self.log(f"Salvar (Ctrl+S) grava {proj.arquivo.name}; o .sdb original não é alterado.")
        for a in m.avisos:
            self.log("Aviso da importação: " + a)
        if m.avisos:
            cx = QMessageBox(QMessageBox.Information, "Importação do SAP2000",
                             "O modelo foi lido. O que o programa não representa:\n\n• " + "\n• ".join(m.avisos),
                             QMessageBox.Ok, self)
            cx.setModal(False)
            cx.show()
            self._aviso_importacao = cx

    def exportar_sap(self, arq: str | None = None) -> Path | None:
        """Arquivo para o SAP2000 com perfis, padrões, casos, cargas e combinações: .sdb (gerado pelo SAP2000
        instalado, numa instância própria e oculta) ou .$2k (texto; File › Open no SAP2000)."""
        from PySide6.QtWidgets import QApplication
        from nucleo.modelador import exportar_sap
        from nucleo.sap_api import disponivel
        if not self.proj:
            return None
        if arq is None:
            sug = str(self.proj.arquivo.with_suffix(".sdb" if disponivel() else ".$2k"))
            filtros = ("SAP2000 binário (*.sdb);;SAP2000 texto (*.$2k *.s2k)" if disponivel()
                       else "SAP2000 texto (*.$2k *.s2k)")
            arq, _ = QFileDialog.getSaveFileName(self, "Exportar para o SAP2000", sug, filtros)
            if not arq:
                return None
        sdb = str(arq).lower().endswith(".sdb")
        if sdb:
            self.log("Gerando o .sdb numa instância própria e oculta do SAP2000…")
            QApplication.setOverrideCursor(Qt.WaitCursor)
            QApplication.processEvents()
        try:
            p = exportar_sap(self.proj.sap, arq) if sdb else exportar_sap(__import__("copy").deepcopy(self.proj.sap), arq)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Erro ao exportar", str(e))
            return None
        finally:
            if sdb:
                QApplication.restoreOverrideCursor()
        m = self.proj.sap
        self.log(f"Exportado para o SAP2000: {p} — {len(m.juntas)} nós, {len(m.barras)} barras, {len(m.secoes)} "
                 f"seções (AISC pela biblioteca AISC16M; demais com modificadores que reproduzem o catálogo), "
                 f"{len(m.padroes)} padrões, {len(m.combos)} combinações.")
        return p

    def _carregar(self, proj: Projeto):
        self._rot_desloc, self._rotulos_vista = {}, []           # valores arrastados: do modelo anterior não
        self.esb.historico.clear()
        self.esb.refazer.clear()
        if self.esb.ativo or self.esb.membro:              # outro modelo: fecha o esboço sem mexer no novo
            self.esb.ativo = self.esb.membro = False
            self.esb.sel, self.esb.ini, self.esb.plano = [], None, None
            self.canto.mostrar(None)
            self.pilha.setCurrentIndex(0)
        self.proj = proj
        self.aisc, self.figuras, self.barra_sel, self.modificado = {}, [], None, False
        self.editor.definir_modelo(proj.sap)
        self.destaque = None
        self.fechar_pm(redesenhar=False)
        self.arvore.carregar(proj.sap)
        self._arvore_resultados()
        self._lim_camera = self._limites()
        self._lista_combos()
        self._info()
        self._titulo()
        self.desenhar(resetar_camera=True)

    def salvar(self, como: bool = False) -> Path | None:
        if not self.proj:
            return None
        arq = None
        if como or (not self.proj.arquivo.exists() and self.proj.arquivo.name == "sem título.$2k"):
            arq, _ = QFileDialog.getSaveFileName(self, "Salvar modelo", str(self.proj.arquivo),
                                                 "SAP2000 texto (*.$2k)")
            if not arq:
                return None
        p = self.proj.salvar(arq)
        self.modificado = False
        self._titulo()
        self.log(f"Modelo salvo: {p}  (o mesmo arquivo abre no SAP2000: File › Import › SAP2000 .s2k)")
        return p

    def _lista_combos(self):
        atual = self.cb_combo.currentText()
        from nucleo.conversor_sap import combos_analisaveis
        nomes = combos_analisaveis(self.proj.sap) + [p for p in self.proj.sap.padroes if p not in self.proj.sap.combos]
        self.cb_combo.blockSignals(True)
        self.cb_combo.clear()
        self.cb_combo.addItems(nomes)
        if atual in nomes:
            self.cb_combo.setCurrentText(atual)
        self.cb_combo.blockSignals(False)

    def _info(self):
        m = self.proj.sap
        err = validar(m)
        txt = (f"{len(m.juntas)} nós, {len(m.barras)} barras, {len(m.secoes)} seções, {len(m.padroes)} padrões, "
               f"{len(m.combos)} combinações.")
        if err:
            txt += "<br><span style='color:#c62828'>Falta para rodar: " + "; ".join(err[:4]) + "</span>"
        self.lb_info.setText(txt)

    def _modelo_mudou(self):
        self.proj.atualizar()
        self.arvore.carregar(self.proj.sap)
        self._arvore_resultados()
        self.aisc = {}
        self._atualizar_painel_resultados()
        self.modificado = True
        self._lista_combos()
        self._info()
        self._titulo()
        lim = self._limites()
        if lim != self._lim_camera:                       # modelo cresceu/mudou de extensão: reenquadra
            self._lim_camera = lim
            self._sem_camera = True
        self._rodada_mudou()

    def _limites(self):
        if not self.proj or not self.proj.sap.juntas:
            return None
        P = np.array(list(self.proj.sap.juntas.values()))
        return tuple(np.round(np.r_[P.min(axis=0), P.max(axis=0)], 1))

    # ---- análise -----------------------------------------------------------------------------------------------
    def _em_segundo_plano(self, func, ao_terminar, *args, **kw):
        th = QThread(self)
        tr = Trabalho(func, *args, **kw)
        tr.moveToThread(th)
        th.started.connect(tr.executar)
        tr.terminou.connect(ao_terminar)
        tr.falhou.connect(lambda t: (self.log(t), QMessageBox.warning(self, "Erro", t.strip().splitlines()[-1])))
        for s in (tr.terminou, tr.falhou):
            s.connect(th.quit)
        th.finished.connect(lambda: (self._liberar(True), self._threads.remove((th, tr))))
        self._threads.append((th, tr))
        self._liberar(False)
        th.start()

    def _liberar(self, sim: bool):
        self.ac_rodar.setEnabled(sim)
        self.ac_aisc.setEnabled(sim)
        self.ac_comparar.setEnabled(sim)
        self.editor.setEnabled(sim and self.proj is not None)

    def _pode_rodar(self) -> bool:
        if not self.proj:
            return False
        err = validar(self.proj.sap)
        if err:
            QMessageBox.warning(self, "Modelo incompleto", "\n".join(err))
            return False
        return True

    def rodar(self, escolher=None):
        """Rodar (F5): diálogo com as combinações para marcar (uma ou várias), a análise, o motor e o botão que cria
        os casos L1, L2, L3… (combinações das cargas). escolher(diálogo) → bool: testes (sem exec)."""
        from interface.analise_ui import DialogoAnalise
        if not self._pode_rodar():
            return None
        d = DialogoAnalise(self, self.proj, ANALISES, self.cb_analise.currentData(), self.cb_motor.currentData(),
                           self.cb_combo.currentText())
        ok = escolher(d) if escolher is not None else d.exec() == QDialog.Accepted
        if d.criados:
            self.log(f"Casos criados: {', '.join(d.criados)}")
            self.editor.recarregar()
            self._modelo_mudou()
        if not ok or not d.escolhidas:
            return None
        cs, a, m = d.escolhidas, d.cb_analise.currentData(), d.cb_motor.currentData()
        self.cb_analise.setCurrentIndex(max(0, self.cb_analise.findData(a)))
        self.cb_motor.setCurrentIndex(max(0, self.cb_motor.findData(m)))
        self.log(f"Rodando {', '.join(cs)} — {ANALISES[a]} ({d.cb_motor.currentText()})…")
        self._em_segundo_plano(self._rodar_varias, self._rodaram, cs, a, m)
        return cs

    def _rodar_varias(self, combos, analise, motor):
        """Uma rodada por combinação (thread de fundo); a que falhar não para as outras."""
        out = []
        for c in combos:
            try:
                out.append(self.proj.rodar(c, analise, motor))
            except Exception as e:  # noqa: BLE001 — registra e segue
                out.append((c, f"{type(e).__name__}: {e}"))
        return out

    def _rodaram(self, rods):
        boas = [r for r in rods if not isinstance(r, tuple)]
        for r in rods:
            if isinstance(r, tuple):
                self.log(f"{r[0]}: ERRO — {r[1]}")
            else:
                self._rodou(r, redesenhar=False)
        if boas:
            self.cb_combo.setCurrentText(boas[0].combo)           # mostra a 1ª; as outras pela caixa de combinação
            vista = {"flamb": "Modo de flambagem", "inel2": "Deformada"}.get(boas[0].analise, "Deformada")
            self._rodada_mudou()
            self.cb_vista.setCurrentText(vista)
        if len(rods) > 1:
            self.log(f"{len(boas)} de {len(rods)} combinação(ões) rodada(s) — troque a combinação na barra para ver "
                     "cada resultado")
        if boas:
            self._ir_para_resultados()
        self.desenhar()

    # ---- escolher o resultado (aba 5 Resultados, pasta Resultados da árvore, lista Mostrar da Exibição) --------
    CATEGORIA = {"Deformada": "desloc", "Razão (norma)": "razao", "Modelo (seções)": "modelo"}

    def categoria(self, vista: str) -> str:
        if vista.startswith("Esforço"):
            return "esforco"
        if vista in TENSAO_VISTA:
            return "tensao"
        return self.CATEGORIA.get(vista, "")

    def mostrar_resultado(self, vista: str) -> None:
        """Botões da aba 5 / pasta Resultados: troca o que a vista mostra (sem análise: avisa)."""
        if not self.proj:
            return
        precisa = vista not in ("Modelo (seções)", "Razão (norma)")
        if precisa and self.rodada() is None:
            self.log("Sem resultado para esta combinação — rode a análise (aba 4, Rodar / F5).")
            self.barra_estado("Rode a análise (F5) para ver deslocamentos, esforços e tensões", cor="#c62828")
        self.cb_vista.setCurrentText(vista)
        self._resultado_mudou()

    def _resultado_mudou(self):
        v = self.cb_vista.currentText()
        cat = self.categoria(v)
        for k, a in getattr(self, "ac_res", {}).items():
            a.setChecked(k == cat)
        self._arvore_resultados()

    def _arvore_resultados(self):
        if not self.proj or not hasattr(self, "arvore"):
            return
        combos = self.combos_rodados() if hasattr(self, "cb_analise") else []
        if not combos:
            self.arvore.resultados(None, [])
            return
        rod = self.rodada()
        tit = f"Resultados — {self.cb_combo.currentText()}" + (f" ({ANALISES[rod.analise]})" if rod else " (sem análise)")
        grupos = [("", [("Deslocamentos (deformada)", "Deformada")]),
                  ("Esforços", [(v.replace("Esforço ", ""), v) for v in VISTAS if v.startswith("Esforço")]),
                  ("Tensões", [(v.replace("Tensão de ", "").replace("Tensão ", "").capitalize(), v) for v in TENSAO_VISTA])]
        if getattr(self, "aisc", None):
            grupos.append(("", [("Razão (norma)", "Razão (norma)")]))
        self.arvore.resultados(tit, grupos, self.cb_vista.currentText())

    def _ir_para_resultados(self):
        """Depois de rodar: aba 5 Resultados à vista e a dica de onde trocar o resultado."""
        if getattr(self, "cm", None) is not None and "5 Resultados" in self.cm.paginas:
            self.cm.mostrar("5 Resultados")
        self._resultado_mudou()
        self._atualizar_painel_resultados()
        self.mostrar_aba("Resultados")
        self.log("Resultados: troque entre Deslocamentos, Esforços (P, V, T, M) e Tensões na aba 5 Resultados "
                 "(ou na pasta Resultados da árvore).")

    def abrir_filtro(self):
        d = self._docks.get("Exibição")
        if d is not None:
            d.show()
            d.raise_()
        self.filtro.setChecked(True)

    def _rodou(self, rod, redesenhar: bool = True):
        txt = f"{rod.combo} — {ANALISES[rod.analise]}: {len(rod.passos)} passo(s), {rod.segundos:.1f} s"
        if rod.analise == "flamb":
            txt += "; λ = " + ", ".join(f"{l:.2f}" for l, _ in rod.modos)
        if rod.analise == "inel2":
            txt += f"; fator final {rod.final.fator_carga:.2f}; carga limite (20 %) {rod.fator_limite():.2f}"
        self.log(txt)
        for a in getattr(rod, "avisos", []):
            self.log("  atenção: " + a)
        if not redesenhar:
            return
        vista = {"flamb": "Modo de flambagem", "inel2": "Deformada"}.get(rod.analise, "Deformada")
        self._rodada_mudou()
        self.cb_vista.setCurrentText(vista)
        self._ir_para_resultados()
        self.desenhar()

    def verificar(self, escolher=None):
        """Verificar norma (F6): diálogo para escolher a norma e o método; Verificar grava a escolha no modelo (como a
        aba Norma, que preenche o que a norma define) e roda. escolher(janela, modelo) → (norma, método) | None."""
        if not self._pode_rodar():
            return
        if escolher is None:
            from interface.comparar_ui import DialogoVerificar

            def escolher(pai, sap):
                d = DialogoVerificar(pai, sap)
                return (d.norma(), d.metodo()) if d.exec() == QDialog.Accepted else None
        r = escolher(self, self.proj.sap)
        if not r:
            return
        norma, metodo = r
        ed = self.editor
        if norma != norma_do_modelo(self.proj.sap):
            ed.cb_norma.setCurrentText(norma)                      # dispara o preenchimento da aba Norma
        if metodo and ed.cb_metodo.currentText() != metodo:
            ed.cb_metodo.setCurrentText(metodo)
        ed._metodo()
        m = self.cb_motor.currentData()
        self.log(f"Verificação {norma_do_modelo(self.proj.sap)} — 1ª ordem em {len(self.proj.combos_aco())} combinações de resistência…")
        self._em_segundo_plano(self.proj.verificar_aisc, self._verificou, "1a", True, m)

    def comparar_normas(self, normas: list[str] | None = None, fonte: str = "norma", mostrar: bool = True):
        """Verifica por cada norma escolhida e mostra o parecer comparativo (Shift+F6)."""
        from interface.comparar_ui import DialogoNormas
        from nucleo.comparacao import verificar_normas
        if not self._pode_rodar():
            return
        if normas is None:
            d = DialogoNormas(self, self.proj.sap)
            if d.exec() != QDialog.Accepted:
                return
            normas, fonte = d.normas(), d.fonte()
        if not normas:
            return
        self._mostrar_parecer = mostrar
        self.log(f"Comparando {len(normas)} norma(s): {', '.join(normas)}…")
        self._em_segundo_plano(verificar_normas, self._comparou, self.proj, normas, "1a",
                               self.cb_motor.currentData(), fonte)

    def _comparou(self, res):
        from interface.comparar_ui import DialogoParecer
        self.comparacao = res
        # vista colorida pela norma que governa em cada barra
        gov = {t["barra"]: res["normas"][t["governa"]]["barras"][t["barra"]] for t in res["tabela"]}
        if gov:
            self._verificou(gov)
        for lin in res["parecer"]:
            self.log(lin)
        self.editor.recarregar()                                     # combinações geradas aparecem na aba
        if getattr(self, "_mostrar_parecer", True):
            DialogoParecer(self, res).exec()

    def _verificou(self, aisc):
        self.aisc = aisc
        self._atualizar_painel_resultados()
        pior = max(aisc.items(), key=lambda kv: kv[1]["razao"])
        n_falha = sum(r["razao"] > 1 for r in aisc.values())
        self.log(f"{pior[1].get('norma') or norma_do_modelo(self.proj.sap)}: maior razão {pior[1]['razao']:.3f} na barra {pior[0]} ({pior[1]['secao']}, "
                 f"{pior[1]['combo']}, {pior[1]['eq']}); {n_falha} barra(s) acima de 1,0")
        self.cb_vista.setCurrentText("Razão (norma)")
        self.desenhar()

    def rodada(self):
        if not self.proj:
            return None
        return self.proj.rodadas.get((self.cb_combo.currentText(), self.cb_analise.currentData()))

    def _rodada_mudou(self):
        self._arvore_resultados()
        rod = self.rodada()
        self.cb_modo.blockSignals(True)
        self.cb_modo.clear()
        for k, (lam, _) in enumerate(rod.modos if rod else []):
            self.cb_modo.addItem(f"{k + 1}: λ = {lam:.2f}")
        self.cb_modo.blockSignals(False)
        self.sl_passo.blockSignals(True)
        n = len(rod.passos) if rod else 1
        self.sl_passo.setRange(0, n - 1)
        ini = n - 1
        if rod and rod.analise == "inel2":              # abre na carga limite, não no colapso final
            lim = rod.fator_limite()
            ini = int(np.argmin([abs(r.fator_carga - lim) for r in rod.passos]))
        self.sl_passo.setValue(ini)
        self.sl_passo.blockSignals(False)
        self._atualizar_painel_resultados()
        self.desenhar()

    def _atualizar_painel_resultados(self):
        """Aba Resultados do painel Modelo: nós (deslocamento, reação) e barras (cargas, esforços, razão)."""
        if not hasattr(self, "res_painel"):
            return
        rod = self.rodada() if self.proj else None
        if rod is None:
            self.res_painel.limpar("Sem resultado para esta combinação — rode a análise (F5) para ver os dados "
                                   "dos nós e das barras.")
            return
        try:
            self.res_painel.atualizar(self.proj, rod, self.sl_passo.value(), getattr(self, "aisc", None),
                                      f"<b>{rod.combo}</b> — {ANALISES[rod.analise]}")
        except Exception as e:                                   # painel auxiliar nunca derruba a vista
            self.res_painel.limpar(f"Não foi possível montar a tabela: {e}")
        if getattr(self, "barra_sel", None) is not None:
            self.res_painel.selecionar_barra(self.barra_sel)

    def _no_escolhido(self, j: int):
        if not self.proj or j not in self.proj.sap.juntas:
            return
        x, y, z = self.proj.sap.juntas[j]
        self.statusBar().showMessage(f"Nó {self.proj.sap.nome_junta(j)}: X = {x:.0f}, Y = {y:.0f}, Z = {z:.0f} mm", 8000)

    # ---- câmera ------------------------------------------------------------------------------------------------
    NOMES_VISTA = {"iso": "*Isométrica", "xy": "*Superior", "xz": "*Frontal", "yz": "*Direita", "esboco": "*Normal a"}

    def nome_vista(self) -> str:
        return self.NOMES_VISTA.get(self._camera, "")

    def camera(self, qual: str, pl=None):
        pl = pl if pl is not None else self.vista
        if qual == "esboco":                              # normal ao plano do esboço (ou 3D se saiu do esboço)
            if self.esb.ativo and self.esb.plano is not None:
                self.esb.camera_normal(pl)
                return
            qual = "iso"
        if qual in ("isometrica", "perspectiva"):           # imagens do relatório (não mudam a câmera da tela)
            pl.view_isometric()
            if qual == "perspectiva":                     # oblíqua, de outro lado e mais baixa, com perspectiva
                pl.camera.Azimuth(70)
                pl.camera.Elevation(-15)
                pl.camera.OrthogonalizeViewUp()
                pl.disable_parallel_projection()
            else:
                pl.enable_parallel_projection()
            self.enquadrar(pl, render=False)
            pl.camera.zoom(1.1)
            pl.render()
            return
        self._camera = qual
        {"iso": pl.view_isometric, "xy": pl.view_xy, "xz": pl.view_xz, "yz": pl.view_yz}[qual]()
        if qual != "iso":
            pl.enable_parallel_projection()
        else:
            pl.disable_parallel_projection()
        self.enquadrar(pl, render=False)
        pl.camera.zoom(1.15 if qual == "iso" else 1.0)
        pl.render()

    def enquadrar(self, pl=None, render=True):
        """Ajustar à tela (Zoom to Fit do SW): enquadra o modelo sem mudar a direção da vista."""
        pl = pl if pl is not None else self.vista
        if self.proj and self.proj.sap.juntas:          # enquadra o modelo (rótulos e setas não contam)
            P = np.array(list(self.proj.sap.juntas.values()))
            folga = 0.08 * self._tam()
            lo, hi = P.min(axis=0) - folga, P.max(axis=0) + folga
            pl.reset_camera(bounds=(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
        else:
            pl.reset_camera()
        if render:
            pl.render()

    # ---- desenho -----------------------------------------------------------------------------------------------
    def _tam(self) -> float:
        P = np.array(list(self.proj.sap.juntas.values())) if self.proj.sap.juntas else np.zeros((1, 3))
        return float(max(np.ptp(P, axis=0).max(), 1000.0))

    def _fonte(self) -> int:
        return int(self.sp_fonte.value())

    def _cores(self) -> dict:
        from interface import tema as T
        return T.cores(self._tema_render or getattr(self, "tema", None))

    def definir_tema(self, nome: str) -> None:
        """Tema claro/escuro: janelas, vista 3D e textos; fica salvo para a próxima vez."""
        from interface import tema as T
        self.tema = T.valido(nome)
        self.cfg.setValue("tema", self.tema)
        T.aplicar_qt(QApplication.instance(), self.tema)
        if getattr(self, "ac_escuro", None) is not None:
            self.ac_escuro.blockSignals(True)
            self.ac_escuro.setChecked(self.tema == "escuro")
            self.ac_escuro.blockSignals(False)
        for pl in self._vistas():
            T.fundo_vista(pl, self.tema)
        if self.proj:
            self.desenhar()
        self.log(f"Tema {T.cores(self.tema)['nome'].lower()}.")

    def _vistas(self) -> list:
        return [self.vista] + ([self.vista2.pl] if getattr(self, "vista2", None) is not None else [])

    def _rotulos(self, pl, pts, textos, cor=None, fundo=None, tam=None, fonte="Arial", fora=False, arrastavel=False):
        """fora = valores afastados da estrutura com linha de chamada; arrastavel = valores do resultado, que o
        usuário pode puxar com o mouse (a posição fica guardada por resultado e ponto; linha fina até a origem)."""
        c = self._cores()
        cor, fundo = cor or c["texto"], fundo or c["rotulo_fundo"]
        if arrastavel and pl is self.vista:
            self._rotulos_vista = []
        if len(pts) and (fora or arrastavel):
            pts = np.asarray(pts, float)
            vista = self.cb_vista.currentText()
            desl = getattr(self, "_rot_desloc", {})
            off = self._afastamentos(pl, pts) if fora else np.zeros_like(pts)
            pos = pts.copy()
            for k, p0 in enumerate(pts):
                d = desl.get((vista, self._chave_rot(p0)))
                pos[k] = p0 + (np.asarray(d) if d is not None else off[k])
            mov = np.linalg.norm(pos - pts, axis=1) > 1e-9
            if mov.any():
                seg = np.empty((2 * int(mov.sum()), 3))
                seg[0::2], seg[1::2] = pts[mov], pos[mov]
                pl.add_mesh(pv.line_segments_from_points(seg), color=cor, line_width=1, pickable=False,
                            name="rotulos_chamada")
            if arrastavel and pl is self.vista:
                self._rotulos_vista = [(self._chave_rot(p0), p0, pos[k]) for k, p0 in enumerate(pts)]
            pts = pos
        if len(pts):
            pl.add_point_labels(np.asarray(pts, float), list(textos), font_size=tam or self._fonte(), text_color=cor,
                                font_family=fonte.lower(),
                                shape_color=fundo, shape_opacity=0.75, point_size=0, show_points=False,
                                always_visible=True, margin=2, pickable=False)

    @staticmethod
    def _chave_rot(p) -> tuple:
        return tuple(round(float(v), 1) for v in p)

    def _afastamentos(self, pl, pts) -> np.ndarray:
        """Deslocamento de cada valor para fora da estrutura: no plano da tela, a partir do centro do modelo."""
        cam = pl.camera
        frente = np.subtract(cam.focal_point, cam.position)
        frente = frente / (np.linalg.norm(frente) or 1.0)
        cima = np.asarray(cam.up, float)
        cima = cima - frente * np.dot(cima, frente)
        cima = cima / (np.linalg.norm(cima) or 1.0)
        centro = pts.mean(axis=0)
        dist = 0.07 * self._tam()
        out = np.zeros_like(pts)
        for k, p in enumerate(pts):
            d = p - centro
            d = d - frente * np.dot(d, frente)                     # só o que aparece na tela
            n = np.linalg.norm(d)
            out[k] = (d / n if n > 1e-6 * self._tam() else cima) * dist
        return out

    def _rotulo_sob(self, x, y, raio=14):
        """Índice do valor (arrastável) sob o cursor, em pixels da tela."""
        ren = self.vista.renderer
        melhor, dmin = None, raio
        for k, (_, _, pos) in enumerate(getattr(self, "_rotulos_vista", [])):
            ren.SetWorldPoint(*pos, 1.0)
            ren.WorldToDisplay()
            dx, dy, _ = ren.GetDisplayPoint()
            dd = ((dx - x) ** 2 + (dy - y) ** 2) ** 0.5
            if dd < dmin:
                melhor, dmin = k, dd
        return melhor

    def _mundo_na_tela(self, x, y, ref):
        """Ponto 3D sob o pixel (x, y), na mesma profundidade de ref."""
        ren = self.vista.renderer
        ren.SetWorldPoint(*ref, 1.0)
        ren.WorldToDisplay()
        z = ren.GetDisplayPoint()[2]
        ren.SetDisplayPoint(x, y, z)
        ren.DisplayToWorld()
        w = ren.GetWorldPoint()
        return np.array(w[:3]) / (w[3] or 1.0)

    def arrastar_rotulo(self, k: int, x, y, soltar: bool = False):
        """Move o valor k para o pixel (x, y) (linha fina até o ponto de origem)."""
        chave, p0, _ = self._rotulos_vista[k]
        if not hasattr(self, "_rot_desloc"):
            self._rot_desloc = {}
        self._rot_desloc[(self.cb_vista.currentText(), chave)] = self._mundo_na_tela(x, y, p0) - p0
        self.desenhar()

    def rotulos_no_lugar(self):
        """Volta todos os valores para a posição automática."""
        self._rot_desloc = {}
        self.desenhar()

    def _maxmin(self, pl, ator, og):
        """Setas no máximo e no mínimo do resultado, com o valor (como no SOLIDWORKS Simulation)."""
        try:
            ds = ator.mapper.dataset
            v = np.asarray(ds.active_scalars, float)
        except Exception:  # noqa: BLE001
            return
        if v is None or not len(v) or not np.isfinite(v).any():
            return
        locs = ds.points if len(v) == ds.n_points else np.asarray(ds.cell_centers().points)
        cam = pl.camera
        frente = np.subtract(cam.focal_point, cam.position)
        frente = frente / (np.linalg.norm(frente) or 1.0)
        cima = np.asarray(cam.up, float) - frente * np.dot(cam.up, frente)
        cima = cima / (np.linalg.norm(cima) or 1.0)
        tam = self._tam()
        h = 0.035 * tam
        cor = self._cores()["texto"]
        pts, txt = [], []
        for nome, k, sinal in (("Máx.", int(np.nanargmax(v)), 1), ("Mín.", int(np.nanargmin(v)), -1)):
            p = np.asarray(locs[k], float)
            d = cima * sinal                                       # máximo com a seta de cima, mínimo de baixo
            pl.add_mesh(pv.Cone(center=p + d * h / 2, direction=-d, height=h, radius=0.3 * h, resolution=16),
                        color="#d50000" if sinal > 0 else "#2962ff", pickable=False, name=f"maxmin_seta_{nome}")
            q = p + d * 2.6 * h
            pl.add_mesh(pv.Line(p + d * h, q), color=cor, line_width=2, pickable=False, name=f"maxmin_linha_{nome}")
            pts.append(q)
            txt.append(f"{nome}: {og.texto(v[k])}")
        pl.add_point_labels(np.array(pts), txt, font_size=self._fonte(), text_color=cor, bold=True,
                            shape_color=self._cores()["rotulo_fundo"], shape_opacity=0.9, show_points=False,
                            always_visible=True, margin=3, pickable=False, name="maxmin_texto")

    @staticmethod
    def _espalhar(pts, valores, dist):
        """Índices em ordem de |valor| decrescente, sem dois rótulos mais perto que dist (evita texto encavalado)."""
        esc = []
        for k in np.argsort(-np.abs(np.asarray(valores))):
            if all(np.linalg.norm(pts[k] - pts[e]) >= dist for e in esc):
                esc.append(k)
        return esc

    def _geo_sap(self):
        """Barras do SAP (sem subdivisão): pontos, pares de índices, ids das barras, ids dos nós."""
        m = self.proj.sap
        ids = sorted(m.juntas)
        idx = {j: k for k, j in enumerate(ids)}
        pts = np.array([m.juntas[j] for j in ids]) if ids else np.zeros((0, 3))
        fs = sorted(m.barras)
        elem = np.array([[idx[m.barras[f]["i"]], idx[m.barras[f]["j"]]] for f in fs], int).reshape(-1, 2)
        return pts, elem, np.array(fs, int), ids

    def _tam_apoio(self, nos) -> tuple[float, float]:
        """(altura do símbolo, quanto descer a ponta): visível ao lado do modelo e, com os perfis em 3D, maior que o
        perfil e começando abaixo dele (o nó fica no eixo da barra)."""
        m = self.proj.sap
        s = 0.055 * self._tam()
        desce = 0.0
        if self._perfis_visiveis():
            alt = [float(m.secoes.get(b["secao"], {}).get("t3", 0) or 0) for b in m.barras.values()
                   if b["i"] in nos or b["j"] in nos]
            if alt:
                s = max(s, 1.3 * max(alt))
                desce = max(alt) / 2
        return s, desce

    def _apoios(self, pl):
        from interface.simbolos_apoio import COR_PREVIA, desenhar_sap as desenhar_apoios
        m = self.proj.sap
        if not m.restricoes:
            return 0
        s, desce = self._tam_apoio(set(m.restricoes))
        em_previa = set(self.pm.nos_selecionados()) if self.pm_ativo and self.pm.modo == "fixacao" else set()
        return desenhar_apoios(pl, [(r, m.juntas[j] - [0, 0, desce]) for j, r in m.restricoes.items()
                                    if j in m.juntas and j not in em_previa], s, nome="apoios")

    def _pontos_fixacao(self, pl):
        """Acessório de fixação aberto: todos os nós aparecem como pontos que dá para escolher (os já fixados em azul),
        e o nó ou a linha sob o cursor fica realçado — como os vértices e arestas no SOLIDWORKS."""
        m = self.proj.sap
        livres = [m.juntas[j] for j in m.juntas if j not in m.restricoes]
        fixos = [m.juntas[j] for j in m.restricoes if j in m.juntas]
        tam = max(8, self._fonte() - 2)
        if livres:
            pl.add_mesh(pv.PolyData(np.array(livres)), color="#37474f", point_size=tam,
                        render_points_as_spheres=True, pickable=False, name="pontos_fixacao")
        if fixos:
            pl.add_mesh(pv.PolyData(np.array(fixos)), color="#1f4e9c", point_size=tam + 2,
                        render_points_as_spheres=True, pickable=False, name="pontos_fixados")
        e = self._pm_sob
        if e is None:
            return
        cor = "#ffab40"
        if isinstance(e, tuple) and e[1] in m.barras:
            b = m.barras[e[1]]
            pts = np.array([m.juntas[b["i"]], m.juntas[b["j"]]])
            pl.add_mesh(self._linhas(pts, np.array([[0, 1]])), color=cor, line_width=9, pickable=False,
                        name="sob_cursor")
            pl.add_mesh(pv.PolyData(pts), color=cor, point_size=tam + 8, render_points_as_spheres=True,
                        pickable=False, name="sob_cursor_pontas")
        elif e in m.juntas:
            pl.add_mesh(pv.PolyData(np.array([m.juntas[e]])), color=cor, point_size=tam + 12,
                        render_points_as_spheres=True, pickable=False, name="sob_cursor")

    def _desenhar_links(self, pl, pares, cor=None, nome="links", largura=3):
        """Links (nós presos sem barra) em traço-tracejado roxo, como no SAP2000; nós no mesmo lugar: anel no nó."""
        from interface.esboco_ui import COR_LINK
        m = self.proj.sap
        cor = cor or COR_LINK
        segs, nulos, n_links = [], [], 0
        for a, b in pares:
            if a not in m.juntas or b not in m.juntas:
                continue
            n_links += 1
            pa, pb = m.juntas[a], m.juntas[b]
            L = float(np.linalg.norm(pb - pa))
            if L < 0.5:
                nulos.append(pa)
                continue
            n = max(3, min(40, int(L / (0.012 * self._tam())) | 1))      # nº ímpar de trechos: começa e acaba cheio
            t = np.linspace(0, 1, n + 1)
            for k in range(0, n, 2):
                segs += [pa + (pb - pa) * t[k], pa + (pb - pa) * t[k + 1]]
        if segs:
            ator = pl.add_mesh(pv.line_segments_from_points(np.array(segs)), color=cor, line_width=largura,
                               pickable=False, name=nome)
            pontas = np.array([m.juntas[x] for a, b in pares if a in m.juntas and b in m.juntas for x in (a, b)])
            ator_p = pl.add_mesh(pv.PolyData(pontas), color=cor, point_size=6 + largura, pickable=False,
                                 render_points_as_spheres=True, name=nome + "_pontas")
            for at in (ator, ator_p):          # por cima dos perfis 3D: link curto fica dentro da alma/mesa
                self._por_cima(pl, at)
        if nulos:
            pl.add_mesh(pv.PolyData(np.array(nulos)), color=cor, point_size=14 + largura, render_points_as_spheres=False,
                        style="points", pickable=False, name=nome + "_nulos")
        return n_links

    @staticmethod
    def _camada_sobre(pl):
        """Renderer da camada de cima (mesma câmera): o que vai nele aparece sempre, mesmo dentro de um perfil 3D."""
        import vtk
        ov = getattr(pl, "_ofm_sobre", None)
        cam = pl.renderer.GetActiveCamera()
        if ov is None:
            ov = vtk.vtkRenderer()
            ov.SetLayer(1)
            ov.InteractiveOff()
            ov.SetPreserveDepthBuffer(False)
            rw = pl.ren_win
            rw.SetNumberOfLayers(max(2, rw.GetNumberOfLayers()))
            rw.AddRenderer(ov)
            pl._ofm_sobre = ov
        if ov.GetActiveCamera() is not cam:
            ov.SetActiveCamera(cam)
        ov.SetViewport(*pl.renderer.GetViewport())
        return ov

    def _por_cima(self, pl, ator):
        try:
            self._camada_sobre(pl).AddActor(ator)
            pl.renderer.RemoveActor(ator)
        except Exception:  # noqa: BLE001 — só visual: fica na camada normal
            pass

    @staticmethod
    def _limpar_camada_sobre(pl):
        ov = getattr(pl, "_ofm_sobre", None)
        if ov is not None:
            ov.RemoveAllViewProps()

    def _previa_apoio(self, pl):
        """Acessório de fixação aberto: o símbolo do apoio escolhido em verde nos nós selecionados (muda com o tipo)."""
        from interface.simbolos_apoio import COR_PREVIA, desenhar_sap as desenhar_apoios
        m = self.proj.sap
        nos = [j for j in self.pm.nos_selecionados() if j in m.juntas]
        r = self.pm.restricao()
        if not nos or not any(r):
            return 0
        s, desce = self._tam_apoio(set(nos))
        return desenhar_apoios(pl, [(r, m.juntas[j] - [0, 0, desce]) for j in nos], s, cor=COR_PREVIA,
                               nome="previa_apoio", largura=3.0)       # prévia: laranja, mais grossa

    @staticmethod
    def _setas(pl, caudas, vetores, cor, cabeca):
        """Setas finas como no SAP2000: haste em linha + ponta cônica de tamanho fixo."""
        n = len(caudas)
        pontas = caudas + vetores
        hastes = pv.PolyData(np.vstack([caudas, pontas]), lines=np.column_stack(
            [np.full(n, 2), np.arange(n), np.arange(n) + n]).ravel())
        pl.add_mesh(hastes, color=cor, line_width=2, pickable=False)
        u = vetores / np.linalg.norm(vetores, axis=1)[:, None]
        nuvem = pv.PolyData(pontas - u * cabeca / 2)
        nuvem["u"] = u
        cone = pv.Cone(height=cabeca, radius=cabeca * 0.35, resolution=12)
        pl.add_mesh(nuvem.glyph(orient="u", scale=False, geom=cone), color=cor, pickable=False)

    def _numeros(self, pl, pts, elem, fs, ids):
        self._rotulos(pl, pts, [str(j) for j in ids], cor="#6a1b9a", tam=self._fonte() - 2)
        if len(fs):
            self._rotulos(pl, pts[elem].mean(axis=1), [str(f) for f in fs], cor="#1b5e20", tam=self._fonte() - 2)

    def _desenhar_cargas(self, pl, nome, padroes: list[str] | None = None):
        """Setas das cargas nodais e distribuídas: de um padrão, de uma combinação (já multiplicadas pelos fatores)
        ou, com padroes, de vários padrões ao mesmo tempo, cada um com sua cor (legenda). O item escolhido na
        árvore do estudo sai em ciano e mais grosso."""
        m, tam = self.proj.sap, self._tam()
        if padroes is not None:
            casos = [(p, 1.0) for p in padroes if p in m.padroes]
        else:
            from nucleo.conversor_sap import expandir
            try:
                casos = expandir(m, nome)
            except ValueError:
                casos = []
            casos = [(p, f) for p, f in casos if p in m.padroes]
        cor_de = (lambda p: cor_padrao(m, p)) if padroes is not None else (lambda p: "#d81b60")
        pp = [f"{fmt(f * m.padroes[p].peso_proprio)} × peso próprio ({p})" for p, f in casos
              if m.padroes[p].peso_proprio]
        qmax = max([abs(q * f) for p, f in casos for c in m.padroes[p].barras for t in c.trechos for q in t[2:]]
                   + [1e-9])
        dst = self.destaque if self.destaque and self.destaque[0] in ("nodal", "dist") else None
        grupos = {}                                          # cor → (caudas, vetores, linhas, largura)
        rot_p, rot_t, rot_c = [], [], []

        def g(cor):
            return grupos.setdefault(cor, ([], [], []))
        for p, fc in casos:
            for k, c in enumerate(m.padroes[p].barras):
                b = m.barras.get(c.barra)
                if b is None:
                    continue
                cor = "#00b8d4" if dst == ("dist", p, k) else cor_de(p)
                caudas, vetores, linhas = g(cor)
                pi, pj = m.juntas[b["i"]], m.juntas[b["j"]]
                L = float(np.linalg.norm(pj - pi))
                u = (pj - pi) / L
                for a, bb, qa, qb in c.trechos:
                    n = max(2, int(round((bb - a) / (tam / 45))) + 1)
                    lin = []
                    for s in np.linspace(a, bb, n):
                        q = (qa + (qb - qa) * (s - a) / (bb - a)) * fc
                        comp = (0.04 + 0.06 * abs(q) / qmax) * tam
                        d = c.direcao * (np.sign(q) or 1.0)
                        ponta = pi + u * s
                        caudas.append(ponta - d * comp)
                        vetores.append(d * comp)
                        lin.append(ponta - d * comp)
                    linhas.append(np.array(lin))
                    val = fmt(qa * fc, 2) if abs(qa - qb) < 1e-9 else f"{fmt(qa * fc, 2)} a {fmt(qb * fc, 2)}"
                    rot_p.append(lin[len(lin) // 2])
                    rot_t.append(f"{val} kN/m")
                    rot_c.append(cor)
            for k, (j, F) in enumerate(m.padroes[p].nos):
                if j not in m.juntas:
                    continue
                cor = "#00b8d4" if dst == ("nodal", p, k) else cor_de(p)
                caudas, vetores, _ = g(cor)
                Fv = np.asarray(F[:3], float) * fc
                if np.linalg.norm(Fv) > 0:
                    d = Fv / np.linalg.norm(Fv)
                    comp = 0.12 * tam
                    caudas.append(m.juntas[j] - d * comp)
                    vetores.append(d * comp)
                    rot_p.append(m.juntas[j] - d * comp)
                    rot_t.append(", ".join(f"{e} = {fmt(v / 1e3, 2)}" for e, v in zip(("Fx", "Fy", "Fz"), Fv)
                                           if abs(v) > 1e-9) + " kN")
                    rot_c.append(cor)
                Mv = np.asarray(F[3:], float) * fc
                if np.linalg.norm(Mv) > 0:
                    rot_p.append(m.juntas[j])
                    rot_t.append(", ".join(f"{e} = {fmt(v / 1e6, 2)}" for e, v in zip(("Mx", "My", "Mz"), Mv)
                                           if abs(v) > 1e-9) + " kN·m")
                    rot_c.append(cor)
        for cor, (caudas, vetores, linhas) in grupos.items():
            if caudas:
                self._setas(pl, np.array(caudas), np.array(vetores), cor, 0.014 * tam)
            for lin in linhas:
                pl.add_mesh(pv.lines_from_points(lin), color=cor, line_width=5 if cor == "#00b8d4" else 2,
                            pickable=False)
        if self.ck_valores.isChecked() and rot_p:
            P = np.array(rot_p)
            ordem = self._espalhar(P, [len(x) for x in rot_t], 0.05 * tam)
            if dst:                                          # o rótulo do item realçado sempre aparece
                ordem = [k for k in range(len(rot_c)) if rot_c[k] == "#00b8d4"] + \
                    [k for k in ordem if rot_c[k] != "#00b8d4"]
            for cor in dict.fromkeys(rot_c[k] for k in ordem):
                ks = [k for k in ordem if rot_c[k] == cor]
                self._rotulos(pl, P[ks], [rot_t[k] for k in ks], cor="#006064" if cor == "#00b8d4" else
                              ("#ad1457" if padroes is None else cor))
        if padroes is not None:
            if casos:
                pl.add_legend([[p, cor_padrao(m, p)] for p, _ in casos][:14], bcolor="white", face="rectangle",
                              size=(0.18, min(0.04 * len(casos), 0.5)), loc="lower right")
            return ("Cargas — " + (", ".join(p for p, _ in casos) if casos else "nenhum padrão marcado na árvore") +
                    (f" (+ {'; '.join(pp)})" if pp else ""))
        return f"Cargas — {nome}" + (f" (+ {'; '.join(pp)})" if pp else "")

    def desenhar(self, resetar_camera: bool = False, pl=None):
        if not self.proj:
            return
        pl = pl if pl is not None else self.vista
        cam = self.vista.camera_position
        if pl is self.vista:
            self._soltar_legenda()
        pl.clear()
        self._limpar_camada_sobre(pl)
        rod = self.rodada()
        passo = self.sl_passo.value() if rod else -1
        self._txt_deformacao = ""
        try:
            cab = self._desenhar(pl, self.cb_vista.currentText(), self.cb_combo.currentText(), rod, passo)
        except Exception as e:  # noqa: BLE001 — modelo incompleto durante a edição: mostra só o que der
            cab = f"(vista indisponível: {e})"
            pts, elem, _, _ = self._geo_sap()
            if len(elem):
                pl.add_mesh(self._linhas(pts, elem), color="gray", line_width=3)
        try:
            self._realces(pl)
        except Exception:  # noqa: BLE001 — realce é só visual
            pass
        try:
            self.esb.desenhar(pl)
        except Exception as e:  # noqa: BLE001 — esboço é só visual
            self.log(f"(esboço não desenhado: {e})")
        limpa = pl is not self.vista and getattr(self, "_limpa_fig", False)   # imagem do PowerPoint: só o modelo
        if getattr(self, "canto", None) is not None and not limpa:
            self.canto.desenhar(pl)                       # ✓ ✗ do SOLIDWORKS, na própria vista (sem caixa)
        if getattr(self, "hud", None) is not None and not limpa:
            self.hud.desenhar(pl)
        if self.esb.ativo or self.esb.escolhendo or self.esb.membro:
            cab = ""                                      # no esboço o SW não escreve nada no alto da vista
        if pl is self.vista:
            self._cab_atual = cab
        else:
            self._cab_fig = cab                           # imagem gerada: o texto vai para o slide, à parte
        if pl is not self.vista and getattr(self, "_titulo_fig", None) is not None:  # imagem gerada: título editado pelo usuário
            cab = self._titulo_fig
        self._cabecalho(pl, cab)
        if not limpa:
            pl.add_axes(color=self._cores()["texto"])
        if not limpa:
            pl.add_text(self.nome_vista(), font_size=max(8, self._fonte() - 3), color=self._cores()["texto"],
                        position=(6, 4), name="nome_vista")                    # como o "*Isometric" do SOLIDWORKS, embaixo à esquerda
        if resetar_camera or self._sem_camera:
            self.camera(self._camera, pl)
            self._sem_camera = False
        else:
            pl.camera_position = cam
        if pl is self.vista and self.vista2 is not None:   # a 2ª vista acompanha (modelo, resultados, tema)
            try:
                self.vista2.desenhar()
            except Exception as e:  # noqa: BLE001 — a 2ª vista é só visual
                self.log(f"(2ª vista não desenhada: {e})")

    def dividir_tela(self, modo: str = "h") -> None:
        """Como o Options › Windows do SAP2000: "1" = uma vista; "h" = duas lado a lado; "v" = uma sobre a outra.
        A 2ª vista tem o que mostrar, a combinação e a câmera próprios."""
        from interface.vista_dupla import MODOS, VistaSecundaria
        if modo not in MODOS:
            raise ValueError(f"modo de tela inválido: {modo}")
        if modo == "1":
            if self.vista2 is not None:
                v, self.vista2 = self.vista2, None
                v.fechar()
                v.setParent(None)
                v.deleteLater()
        else:
            self.divisor.setOrientation(Qt.Horizontal if modo == "h" else Qt.Vertical)
            if self.vista2 is None:
                self.vista2 = VistaSecundaria(self, fora_da_tela=self._fora_da_tela)
                self.divisor.addWidget(self.vista2)
            tot = max(self.divisor.width() if modo == "h" else self.divisor.height(), 2)
            self.divisor.setSizes([tot // 2, tot - tot // 2])
            self.vista2.desenhar()
        for k, a in getattr(self, "ac_tela", {}).items():
            a.setChecked(k == modo)
        self.log(f"Tela: {MODOS[modo].lower()}.")

    def _desenhar(self, pl, vista, combo, rod, passo) -> str:
        pts_s, elem_s, fs, ids = self._geo_sap()
        if not len(elem_s) and not self.proj.sap.areas:
            if len(pts_s):
                pl.add_mesh(pv.PolyData(pts_s), color=self._cores()["texto"], point_size=8, render_points_as_spheres=True)
                self._rotulos(pl, pts_s, [str(j) for j in ids], cor="#6a1b9a")
            return "Modelo sem barras — desenhe no Esboço (S) e use Membro estrutural, ou crie na aba Barras"
        if self.ck_apoios.isChecked():
            self._apoios(pl)
        m_ = self.proj.sap
        if m_.links:
            self._desenhar_links(pl, [(lk["i"], lk["j"]) for lk in m_.links.values()])
        sel = self.barra_sel if self.barra_sel in self.proj.sap.barras else None
        self.lb_passo.setText("–")

        sem_resultado = (rod is None and vista not in ("Razão (norma)",)) or (vista == "Razão (norma)" and not self.aisc)
        if vista in ("Modelo (seções)", "Cargas", "Cargas (todas)") or sem_resultado:
            malha = self._linhas(pts_s, elem_s)
            malha.cell_data["barra"] = fs
            if vista == "Cargas":
                pl.add_mesh(malha, color="#455a64", line_width=3, pickable=True)
                cab = self._desenhar_cargas(pl, combo)
            elif vista == "Cargas (todas)":
                pl.add_mesh(malha, color="#455a64", line_width=3, pickable=True)
                cab = self._desenhar_cargas(pl, None, self.arvore.padroes_visiveis())
            else:
                from nucleo import cores_modelo as CM
                m_c = self.proj.sap
                md = CM.modo(m_c)
                cores_g = CM.mapa(m_c, md)
                grupo_f = {int(f): CM.grupo_da_barra(m_c, int(f), md) for f in set(np.asarray(fs).tolist())}
                malha.cell_data["cor"] = np.array([[int(round(255 * x)) for x in CM.rgb(cores_g[grupo_f[int(f)]])]
                                                   for f in fs], dtype=np.uint8).reshape(-1, 3)
                pl.add_mesh(malha, scalars="cor", rgb=True, line_width=4, show_scalar_bar=False, pickable=True)
                if self.ck_perfis.isChecked():
                    self._perfis_3d(pl, cores_g, md)
                usados = [g for g in cores_g if g in set(grupo_f.values())]
                if md != "unica":
                    pl.add_legend([[g, CM.rgb(cores_g[g])] for g in usados][:12], bcolor="white", face="line",
                                  size=(0.2, min(0.045 * len(usados), 0.5)), loc="lower right")
                cab = {"perfil": "Modelo — cor por perfil", "material": "Modelo — cor por material",
                       "unica": "Modelo"}[md] + ("" if vista == "Modelo (seções)" else
                                                 f" ({vista}: rode a análise / a verificação primeiro)")
            if self.ck_rotulos.isChecked():
                self._numeros(pl, pts_s, elem_s, fs, ids)
            self._desenhar_areas_modelo(pl, combo if vista == "Cargas" else None,
                                        self.arvore.padroes_visiveis() if vista == "Cargas (todas)" else None)
            if sel is not None and not (self.ck_perfis.isChecked() and vista == "Modelo (seções)"):
                k = int(np.where(fs == sel)[0][0])                 # com os perfis em 3D o realce é o sólido azul
                pl.add_mesh(self._linhas(pts_s, elem_s[[k]]), color="magenta", line_width=9, pickable=False)
            return cab

        # ---- resultados (malha de cálculo) ---------------------------------------------------------------------
        g = self.proj.geometria(combo)
        pts = g["pontos"].copy()
        tam = self._tam()
        escalares, titulo, cab = None, "", ""
        if rod and len(rod.passos) > 1:
            self.lb_passo.setText(f"passo {passo + 1}/{len(rod.passos)} — fator {rod.passos[passo].fator_carga:.3f}")
        rot_p, rot_t = [], []
        g_pts0 = None                                           # eixo indeformado (diagramas)

        if vista == "Razão (norma)":
            malha = self._linhas(pts, g["elementos"])
            malha.cell_data["barra"] = g["barra"]
            malha.cell_data["cor"] = np.array([pv.Color(faixa_aisc(self.aisc.get(f, {}).get("razao", 0.0))).int_rgb
                                               for f in g["barra"]], np.uint8)
            if self.ac_diagrama.isChecked():                    # razão como diagrama (faixa com as cores do SAP)
                from nucleo.diagrama import diagrama_elementos
                raz_e = np.array([self.aisc.get(f, {}).get("razao", 0.0) for f in g["barra"]])
                Pd, Fd, Vd = diagrama_elementos(self.proj.sap, pts, g["elementos"], raz_e, g["barra"], tam)
                pl.add_mesh(malha, color=self._cores()["texto"], line_width=2, pickable=True)
                if len(Fd):
                    dg = pv.PolyData(Pd, faces=Fd)
                    dg.point_data["cor"] = np.array([pv.Color(faixa_aisc(v)).int_rgb for v in Vd], np.uint8)
                    pl.add_mesh(dg, scalars="cor", rgb=True, opacity=0.9, pickable=False, name="diagrama")
            else:
                pl.add_mesh(malha, scalars="cor", rgb=True, line_width=6, pickable=True)
            pl.add_legend([[t, c] for _, c, t in FAIXAS_AISC], bcolor="white", face="rectangle", size=(0.14, 0.2),
                          loc="lower right")
            if self.ck_valores.isChecked():
                meio = pts_s[elem_s].mean(axis=1)
                raz = np.array([self.aisc.get(f, {}).get("razao", 0.0) for f in fs])
                for k in self._espalhar(meio, raz, 0.035 * tam):
                    rot_p.append(meio[k])
                    rot_t.append(fmt(raz[k], 2) if raz[k] >= 0.005 else "0")
            f_pior, pior = max(self.aisc.items(), key=lambda kv: kv[1]["razao"])
            cab = (f"Razão {pior.get('norma', 'AISC 360-16')} ({pior['metodo']}) — envoltória de {len(self.proj.combos_aco())} "
                   f"combinação(ões); máxima {fmt(pior['razao'], 2)} na barra {f_pior}")
        elif vista == "Modo de flambagem" and rod and rod.modos:
            k = max(self.cb_modo.currentIndex(), 0)
            lam, phi = rod.modos[k]
            d = np.array([np.r_[v[0], -v[2], v[1]] for v in phi])          # MASTAN → SAP (translações)
            pl.add_mesh(self._linhas(pts, g["elementos"]), color="lightgray", line_width=1)
            pts = pts + d / max(np.abs(d).max(), 1e-12) * 0.1 * tam
            cab = f"{combo} — modo {k + 1} de flambagem: fator de carga crítica = {fmt(lam, 2)}"
        elif rod and rod.final.desloc is not None:
            d = self.proj.deslocamentos_sap(rod, passo)[:, :3]
            pl.add_mesh(self._linhas(pts, g["elementos"]), color="lightgray", line_width=1)
            og = self.grafico
            fator = og.fator_deformada(float(np.linalg.norm(d, axis=1).max()), tam) if og.escala_auto else \
                self.sp_escala.value()
            g_pts0 = pts
            pts = pts + d * fator
            self._txt_deformacao = ("sem deformação" if fator == 0 else
                                    "deformada (escala " + fmt(fator, 1 if fator < 10 else 0) + "×)")
            if vista in TENSAO_VISTA:
                tp = TENSAO_VISTA[vista]
                escalares = og.converter(self.proj.tensao_elementos(rod, tp, passo), "tensao")
                un = og.unidade("tensao")
                titulo = f"σ ({un})" if tp != "von_mises" else f"σvM ({un})"
                cab = (f"{combo} — {ANALISES[rod.analise]} — {self.proj.TENSOES[tp]}; máxima "
                       f"{og.texto(float(escalares.max()) if len(escalares) else 0.0)} {un}")
                if self.ck_valores.isChecked():
                    meio = pts[g["elementos"]].mean(axis=1)
                    for k in self._espalhar(meio, escalares, 0.05 * tam)[:30]:
                        if escalares[k] > 0.05 * escalares.max():
                            rot_p.append(meio[k])
                            rot_t.append(og.texto(escalares[k]))
            elif vista.startswith("Esforço") and self.ac_diagrama.isChecked():
                cab = self._diagrama_esforco(pl, rod, vista.split()[-1], passo, tam, rot_p, rot_t)
                pts = g_pts0                                     # diagrama no eixo indeformado (como o SAP)
            elif vista.startswith("Esforço"):
                comp = vista.split()[-1]
                from nucleo.grafico import grandeza_do_componente
                gr = grandeza_do_componente(comp)
                escalares = og.converter(self.proj.momento_elementos(rod, comp, passo), gr)
                un = og.unidade(gr)
                titulo = f"|{comp}| ({un})"
                cab = f"{combo} — {ANALISES[rod.analise]} — esforço {comp} ({un})"
                if self.ck_valores.isChecked():
                    meio = pts[g["elementos"]].mean(axis=1)
                    for k in self._espalhar(meio, escalares, 0.05 * tam)[:30]:
                        if escalares[k] > 0.05 * escalares.max():
                            rot_p.append(meio[k])
                            rot_t.append(og.texto(escalares[k]))
            else:
                un = og.unidade("desloc")
                escalares = og.converter(np.linalg.norm(d[g["elementos"]].mean(axis=1), axis=1), "desloc")
                titulo = f"|δ| ({un})"
                cab = (f"{combo} — {ANALISES[rod.analise]} — {'sem deformação' if fator == 0 else 'deformada (escala ' + fmt(fator, 1 if fator < 10 else 0) + '×)'}; "
                       f"deslocamento máximo {og.texto(og.converter(np.linalg.norm(d, axis=1).max(), 'desloc'))} {un}")
                if self.ck_valores.isChecked():
                    jn = [g["juntas"][j] for j in ids]
                    dj = og.converter(d[jn], "desloc")
                    tot = np.linalg.norm(dj, axis=1)
                    for k in self._espalhar(pts[jn], tot, 0.06 * tam)[:12]:
                        rot_p.append(pts[jn[k]])
                        rot_t.append(f"{og.texto(tot[k])} {un} (Uz {og.texto(dj[k, 2])})")
        solidos = None
        cas = self.proj.cascas(combo, rod, passo) if rod is not None and vista != "Razão (norma)" else None
        sv = self._valores_casca(vista, cas, rod, passo)
        if (escalares is not None and vista != "Razão (norma)"
                and self.grafico.estilo(vista).modo == "fator"):        # como o SAP: valor ÷ limite, de 0 a 1
            escalares, sv, titulo, cab = self._para_fator(vista, escalares, sv, cas, g, pts, tam, rot_p, rot_t, cab)
        todos =escalares if sv is None else (sv if escalares is None or not len(escalares) else np.r_[escalares, sv])
        diagrama_on = vista.startswith("Esforço") and self.ac_diagrama.isChecked() and rod is not None
        # tensões e deslocamentos também como diagrama (faixa preenchida no eixo indeformado, como o SAP2000)
        diag_geral = (self.ac_diagrama.isChecked() and rod is not None and escalares is not None and
                      (vista in TENSAO_VISTA or vista == "Deformada") and len(escalares) == len(g["elementos"]))
        if diag_geral:
            if g_pts0 is not None:                               # diagrama no eixo indeformado
                pts = g_pts0
                rot_p[:] = []
                rot_t[:] = []
                if self.ck_valores.isChecked():
                    meio = pts[g["elementos"]].mean(axis=1)
                    ab = np.abs(escalares)
                    for k in self._espalhar(meio, ab, 0.05 * tam)[:30]:
                        if ab[k] > 0.05 * ab.max():
                            rot_p.append(meio[k])
                            rot_t.append(self.grafico.texto(escalares[k]))
            diagrama_on = True
        if vista != "Razão (norma)" and self.ck_perfis_res.isChecked() and not diagrama_on:   # resultado no perfil 3D
            solidos = self.solidos_deformados(combo, pts, escalares)
        if vista != "Razão (norma)":
            malha = self._linhas(pts, g["elementos"])
            malha.cell_data["barra"] = g["barra"]
            if solidos is not None:                       # linhas finas só para o clique; o sólido mostra o resultado
                pl.add_mesh(malha, color="#455a64", line_width=1, opacity=0.25, pickable=True)
            if escalares is None:
                if solidos is not None:
                    from interface.perfil_ui import desenhar_solido
                    desenhar_solido(pl, solidos, "#1565c0", nome="perfil_resultado")
                elif diagrama_on:                             # eixo das barras sob o diagrama
                    pl.add_mesh(malha, color=self._cores()["texto"], line_width=2, pickable=True)
                else:
                    pl.add_mesh(malha, color="#1565c0", line_width=4, pickable=True)
            else:
                og = self.grafico
                malha.cell_data[titulo] = escalares
                est = og.estilo(vista)
                from nucleo.grafico import limite_resultado
                lim, txt_lim = limite_resultado(self.proj.sap, vista, escalares, g["barra"], og)
                if lim is None and sv is not None and vista.startswith("Tensão"):
                    lim, txt_lim = self._fy_casca(cas, sv, og)
                self._txt_limite[vista] = (f"{est.pct:g} % de {txt_lim}" if lim else txt_lim)
                if est.modo == "limite":
                    cab += f" — escala até {est.pct:g} % do limite ({txt_lim})"
                else:
                    lim = None
                lo, hi = og.faixa_resultado(vista, todos, lim)
                if hi <= lo:                                   # resultado constante (ex.: tudo zero)
                    hi = lo + max(abs(lo), 1.0) * 1e-6
                self._faixa_atual = (float(np.min(todos)), float(np.max(todos)), titulo)
                from nucleo.grafico import LEGENDA
                larg, alt = LEGENDA.get(est.legenda, LEGENDA["Média"])
                fs_leg = int(est.tam_fonte) or self._fonte()
                alvo = malha
                if diag_geral:
                    from nucleo.diagrama import diagrama_elementos
                    Pd, Fd, Vd = diagrama_elementos(self.proj.sap, pts, g["elementos"], escalares, g["barra"], tam)
                    pl.add_mesh(malha, color=self._cores()["texto"], line_width=2, pickable=True)
                    if len(Fd):
                        alvo = pv.PolyData(Pd, faces=Fd)
                        alvo.point_data[titulo] = Vd
                        pl.add_mesh(alvo.extract_feature_edges(boundary_edges=True, feature_edges=False,
                                                               manifold_edges=False, non_manifold_edges=False),
                                    color="#37474f", line_width=1, pickable=False, name="diagrama_contorno")
                    cab += " — diagrama"
                if solidos is not None:
                    alvo = solidos.compute_normals(split_vertices=True, feature_angle=30.0, auto_orient_normals=False,
                                                   consistent_normals=False)
                    alvo.point_data[titulo] = alvo.point_data["resultado"]
                msk = None if diag_geral else self._mascara_filtro(escalares, g)
                if msk is not None:                           # filtro: fora dele, cinza (como o SW Simulation)
                    from interface.filtro_resultado import COR_FORA
                    un = titulo[titulo.rfind("(") + 1:-1] if titulo.endswith(")") and "(" in titulo else ""
                    cab += " — " + self.filtro.descricao(un)
                    if solidos is None:
                        dentro, fora = np.where(msk)[0], np.where(~msk)[0]
                        if len(fora):
                            pl.add_mesh(malha.extract_cells(fora), color=COR_FORA, line_width=3, pickable=True,
                                        name="filtro_fora")
                        alvo = malha.extract_cells(dentro)
                    else:
                        ativo = msk[np.asarray(alvo.cell_data["elem"], int)]
                        fora = alvo.extract_cells(np.where(~ativo)[0])
                        if fora.n_cells:
                            pl.add_mesh(fora, color=COR_FORA, smooth_shading=True, ambient=0.3, diffuse=0.7,
                                        pickable=False, name="filtro_fora")
                        alvo = alvo.extract_cells(np.where(ativo)[0])
                    if not alvo.n_cells:
                        cab += " (nenhum trecho passa no filtro)"
                    self._filtro_msk = msk
                    keep = self._rotulos_no_filtro(pts, g, rot_p, msk)
                    rot_p[:] = [rot_p[k] for k in keep]
                    rot_t[:] = [rot_t[k] for k in keep]
                if not alvo.n_cells:
                    alvo = None
                if alvo is not None:
                    ator = pl.add_mesh(alvo, scalars=titulo, cmap=est.mapa, line_width=5, pickable=solidos is None,
                                       clim=(lo, hi), n_colors=est.n_cores or 256, show_scalar_bar=False,
                                       **({"above_color": COR_ACIMA_FATOR} if est.modo == "fator" else {}),
                                       **({"smooth_shading": True, "ambient": 0.3, "diffuse": 0.7}
                                          if solidos is not None else {}))
                    lim_tot = (None if est.modo == "fator" else
                               limite_resultado(self.proj.sap, vista, escalares, g["barra"], og)[0])
                    self._legenda(pl, ator, vista, titulo, est, (larg, alt), fs_leg, lo, hi, lim_tot,
                                  (float(np.min(todos)), float(np.max(todos))))
                if cas is not None:
                    at_c = self._desenhar_cascas(pl, pts, cas, sv, titulo, (lo, hi), est, rot_p, rot_t)
                    if alvo is None and at_c is not None:      # só cascas: a legenda vem delas
                        lim_c = lim if lim else (self._fy_casca(cas, sv, og)[0] if vista.startswith("Tensão") else None)
                        self._legenda(pl, at_c, vista, titulo, est, (larg, alt), fs_leg, lo, hi, lim_c,
                                      (float(np.min(todos)), float(np.max(todos))))
            if cas is not None and escalares is None:
                self._desenhar_cascas(pl, pts, cas, None, "", (0, 1), None, rot_p, rot_t)
        if rod and rod.analise == "inel2" and rod.passos[passo].escoou is not None and vista != "Razão (norma)":
            esc = rod.passos[passo].escoou
            locais = [pts[g["elementos"][e, k]] for e in range(len(esc)) for k in (0, 1) if esc[e, k]]
            if locais:
                pl.add_mesh(pv.PolyData(np.array(locais)), color="yellow", point_size=14,
                            render_points_as_spheres=True, pickable=False)
                cab += f" — {len(locais)} seção(ões) escoada(s)"
        est = self.grafico.estilo(vista)                 # propriedades do gráfico deste resultado (texto)
        self._rotulos(pl, rot_p, rot_t, cor=est.cor_texto or None, tam=int(est.tam_fonte) or None, fonte=est.fonte,
                      fora=est.rotulos_fora, arrastavel=True)
        if self.ck_rotulos.isChecked():
            self._numeros(pl, pts_s, elem_s, fs, ids)
        if sel is not None:
            s = np.where(g["barra"] == sel)[0]
            pl.add_mesh(self._linhas(pts, g["elementos"][s]), color="magenta", line_width=9, pickable=False)
        return cab

    # ---- áreas (cascas, diafragma, corpo, só carga) ----------------------------------------------------------------
    def _para_fator(self, vista, escalares, sv, cas, g, pts, tam, rot_p, rot_t, cab):
        """Troca o resultado pelo fator valor ÷ limite de cada barra (fy, esforço de escoamento, flecha admissível),
        como a razão do SAP2000; os números escritos no modelo passam a ser o fator."""
        from nucleo.grafico import fatores, flecha_admissivel, limites_por_elemento
        og = self.grafico
        m = self.proj.sap
        f = fatores(escalares, limites_por_elemento(m, vista, g["barra"], og))
        if sv is not None:
            if vista.startswith("Tensão"):
                lims = []
                for a in cas["area"]:
                    ar = m.areas.get(int(a), {})
                    fy = m.materiais.get((m.secoes_area.get(ar.get("secao")) or {}).get("Material"), {}).get("Fy", 0)
                    lims.append(float(og.converter(fy, "tensao")) if fy else np.nan)
                sv = fatores(sv, lims)
            elif vista == "Deformada":
                adm = float(og.converter(flecha_admissivel(m, og.flecha_div, og.flecha_L)[0], "desloc"))
                sv = fatores(sv, [adm] * len(sv))
            else:
                sv = None
        if self.ck_valores.isChecked():
            rot_p.clear()
            rot_t.clear()
            meio = pts[g["elementos"]].mean(axis=1)
            for k in self._espalhar(meio, f, 0.05 * tam)[:30]:
                if f[k] > 0.05 * max(f.max(), 1e-12):
                    rot_p.append(meio[k])
                    rot_t.append(og.texto(f[k]))
        n_acima = int((f > 1.0).sum()) + (int((sv > 1.0).sum()) if sv is not None else 0)
        tudo = f if sv is None else np.r_[f, sv]
        cab += (f" — fator = valor ÷ limite (0 a 1, como o SAP): máx. {og.texto(tudo.max() if tudo.size else 0)}"
                + (f"; {n_acima} trecho(s) acima de 1" if n_acima else ""))
        return f, sv, "Fator (valor ÷ limite)", cab

    COR_AREA = {"carga":"#b0bec5", "diafragma": "#4fc3f7", "corpo": "#ffb74d", "membrana": "#81c784",
                "placa": "#aed581", "casca": "#66bb6a"}

    def _valores_casca(self, vista, cas, rod, passo):
        """Valor por elemento de casca na unidade da vista (tensão: von Mises ou normal; deformada: |δ|)."""
        if cas is None or "vm" not in cas:
            return None
        og = self.grafico
        if vista in TENSAO_VISTA:
            return og.converter(cas["vm" if TENSAO_VISTA[vista] == "von_mises" else "normal"], "tensao")
        if vista == "Deformada":
            d = self.proj.deslocamentos_sap(rod, passo)[:, :3]
            return og.converter(np.linalg.norm(d[cas["quads"]].mean(axis=1), axis=1), "desloc")
        return None

    def _fy_casca(self, cas, sv, og):
        m = self.proj.sap
        k = int(np.argmax(sv))
        a = m.areas.get(int(cas["area"][k]), {})
        fy = m.materiais.get((m.secoes_area.get(a.get("secao")) or {}).get("Material"), {}).get("Fy", 0.0)
        if not fy:
            return None, "sem fy no material da casca"
        lim = float(og.converter(fy, "tensao"))
        return lim, f"fy = {og.texto(lim)} {og.unidade('tensao')} (área {cas['area'][k]})"

    @staticmethod
    def _faces(quads) -> np.ndarray:
        out = []
        for q in quads:
            u = list(dict.fromkeys(int(i) for i in q))
            out += [len(u), *u]
        return np.array(out, int)

    def _desenhar_cascas(self, pl, pts, cas, sv, titulo, faixa, est, rot_p, rot_t):
        """Malha das cascas na vista de resultado (com as cores do resultado quando houver)."""
        malha = pv.PolyData(np.asarray(pts, float), self._faces(cas["quads"]))
        if sv is None:
            pl.add_mesh(malha, color="#90a4ae", opacity=0.45, show_edges=True, edge_color="#607d8b", pickable=False)
            return None
        malha.cell_data[titulo] = sv
        ator = pl.add_mesh(malha, scalars=titulo, cmap=est.mapa, clim=faixa, n_colors=(est.n_cores or 256),
                           **({"above_color": COR_ACIMA_FATOR} if est.modo == "fator" else {}),
                           show_scalar_bar=False, show_edges=True, edge_color="#455a64", pickable=False)
        if self.ck_valores.isChecked() and len(sv):
            k = int(np.argmax(sv))
            rot_p.append(np.asarray(pts, float)[cas["quads"][k]].mean(axis=0))
            rot_t.append(f"{self.grafico.texto(sv[k])} (máx. casca)")
        return ator

    def _desenhar_areas_modelo(self, pl, combo=None, so_padroes=None):
        """Áreas do modelo (antes da análise): polígonos transparentes na cor do tipo; nas vistas de cargas, o q."""
        m = self.proj.sap
        if not m.areas:
            return
        from nucleo import areas as AR
        por_tipo: dict[str, list] = {}
        for k, a in m.areas.items():
            tipo = (m.secoes_area.get(a["secao"]) or {}).get("tipo", "carga")
            por_tipo.setdefault(tipo, []).append(k)
        for tipo, ks in por_tipo.items():
            pts, faces = [], []
            for k in ks:
                P = AR.cantos(m, k)
                faces += [len(P), *range(len(pts), len(pts) + len(P))]
                pts += list(P)
            pl.add_mesh(pv.PolyData(np.array(pts), np.array(faces)), color=self.COR_AREA.get(tipo, "#b0bec5"),
                        opacity=0.35, show_edges=True, edge_color=self.COR_AREA.get(tipo, "#b0bec5"), line_width=1,
                        pickable=False, name=f"areas_{tipo}")
        rp, rt = [], []
        if self.ck_rotulos.isChecked():
            for k in m.areas:
                rp.append(AR.cantos(m, k).mean(axis=0))
                rt.append(f"A{m.rotulos.get('areas', {}).get(k, k)}")
        if combo is not None or so_padroes is not None:
            from nucleo.conversor_sap import expandir
            try:
                casos = expandir(m, combo) if combo is not None else [(p, 1.0) for p in so_padroes]
            except (ValueError, KeyError):
                casos = [(combo, 1.0)] if combo in m.padroes else []
            soma: dict[int, float] = {}
            for nome, f in casos:
                for c in getattr(m.padroes.get(nome), "areas", []) or []:
                    soma[c.area] = soma.get(c.area, 0.0) + f * c.q
            for k, q in soma.items():
                if k in m.areas and abs(q) > 0:
                    rp.append(AR.cantos(m, k).mean(axis=0))
                    rt.append(f"{q * 1e3:.2f} kN/m²".replace(".", ","))
        if rp:
            self._rotulos(pl, rp, rt, cor="#00695c")

    # ---- legenda (escala de cores) arrastável, como a do SOLIDWORKS Simulation --------------------------------
    NOME_LIMITE = {"Deformada": "δ adm", "Razão (norma)": "razão 1,0"}

    def _diagrama_esforco(self, pl, rod, comp: str, passo: int, tam: float, rot_p: list, rot_t: list) -> str:
        """Diagrama do esforço como o SAP2000: faixa preenchida em cada barra (largura ∝ valor, momento do lado
        tracionado), cores pelo valor com sinal, legenda e o máximo/mínimo de cada barra escritos na ponta."""
        from nucleo.diagrama import diagrama
        from nucleo.grafico import grandeza_do_componente
        og = self.grafico
        gr = grandeza_do_componente(comp)
        un = og.unidade(gr)
        P, F, V, ext = diagrama(self.proj.sap, self.proj.esforcos(rod, passo), comp, tam)
        fator_un = float(og.converter(np.array([1.0]), gr)[0]) if len(V) else 1.0
        V = V * fator_un
        titulo = f"{comp} ({un})"
        cab = f"{rod.combo} — {ANALISES[rod.analise]} — diagrama de {comp} ({un})"
        if not len(F):
            return cab + " — sem esforço"
        malha = pv.PolyData(P, F)
        malha.point_data[titulo] = V
        lo, hi = float(V.min()), float(V.max())
        if hi <= lo:
            hi = lo + max(abs(lo), 1.0) * 1e-6
        est = og.estilo(f"Esforço {comp}")
        ator = pl.add_mesh(malha, scalars=titulo, cmap=est.mapa, clim=(lo, hi), n_colors=est.n_cores or 256,
                           show_scalar_bar=False, opacity=0.9, pickable=False, name="diagrama")
        pl.add_mesh(malha.extract_feature_edges(boundary_edges=True, feature_edges=False, manifold_edges=False,
                                                non_manifold_edges=False), color="#37474f", line_width=1,
                    pickable=False, name="diagrama_contorno")
        from nucleo.grafico import LEGENDA
        larg, alt = LEGENDA.get(est.legenda, LEGENDA["Média"])
        self._legenda(pl, ator, f"Esforço {comp}", titulo, est, (larg, alt), int(est.tam_fonte) or self._fonte(),
                      lo, hi, None, (lo, hi))
        self._faixa_atual = (lo, hi, titulo)
        if self.ck_valores.isChecked():
            pe = np.array([e[0] for e in ext]) if ext else np.zeros((0, 3))
            ve = np.array([e[1] * fator_un for e in ext])
            for k in self._espalhar(pe, np.abs(ve), 0.04 * tam)[:40] if len(ext) else []:
                rot_p.append(pe[k])
                rot_t.append(og.texto(ve[k]))
        k = int(np.argmax(np.abs(V)))
        return cab + f"; máximo {og.texto(V[k])} {un}"

    def _legenda(self, pl, ator, vista, titulo, est, tam, fs, lo, hi, limite, minmax):
        """Barra de cores com fundo, título em 2 linhas (resultado + grandeza/unidade), máx./mín. do resultado e
        o limite (fy, esforço de escoamento, flecha admissível) marcado na barra quando cai dentro da escala.
        Na vista principal pode ser arrastada e redimensionada com o mouse; a posição fica salva."""
        og = self.grafico
        if est.maxmin and not (pl is not self.vista and getattr(self, "_limpa_fig", False)):
            self._maxmin(pl, ator, og)
        cor = est.cor_legenda or self._cores()["texto"]          # legenda: cor própria (os valores no modelo: cor_texto)
        lut = ator.mapper.lookup_table
        # rótulos com vírgula (o printf do VTK só faz ponto): as marcas são anotações da tabela de cores
        n = (min(est.n_cores, 10) if est.n_cores else 6)
        notas = {float(v): og.texto(v) for v in np.linspace(lo, hi, n + 1)}
        if est.modo == "fator":                                  # marcas do SAP: 0; 0,5; 0,7; 0,9; 1,0
            notas = {float(v): og.texto(v) for v in MARCAS_FATOR}
            limite = None
        if limite and lo <= limite <= hi:
            nl = self.NOME_LIMITE.get(vista, "fy" if vista.startswith("Tensão") else "escoamento")
            perto = min(notas, key=lambda v: abs(v - limite))
            if abs(perto - limite) < 0.04 * (hi - lo):
                notas.pop(perto)
            notas[float(limite)] = f"{nl} = {og.texto(limite)}"
        try:
            lut.annotations = notas
        except Exception:  # noqa: BLE001 — só visual
            notas = {}
        nome = vista.replace("Tensão de ", "").replace("Deformada", "Deslocamento").replace("Esforço ", "Esforço ")
        un = titulo[titulo.rfind("(") + 1:-1] if titulo.endswith(")") and "(" in titulo else ""
        larg, alt = tam
        pos = self._pos_legenda()
        x, y, w, h = pos if pos else (1 - larg - 0.12, 0.5 - alt / 2, larg + 0.06, alt)
        tit_leg = nome + "\n(" + un + ")" if un else nome
        self._legenda_dados = {"titulo": tit_leg, "lo": float(lo), "hi": float(hi), "mapa": est.mapa,
                               "n_cores": int(est.n_cores), "notas": {float(k): v for k, v in notas.items()},
                               "minmax": (float(minmax[0]), float(minmax[1])), "acima": est.modo == "fator",
                               "maxmin_txt": "Máx.: " + og.texto(minmax[1]) + "\nMín.: " + og.texto(minmax[0])}
        if pl is not self.vista and getattr(self, "_limpa_fig", False):
            return
        if not self.ck_legenda.isChecked():                  # só o modelo colorido (e os valores, se ligados)
            self._legenda_info = None
            if pl is self.vista:
                self._soltar_legenda()
            return
        if pl is self.vista:
            self._titulo_legenda_atual = tit_leg
        elif getattr(self, "_titulo_legenda_fig", None) is not None:   # imagem gerada: título da legenda editado
            tit_leg = self._titulo_legenda_fig
        barra = pl.add_scalar_bar(title=tit_leg, mapper=ator.mapper, vertical=True,
                                  interactive=False, color=cor, font_family=est.fonte.lower(), title_font_size=fs,
                                  label_font_size=max(fs - 2, 4), width=w, height=h, position_x=x, position_y=y,
                                  n_labels=0, outline=False, fill=False, fmt=og.fmt_printf())
        if barra is None:
            return
        if est.modo == "fator":
            try:
                barra.SetDrawAboveRangeSwatch(True)             # > 1: acima do limite (cor própria)
                barra.SetAboveRangeAnnotation("> 1")
            except Exception:  # noqa: BLE001
                pass
        try:
            barra.SetDrawAnnotations(True)
            barra.SetAnnotationTextScaling(False)
            barra.SetFixedAnnotationLeaderLineColor(True)
            barra.SetTextPositionToPrecedeScalarBar()       # anotações (os valores) ficam à direita da barra
            pa = barra.GetAnnotationTextProperty()
            pa.SetColor(pv.Color(cor).float_rgb)
            pa.SetFontFamilyAsString(est.fonte)
            pa.SetFontSize(max(fs - 2, 4))
            pa.SetBold(False)
            pa.SetItalic(False)
            pa.SetShadow(False)
            barra.SetAnnotationLeaderPadding(4)
            barra.SetVerticalTitleSeparation(6)
            barra.SetBarRatio(0.25)
            barra.SetDrawBackground(True)
            barra.GetBackgroundProperty().SetColor(pv.Color(self._cores().get("rotulo_fundo", "white")).float_rgb)
            barra.GetBackgroundProperty().SetOpacity(0.6)
            barra.SetPosition(x, y)
            barra.SetPosition2(w, h)
        except Exception:  # noqa: BLE001
            pass
        self._legenda_info = ("Máx.: " + og.texto(minmax[1]) + "\nMín.: " + og.texto(minmax[0]), barra)
        pl.add_text(self._legenda_info[0], position=(max(x + 0.45 * w, 0.0), max(y - 0.075, 0.0)), viewport=True,
                    font_size=max(fs - 6, 7), color=cor, font=est.fonte.lower(), name="legenda_maxmin")
        if pl is self.vista:
            self._legenda_arrastavel(pl, barra)

    def _pos_legenda(self):
        v = self.cfg.value("grafico/legenda_pos", "")
        try:
            x, y, w, h = (float(t) for t in str(v).split(";"))
        except ValueError:
            return None
        if not (0 <= x <= 0.98 and 0 <= y <= 0.98 and 0.02 <= w <= 1 and 0.05 <= h <= 1):
            return None
        return x, y, w, h

    def _legenda_arrastavel(self, pl, barra, interactor=None):
        """vtkScalarBarWidget: clicar e arrastar move; arrastar a borda redimensiona (SOLIDWORKS)."""
        import vtk
        self._soltar_legenda()
        if interactor is None:
            iren = getattr(pl, "iren", None)
            interactor = getattr(iren, "interactor", None) if iren is not None else None
        if interactor is None or barra is None:                # vista fora da tela (testes, imagens): sem mouse
            return
        w = vtk.vtkScalarBarWidget()
        w.SetInteractor(interactor)
        w.SetScalarBarActor(barra)
        w.SetRepositionable(True)
        w.SetResizable(True)
        w.SetCurrentRenderer(pl.renderer)
        rep = w.GetScalarBarRepresentation()
        rep.SetPosition(*barra.GetPosition())
        rep.SetPosition2(*barra.GetPosition2())
        rep.SetShowBorderToActive()                  # contorno só com o mouse em cima (como o SW)

        def soltou(*_):
            p1, p2 = rep.GetPosition(), rep.GetPosition2()
            self.mover_legenda(p1[0], p1[1], p2[0], p2[1], redesenhar=False)
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, self, self.desenhar)         # fora do callback do widget (ele é desligado no redesenho)

        w.AddObserver("EndInteractionEvent", soltou)
        w.On()
        self._w_legenda = w

    def _soltar_legenda(self):
        w = getattr(self, "_w_legenda", None)
        if w is not None:
            try:
                w.Off()
            except Exception:  # noqa: BLE001
                pass
        self._w_legenda = None

    def mover_legenda(self, x=None, y=None, w=None, h=None, redesenhar=True):
        """Posição da legenda (fração da vista, canto inferior esquerdo + largura/altura); None = posição padrão."""
        if x is None:
            self.cfg.remove("grafico/legenda_pos")
        else:
            x, y = min(max(x, 0.0), 0.95), min(max(y, 0.0), 0.95)
            w, h = min(max(w, 0.03), 1.0), min(max(h, 0.08), 1.0)
            self.cfg.setValue("grafico/legenda_pos", f"{x:.4f};{y:.4f};{w:.4f};{h:.4f}")
        if redesenhar:
            self.desenhar()

    def _ligar_alternancia_perfis(self):
        """Botões Estrutura / Resultados: perfis ↔ linhas, sincronizados com as caixas da Exibição e gravados."""
        for ac, ck, chave, nome in ((self.ac_perfis, self.ck_perfis, "vista/perfis", "Estrutura"),
                                    (self.ac_perfis_res, self.ck_perfis_res, "vista/perfis_res", "Resultados")):
            ac.setCheckable(True)

            def sinc(on, ac=ac, ck=ck, chave=chave, nome=nome):
                ac.blockSignals(True)
                ac.setChecked(on)
                ac.blockSignals(False)
                ac.setText(f"{nome}: {'perfis' if on else 'linhas'}")
                ac.setIcon(icone(("estr_" if nome == "Estrutura" else "res_") + ("perfil" if on else "linha")))
                if ck.isChecked() != on:
                    ck.setChecked(on)
                self.cfg.setValue(chave, "1" if on else "0")
            ac.toggled.connect(sinc)
            ck.toggled.connect(sinc)
            sinc(ck.isChecked())

    def _perfis_visiveis(self) -> bool:
        """Os perfis 3D estão na vista? Com resultado à mostra vale a escolha dos resultados; senão, a da estrutura."""
        vista = self.cb_vista.currentText()
        if self.rodada() is not None and not vista.startswith(("Modelo", "Cargas")):
            return self.ck_perfis_res.isChecked()
        return self.ck_perfis.isChecked()

    def abrir_referencia(self, topico: str = "Como o programa calcula"):
        """Janela Referência (aba 6) aberta no tópico; uma só janela, reaproveitada."""
        from interface.referencia_ui import JanelaReferencia
        if getattr(self, "janela_ref", None) is None:
            self.janela_ref = JanelaReferencia(self, lambda: (self.proj, self.aisc))
        self.janela_ref.mostrar(topico)
        self.janela_ref.show()
        self.janela_ref.raise_()
        return self.janela_ref

    def opcoes_grafico(self, opc=None):
        """Opções do gráfico (como o SOLIDWORKS Simulation): unidades, casas decimais, faixa e tamanho da legenda,
        escala da deformada. opc: já escolhidas (testes, sem diálogo). Gravadas nas configurações."""
        if opc is None:
            from interface.grafico_ui import DialogoGrafico
            fx = self._faixa_atual if self.mostrando_resultado() else None
            d = DialogoGrafico(self, self.grafico, fx[:2] if fx else None, fx[2] if fx else "")
            if d.exec() != QDialog.Accepted:
                return None
            opc = d.opc
        opc.validar()
        self.grafico = opc
        self.cfg.setValue("grafico/opcoes", opc.para_texto())
        self.sp_escala.blockSignals(True)
        self.sp_escala.setValue(opc.escala)
        self.sp_escala.setEnabled(not opc.escala_auto)
        self.sp_escala.blockSignals(False)
        self.desenhar()
        return opc

    def vistas_resultado(self) -> list[str]:
        """Resultados com gráfico de cores (os da pasta Resultados da árvore)."""
        out = ["Deformada"] + [v for v in VISTAS if v.startswith("Esforço")] + list(TENSAO_VISTA)
        return out + (["Razão (norma)"] if getattr(self, "aisc", None) else [])

    def abrir_propriedades(self, vista: str | None = None):
        """Clique num resultado (árvore): painel de propriedades no lugar da árvore, como o SOLIDWORKS Simulation."""
        if not self.proj:
            return
        vista = vista or self.cb_vista.currentText()
        self.pg.abrir(self.grafico, vista, self.vistas_resultado())
        self.pilha.setCurrentIndex(self._i_pg)
        self._docks["Estudo"].show()
        self._docks["Estudo"].raise_()

    def _sincronizar_escala(self):
        self.sp_escala.blockSignals(True)
        self.sp_escala.setValue(self.grafico.escala)
        self.sp_escala.setEnabled(not self.grafico.escala_auto)
        self.sp_escala.blockSignals(False)

    def _grafico_previa(self, opc):
        self.grafico = opc
        self._sincronizar_escala()
        self.desenhar()

    def _grafico_ok(self, opc):
        self.pilha.setCurrentIndex(0)
        self.opcoes_grafico(opc)

    def _grafico_cancelar(self, original):
        self.grafico = original
        self._sincronizar_escala()
        self.pilha.setCurrentIndex(0)
        self.desenhar()

    def _escala_mudou(self):
        from dataclasses import replace
        if self.sp_escala.value() != self.grafico.escala:
            self.grafico = replace(self.grafico, escala=self.sp_escala.value())
            self.cfg.setValue("grafico/opcoes", self.grafico.para_texto())
        self.desenhar()

    def _mascara_filtro(self, escalares, g):
        """Elementos coloridos pelo filtro do resultado (None = sem filtro). Região pela geometria indeformada."""
        self._filtro_msk = None
        f = getattr(self, "filtro", None)
        pf = f.parametros() if f is not None else None
        if pf is None or escalares is None:
            return None
        from interface.filtro_resultado import mascara
        meios = np.asarray(g["pontos"], float)[g["elementos"]].mean(axis=1)
        return mascara(escalares, g["barra"], meios, **pf)

    @staticmethod
    def _rotulos_no_filtro(pts, g, rot_p, msk) -> list[int]:
        """Índices dos rótulos de valor que ficam (o do elemento mais perto tem de estar no filtro)."""
        if not rot_p:
            return []
        meios = np.asarray(pts, float)[g["elementos"]].mean(axis=1)
        out = []
        for k, q in enumerate(rot_p):
            e = int(np.argmin(np.linalg.norm(meios - np.asarray(q, float), axis=1)))
            if msk[e]:
                out.append(k)
        return out

    def solidos_deformados(self, combo, pts_def, escalares=None) -> pv.PolyData | None:
        """Perfis 3D de todas as barras levados pela deformada da malha de cálculo (cada ponto do sólido anda como o
        eixo da barra naquela estação) e, com escalares por elemento, "resultado" em cada ponto (o do elemento em que
        ele cai) — para ver deformada, esforço e tensão no perfil, não só na linha."""
        from interface.perfil_ui import malha_perfis
        from nucleo import perfil_3d as P3
        m = self.proj.sap
        if len(m.barras) > 3000:
            return None
        g = self.proj.geometria(combo)
        _, mapa = self.proj.malha(combo)
        orig = g["pontos"]
        D = np.asarray(pts_def, float) - orig
        partes = []
        if sum(len(i["elementos"]) for i in mapa["barras"].values()) > 8000:
            return None                                       # malha enorme: fica nas linhas
        from nucleo.conversor_sap import deslocamentos_no
        for f, info in mapa["barras"].items():
            if f not in m.barras:
                continue
            b = m.barras[f]
            sec = m.secoes.get(b.get("secao"), {})
            xi, xj = m.juntas[b["i"]], m.juntas[b["j"]]
            oi = oj = np.zeros(3)
            if b.get("jt_off"):
                oi, oj = deslocamentos_no(m, f)
            L = float(np.linalg.norm(xj - xi))
            if L <= 0:
                continue
            cortes = np.asarray(info["estacoes"], float)
            for k, e in enumerate(info["elementos"]):
                a, c = cortes[k] / L, cortes[k + 1] / L
                pa = xi + (xj - xi) * a + oi + (oj - oi) * a      # um trecho do perfil por elemento: dobra com a
                pc = xi + (xj - xi) * c + oi + (oj - oi) * c      # deformada e cada trecho tem o seu valor
                try:
                    sol = malha_perfis([(P3.aneis_3d(pa, pc, sec, int(b.get("cardinal", 10) or 10),
                                                     float(b.get("ang", 0.0) or 0.0)), pc - pa)])
                except (KeyError, ZeroDivisionError, ValueError, FloatingPointError):
                    continue
                if sol is None or not sol.n_points:
                    continue
                V = np.asarray(sol.points, float)
                u = (pc - pa) / max(float(np.linalg.norm(pc - pa)), 1e-12)
                t = np.clip(((V - pa) @ u) / max(float(np.linalg.norm(pc - pa)), 1e-12), 0.0, 1.0)[:, None]
                ni, nj = g["elementos"][e - 1]
                sol.points = V + D[ni] * (1 - t) + D[nj] * t
                sol.point_data["resultado"] = np.full(len(V), float(escalares[e - 1]) if escalares is not None else 0.0)
                sol.cell_data["elem"] = np.full(sol.n_cells, e - 1)      # filtro do resultado (por elemento)
                partes.append(sol)
        if not partes:
            return None
        out = partes[0].merge(partes[1:]) if len(partes) > 1 else partes[0]
        return out.extract_surface() if not isinstance(out, pv.PolyData) else out

    @staticmethod
    def _linhas(pts, elem) -> pv.PolyData:
        linhas = np.hstack([np.full((len(elem), 1), 2), elem]).ravel()
        return pv.PolyData(np.asarray(pts, float), lines=linhas)

    # ---- seleção -----------------------------------------------------------------------------------------------
    # ---- painéis e desenho por clique -------------------------------------------------------------------------
    def maximizar_vista(self, sim=None):
        """Recolhe / mostra os painéis (Exibição, Modelo, Barra selecionada, Mensagens)."""
        sim = (not getattr(self, "_maximizada", False)) if sim is None else bool(sim)
        self._maximizada = sim
        if sim:
            self._docks_visiveis = [d for d in self._docks.values() if d.isVisible()]
            for d in self._docks.values():
                d.hide()
        else:
            for d in getattr(self, "_docks_visiveis", None) or self._docks.values():
                d.show()
        for a in (self.ac_max, self.ac_max_tb):
            a.blockSignals(True)
            a.setChecked(sim)
            a.blockSignals(False)

    def mostrando_resultado(self) -> bool:
        """A vista mostra um resultado (deformada, esforço, flambagem, razão da norma) e não o modelo."""
        if not self.proj:
            return False
        vista = self.cb_vista.currentText()
        if vista in ("Modelo (seções)", "Cargas", "Cargas (todas)"):
            return False
        if vista == "Razão (norma)":
            return bool(self.aisc)
        return self.rodada() is not None

    def voltar_ao_modelo(self):
        """Editar o modelo (esboço, membro, fixações/cargas) com um resultado na tela: volta à vista do modelo, como o
        SOLIDWORKS, senão o que se edita fica escondido sob a deformada."""
        if self.mostrando_resultado():
            self.cb_vista.setCurrentText("Modelo (seções)")

    def modo_tela_cheia_esboco(self, sim: bool):
        """Esboço / membro: só o painel do comando à esquerda e a vista (Mensagens viram a barra de status)."""
        d = self._docks["Mensagens"]
        if sim:
            self.voltar_ao_modelo()
            self._msg_visivel = not d.isHidden()
            d.hide()
        elif getattr(self, "_msg_visivel", True):
            d.show()

    def _cabecalho(self, pl, cab: str):
        """Texto do alto à esquerda, logo abaixo da barra de vista (que ocupa o alto, no centro)."""
        from vtkmodules.vtkRenderingCore import vtkTextActor
        from interface import barra_vista as B
        if not cab:
            pl.remove_actor("cabecalho")
            return
        w, h = pl.renderer.GetSize() if pl.renderer.GetSize()[1] else pl.window_size
        tx = vtkTextActor()
        tx.SetInput(cab)
        tp = tx.GetTextProperty()
        tp.SetFontSize(int(max(8, self._fonte() - 4) * 1.6))
        tp.SetColor(*self._cores()["texto_rgb"])
        tp.SetVerticalJustificationToTop()
        c = tx.GetPositionCoordinate()
        c.SetCoordinateSystemToNormalizedViewport()       # sem coordenada de referência (essa derrubava o VTK)
        c.SetValue(6 / max(w, 1), 1.0 - (B.TOPO + B.TAM + 6) / max(h, 1))
        pl.add_actor(tx, name="cabecalho", reset_camera=False, pickable=False)

    # ---- atualização -------------------------------------------------------------------------------------------
    def procurar_atualizacao(self, manual: bool = False, procurar=None):
        """Pergunta ao GitHub se há versão nova; se houver, mostra o diálogo com o log das alterações."""
        from interface.atualizacao_ui import Procurador, mostrar_resultado
        self._procurador = Procurador(self)
        self._procurador.achou.connect(lambda res: mostrar_resultado(self, res, self.cfg, manual=manual))
        if manual:
            self.log("Procurando atualizações no GitHub…")
        self._procurador.iniciar(procurar)

    def _abrir_pagina(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        from nucleo.atualizacao import PAGINA
        QDesktopServices.openUrl(QUrl(PAGINA))

    def _alca_painel(self, lado: str = "esquerda"):
        """Faixa fina entre um painel e a vista com a alça do SOLIDWORKS (clique esconde/mostra o painel)."""
        from PySide6.QtWidgets import QToolButton, QVBoxLayout
        dir_ = lado == "direita"
        w = QWidget()
        w.setObjectName("alca_painel_direita" if dir_ else "alca_painel")
        w.setFixedWidth(10)
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.addStretch(1)
        b = QToolButton(w)
        b.setObjectName("bt_alca_direita" if dir_ else "bt_alca")
        b.setFixedSize(10, 34)
        b.setText("▸" if dir_ else "◂")
        borda = ("border-right:none;border-radius:4px 0 0 4px" if dir_ else "border-left:none;border-radius:0 4px 4px 0")
        b.setToolTip("Esconder / mostrar o painel da direita (Modelo, Barra selecionada)" if dir_ else
                     "Esconder / mostrar o painel da esquerda (árvore do modelo)")
        b.setStyleSheet(f"QToolButton{{border:1px solid #8a8a8a;{borda};"
                        "font-size:9px;padding:0;background:#e9e9e9;color:#333}QToolButton:hover{background:#cfe3f7}")
        if dir_:
            b.clicked.connect(lambda: self.esconder_direita(not self.direita_escondida()))
            self.bt_alca_direita = b
        else:
            b.clicked.connect(lambda: self.esconder_esquerda(not self.esquerda_escondida()))
            self.bt_alca = b
        v.addWidget(b)
        v.addStretch(1)
        return w

    def direita_escondida(self) -> bool:
        return all(self._docks[n].isHidden() for n in ("Modelo", "Barra selecionada"))

    def esquerda_escondida(self) -> bool:
        return all(self._docks[n].isHidden() for n in ("Exibição", "Estudo"))

    def esconder_esquerda(self, sim: bool):
        """Esconde (sim) ou mostra o painel da esquerda (Árvore do modelo, Exibição), como a alça do SOLIDWORKS."""
        d_exib, d_est = self._docks["Exibição"], self._docks["Estudo"]
        for d in (d_exib, d_est):
            d.setHidden(sim)
        if not sim:
            d_est.raise_()
        self.bt_alca.setText("▸" if sim else "◂")

    def esconder_direita(self, sim: bool, quais=None):
        """Esconde (sim) ou mostra o painel da direita (Modelo, Barra selecionada). Devolve os que estavam visíveis."""
        docs = [self._docks[n] for n in ("Modelo", "Barra selecionada")]
        vis = [d for d in docs if not d.isHidden()]
        if sim:
            for d in docs:
                d.hide()
        else:
            for d in (quais or docs):
                d.show()
            if docs[0].isVisible():
                docs[0].raise_()
            if hasattr(self, "_tamanhos_docks"):
                self._tamanhos_docks()
                from PySide6.QtCore import QTimer
                QTimer.singleShot(0, self, self._tamanhos_docks)  # (preso à janela) de novo depois que o layout refaz os painéis
        if hasattr(self, "bt_alca_direita"):
            self.bt_alca_direita.setText("◂" if sim else "▸")
        if hasattr(self, "ac_direita"):
            self.ac_direita.blockSignals(True)
            self.ac_direita.setChecked(not sim)
            self.ac_direita.blockSignals(False)
        return vis

    def alternar_desenho(self, sim=None):
        if not self.proj:
            self._carregar(Projeto.novo())
        self.desenhando = (not self.desenhando) if sim is None else bool(sim)
        self.ac_desenhar.setChecked(self.desenhando)
        self._ponto_ini = None
        if self.desenhando:
            sec = self.editor.cb_secao_nova.currentText()
            self.log(f"Desenhar barra: clique no início e no fim (perfil {sec}; troque na aba Barras). Perto de um nó "
                     f"o clique gruda nele; fora, cai no plano Z = {self.sp_plano.value():.0f} mm, grade de "
                     f"{self.sp_grade.value():.0f} mm. Botão direito ou Esc termina a sequência; D sai do modo.")
        self.desenhar()

    def ponto_da_tela(self, x, y, tol_px=12.0):
        """Clique (pixels da vista, origem embaixo à esquerda) → (nó existente, xyz) ou (None, ponto no plano)."""
        ren = self.vista.renderer
        m = self.proj.sap
        melhor, dmin = None, tol_px
        for j, p in m.juntas.items():
            ren.SetWorldPoint(*p, 1.0)
            ren.WorldToDisplay()
            dx, dy, _ = ren.GetDisplayPoint()
            d = float(np.hypot(dx - x, dy - y))
            if d < dmin:
                melhor, dmin = j, d
        if melhor is not None:
            return melhor, m.juntas[melhor]
        raio = []
        for z in (0.0, 1.0):
            ren.SetDisplayPoint(x, y, z)
            ren.DisplayToWorld()
            w = ren.GetWorldPoint()
            raio.append(np.array(w[:3]) / w[3])
        a, b = raio
        zp = self.sp_plano.value()
        if abs(b[2] - a[2]) < 1e-9:                         # olhando paralelo ao plano: não dá para achar o ponto
            return None, None
        s = (zp - a[2]) / (b[2] - a[2])
        p = a + s * (b - a)
        g = self.sp_grade.value()
        p[:2] = np.round(p[:2] / g) * g
        p[2] = zp
        return None, p

    def clique_desenho(self, x, y):
        """Um clique no modo desenho: o 1º marca o início; cada clique seguinte cria uma barra até o ponto clicado."""
        from nucleo.modelador import adicionar_barra, adicionar_no, catalogo, secao_catalogo
        j, p = self.ponto_da_tela(x, y)
        if p is None:
            return None
        m = self.proj.sap
        if j is None:
            j = adicionar_no(m, *p)
        nova = None
        if self._ponto_ini is not None and self._ponto_ini != j:
            sec = self.editor.cb_secao_nova.currentText().strip()
            if sec not in m.secoes:
                if sec not in catalogo():
                    QMessageBox.warning(self, "Perfil", f"Escolha um perfil válido na aba Barras ({sec}).")
                    return None
                m.secoes[sec] = secao_catalogo(sec, "A36" if "A36" in m.materiais else next(iter(m.materiais)))
            nova = adicionar_barra(m, self._ponto_ini, j, sec)
            self.log(f"Barra {nova}: nós {self._ponto_ini} > {j} ({sec})")
        self._ponto_ini = j
        self.editor.recarregar()
        self._modelo_mudou()
        return nova

    def _clique_tela(self, obj, ev):
        if self.proj and self.ck_valores.isChecked() and getattr(self, "_rotulos_vista", None):
            k = self._rotulo_sob(*obj.GetEventPosition())
            if k is not None:                                    # pegou um valor: arrasta (não gira nem seleciona)
                self._arrasto_rot = k
                if self._tag_clique is not None and hasattr(obj, "GetCommand"):
                    obj.GetCommand(self._tag_clique).SetAbortFlag(1)
                return
        if self.proj and self.hud.clicar(*obj.GetEventPosition()):
            if self._tag_clique is not None and hasattr(obj, "GetCommand"):
                obj.GetCommand(self._tag_clique).SetAbortFlag(1)
            return
        if self.proj and self.canto.modo is not None and self.canto.clicar(*obj.GetEventPosition()):
            if self._tag_clique is not None and hasattr(obj, "GetCommand"):
                obj.GetCommand(self._tag_clique).SetAbortFlag(1)
            return
        if self.proj and (self.esb.ativo or self.esb.membro or self.esb.escolhendo):
            if self._tag_clique is not None and hasattr(obj, "GetCommand"):
                obj.GetCommand(self._tag_clique).SetAbortFlag(1)   # no esboço o botão esquerdo não gira a vista
            x, y = obj.GetEventPosition()
            if getattr(obj, "GetRepeatCount", lambda: 0)() and self.esb.duplo_clique(x, y):
                return
            self.esb.clique(x, y)
            return
        if self.pm_ativo and self.proj:
            x, y = obj.GetEventPosition()
            self.pm.alternar(self.entidade_pm(x, y))
            return
        if self.desenhando and self.proj:
            x, y = obj.GetEventPosition()
            self.clique_desenho(x, y)

    def _soltou(self, obj, ev):
        if getattr(self, "_arrasto_rot", None) is not None:
            k, self._arrasto_rot = self._arrasto_rot, None
            self.arrastar_rotulo(k, *obj.GetEventPosition(), soltar=True)
            obj.GetCommand(self._tag_soltar).SetAbortFlag(1)
            return
        if self.proj and self.esb.ativo and self.esb.arrasto is not None:
            obj.GetCommand(self._tag_soltar).SetAbortFlag(1)
            self.esb.soltar(*obj.GetEventPosition())

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        if ev.type() == QEvent.KeyPress and getattr(self, "esb", None) is not None and \
                (self.esb.ativo or self.esb.membro or self.pm_ativo or self.esb.escolhendo) and \
                ev.key() in (Qt.Key_Escape, Qt.Key_Delete, Qt.Key_Return, Qt.Key_Enter):
            self.keyPressEvent(ev)                      # a vista 3D (VTK) engolia essas teclas
            return True
        if ev.type() in (QEvent.KeyPress, QEvent.ShortcutOverride) and ev.key() == Qt.Key_Tab and                 getattr(self, "esb", None) is not None and self.esb.ativo and self.esb.modo3d:
            if ev.type() == QEvent.KeyPress:            # Tab do esboço 3D (o Qt usaria para trocar o foco)
                self.esb.tab_3d()
            ev.accept()
            return True
        if obj is self.vista.interactor and getattr(self, "nav", None) is not None and self.proj and \
                self.nav.filtro(obj, ev):
            return True
        return super().eventFilter(obj, ev)

    def _mouse_moveu(self, obj, ev):
        if getattr(self, "_arrasto_rot", None) is not None:
            import time
            agora = time.monotonic()
            if agora - getattr(self, "_t_arrasto", 0) > 0.06:      # ~15 quadros/s enquanto arrasta
                self._t_arrasto = agora
                self.arrastar_rotulo(self._arrasto_rot, *obj.GetEventPosition())
            return
        if self.proj:
            try:
                if self.hud.passar(*obj.GetEventPosition()):
                    return
            except Exception:  # noqa: BLE001 — realce é só visual
                pass
        if self.proj and self.canto.modo is not None:
            try:
                if self.canto.passar(*obj.GetEventPosition()):
                    return
            except Exception:  # noqa: BLE001 — realce é só visual
                pass
        if self.proj and self.pm_ativo and self.pm.modo in ("fixacao", "link"):   # realça o nó/linha sob o cursor
            try:
                e = self.entidade_pm(*obj.GetEventPosition())
            except Exception:  # noqa: BLE001 — realce é só visual
                e = None
            if e != self._pm_sob:
                self._pm_sob = e
                self.desenhar()
            return
        if self.proj and (self.esb.ativo or self.esb.escolhendo):
            try:
                self.esb.mover(*obj.GetEventPosition())
            except Exception:  # noqa: BLE001 — prévia é só visual
                pass

    def _fim_sequencia(self, obj=None, ev=None):
        if self.esb.ativo and self.esb.ini is not None:
            if self._tag_direito is not None and hasattr(obj, "GetCommand"):
                obj.GetCommand(self._tag_direito).SetAbortFlag(1)
            self.esb.fim_cadeia()
            return
        if self.desenhando:
            self._ponto_ini = None
            self.log("Sequência de barras terminada (clique para começar outra; D sai do modo).")

    def keyPressEvent(self, ev):
        if self.esb.escolhendo and ev.key() == Qt.Key_Escape:
            self.esb.cancelar_escolha()
            return
        if self.esb.membro:
            if ev.key() == Qt.Key_Escape:
                self.esb.fechar_membro()
                return
            if ev.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.esb.aplicar_membro()
                return
        if self.esb.ativo:
            if ev.key() == Qt.Key_Escape:
                if self.esb.arrasto is not None:
                    self.esb.arrasto = None
                elif self.esb.ferramenta == "cota":        # Cota inteligente fica ativa até o Esc (SOLIDWORKS)
                    self.esb.usar("selecionar")
                elif self.esb.ini is not None or self.esb.pts or self.esb._cota_pend:
                    self.esb.fim_cadeia()
                elif self.esb.sel or self.esb.sel_ext:
                    self.esb.limpar_selecao()          # Esc tira a seleção (como no SOLIDWORKS)
                elif self.esb.ferramenta != "selecionar":
                    self.esb.usar("selecionar")
                return
            if ev.key() == Qt.Key_Delete:
                self.esb.apagar_selecionadas()
                return
            if ev.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.esb.inserir_digitado()
                return
        if ev.key() == Qt.Key_Escape and self.pm_ativo:
            self.fechar_pm()
            return
        if ev.key() in (Qt.Key_Return, Qt.Key_Enter) and self.pm_ativo:
            self._pm_ok()
            return
        if ev.key() == Qt.Key_Escape and self.desenhando:
            self._fim_sequencia()
            return
        super().keyPressEvent(ev)

    def _clicou(self, cel):
        if self.desenhando or self.pm_ativo or self.esb.ativo or self.esb.membro or self.esb.escolhendo:
            return
        if cel is None or "barra" not in cel.cell_data or not cel.n_cells:
            return
        self.selecionar(int(cel.cell_data["barra"][0]))

    def selecionar(self, frame: int):
        if not self.proj or frame not in self.proj.sap.barras:
            return
        self.barra_sel = frame
        self.editor.selecionar_barra(frame)
        if hasattr(self, "res_painel"):
            self.res_painel.selecionar_barra(frame)
        b = self.proj.sap.barras[frame]
        L = float(np.linalg.norm(self.proj.sap.juntas[b["j"]] - self.proj.sap.juntas[b["i"]]))
        txt = f"<b>Barra {frame}</b> — {b['secao']}, L = {L:.0f} mm, nós {b['i']}→{b['j']}"
        if frame in self.aisc:
            r = self.aisc[frame]
            cor = "#c62828" if r["razao"] > 1 else "#2e7d32"
            txt += (f"<br>{r.get('norma', 'AISC 360-16')} ({r['metodo']}): <b style='color:{cor}'>razão {r['razao']:.3f}</b> — "
                    f"{r['eq']}, {r['combo']}, x = {r['estacao']:.0f} mm")
        rod = self.rodada()
        self.tb_est.setRowCount(0)
        if rod and rod.final.esforcos is not None:
            txt += f"<br>Esforços: {rod.combo} — {ANALISES[rod.analise]}"
            lin = self.proj.esforcos_barra(rod, frame, self.sl_passo.value())
            self.tb_est.setRowCount(len(lin))
            for i, r in enumerate(lin):
                for j, k in enumerate(("Station", "P", "V2", "V3", "T", "M2", "M3")):
                    self.tb_est.setItem(i, j, QTableWidgetItem(f"{r[k]:.0f}" if j == 0 else f"{r[k]:.3f}"))
        self.lb_barra.setText(txt)
        self.bt_passo.setEnabled(frame in self.aisc)
        self.desenhar()

    def passo_a_passo(self, frame: int | None = None):
        """Passo a passo da verificação da barra (a selecionada): ficha do SAP2000, flambagem e interação."""
        f = self.barra_sel if frame is None else frame
        if not self.proj or f not in getattr(self, "aisc", {}):
            QMessageBox.information(self, "Passo a passo", "Verifique pela norma primeiro (F6, aba 5 Resultados).")
            return None
        from interface.referencia_ui import JanelaBarra
        if getattr(self, "janela_barra", None) is None:
            self.janela_barra = JanelaBarra(self)
        self.janela_barra.mostrar(self.proj, f, self.aisc[f])
        self.janela_barra.show()
        self.janela_barra.raise_()
        return self.janela_barra

    # ---- estudo (estilo SOLIDWORKS Simulation) --------------------------------------------------------------
    def abrir_pm(self, modo: str, padrao: str | None = None, editando=None):
        if not self.proj:
            self.novo()
        if self.desenhando:
            self.alternar_desenho(False)
        if self.esb.ativo:
            self.esb.sair(True)
        if self.esb.membro:
            self.esb.fechar_membro(redesenhar=False)
        self.voltar_ao_modelo()
        m = self.proj.sap
        if modo not in ("fixacao", "link", "vento") and padrao is None and not editando:
            atual = self.cb_combo.currentText()
            padrao = atual if atual in m.padroes else next(iter(m.padroes), "DEAD")
        self.pm.abrir(modo, m, padrao, editando)
        self.pilha.setCurrentIndex(1)
        self._docks["Estudo"].show()
        self._docks["Estudo"].raise_()
        self.pm_ativo = True
        if modo not in ("fixacao", "link", "vento"):
            self._pm_padrao(self.pm.cb_padrao.currentText())
        self.desenhar()

    def abrir_vento(self, preencher=None, escolhidas: list[int] | None = None):
        """Vento NBR 6123 (aba 3): escolhe velocidade, fatores, direção, plano e perfis; cria o padrão
        VENTO_NBR6123_<direção> com as forças de arrasto nas barras. preencher(diálogo) → bool: testes (sem exec)."""
        from interface.vento_ui import DialogoVento
        if not self.proj:
            self.novo()
        m = self.proj.sap
        if not m.barras:
            QMessageBox.information(self, "Vento", "Desenhe as barras antes de aplicar o vento.")
            return None
        d = DialogoVento(self, m, self._dados_vento(), escolhidas)
        ok = preencher(d) if preencher is not None else d.exec() == QDialog.Accepted
        if not ok:
            return None
        if d.pedir_selecao:                              # escolher as barras na vista; ✓ volta ao diálogo
            self.cfg.setValue("vento/param", json.dumps(d.dados(), ensure_ascii=False))
            self.abrir_pm("vento")
            self.pm.definir_selecao(list(d.escolhidas))
            return None
        res = d.aplicar()
        self.cfg.setValue("vento/param", json.dumps(d.dados(), ensure_ascii=False))
        p = d.padrao()
        tot = sum(sum((b - a) * (qa + qb) / 2 for a, b, qa, qb in c.trechos) for c in m.padroes[p].barras) / 1e3
        self.log(f"{p}: vento em {len(res)} barra(s) — q no topo {max((r.q for r in res), default=0):.0f} N/m², "
                 f"resultante {tot:.2f} kN ({d.descricao()})")
        self.editor.recarregar()
        self._modelo_mudou()
        self.cb_combo.setCurrentText(p)
        self.cb_vista.setCurrentText("Cargas")
        self.desenhar()
        return res

    def _dados_vento(self) -> dict:
        try:
            return json.loads(self.cfg.value("vento/param", "") or "{}")
        except (TypeError, ValueError):
            return {}

    def _pm_padrao(self, p):
        """Padrão escolhido no PropertyManager → a vista mostra as cargas que já existem nele."""
        if self.pm_ativo and self.proj and p in self.proj.sap.padroes:
            self.cb_combo.setCurrentText(p)
            self.cb_vista.setCurrentText("Cargas")

    def fechar_pm(self, redesenhar=True):
        self.pm_ativo = False
        self._pm_sob = None
        if hasattr(self, "pilha"):
            self.pilha.setCurrentIndex(0)
        if redesenhar:
            self.desenhar()

    def _pm_ok(self):
        if self.pm.modo == "vento":                       # barras do vento escolhidas: volta ao diálogo do vento
            sel = [e for e in self.pm.sel if not isinstance(e, tuple)]
            self.fechar_pm(redesenhar=False)
            self.abrir_vento(escolhidas=sel)
            return True
        try:
            msg = self.pm.aplicar()
        except ValueError as e:
            QMessageBox.warning(self, self.pm.lb_titulo.text(), str(e))
            return False
        self.log(msg)
        self.destaque = None
        self.fechar_pm(redesenhar=False)
        self.editor.recarregar()
        self._modelo_mudou()
        return True

    def _arvore_escolheu(self, ch):
        if not ch or not self.proj:
            return
        if self.esb.escolhendo:                            # escolhendo o plano do esboço: clique no plano da árvore
            if ch[0] in ("plano", "linha", "arco"):
                self.esb.escolher_plano(ch[1])
            return
        self.destaque = ch
        tipo = ch[0]
        if tipo in ("padrao", "grupo_nodal", "grupo_dist", "peso_proprio", "nodal", "dist"):
            self.cb_combo.setCurrentText(ch[1])
            self.cb_vista.setCurrentText("Cargas")
        elif tipo == "resultado":
            self.mostrar_resultado(ch[1])
            self.abrir_propriedades(ch[1])
            return
        elif tipo == "combo":
            self.cb_combo.setCurrentText(ch[1])
            self.cb_vista.setCurrentText("Cargas")
        elif tipo == "grupo_cargas":
            self.cb_vista.setCurrentText("Cargas (todas)")
        self.desenhar()

    def nova_combinacao(self, editando: str | None = None, preencher=None):
        """Nova combinação (ou editar a existente): diálogo com os padrões, o fator de cada um, o tipo e se entra na
        verificação. preencher(diálogo) → True/False: testes (sem exec)."""
        from interface.combinacao_ui import DialogoCombinacao
        if not self.proj:
            self.novo()
        m = self.proj.sap
        if editando is not None and editando not in m.combos:
            editando = None                                # escolhido é um padrão: cria nova
        if not m.padroes:
            QMessageBox.information(self, "Combinação", "Crie antes os padrões de carga (Cargas externas).")
            return None
        d = DialogoCombinacao(self, m, editando)
        ok = preencher(d) if preencher is not None else d.exec() == QDialog.Accepted
        if not ok or d.nome is None:
            return None
        self.log(f"Combinação {d.nome} = {self._formula(d.nome)}" + (" (editada)" if editando else ""))
        self.editor.recarregar()
        self._modelo_mudou()
        self.cb_combo.setCurrentText(d.nome)
        self.desenhar()
        return d.nome

    def gerar_combinacoes_norma(self) -> list[str]:
        """Combinações da norma do modelo (como o botão da aba Norma) e já escolhe a 1ª na caixa."""
        if not self.proj:
            return []
        if not self.proj.sap.padroes:
            QMessageBox.information(self, "Combinações", "Crie antes os padrões de carga (Cargas externas).")
            return []
        nomes = self.editor._gerar_combos()
        if nomes:
            self._lista_combos()
            self.cb_combo.setCurrentText(nomes[0])
            self.log(f"{len(nomes)} combinação(ões) da norma criadas: {', '.join(nomes[:8])}" +
                     ("…" if len(nomes) > 8 else ""))
            self.desenhar()
        return nomes

    def sugestao_combinacoes(self, preencher=None) -> list[str]:
        """Sugestão: mostra as combinações que a norma geraria com os padrões do modelo e cria as marcadas.
        preencher(diálogo) → True/False: testes (sem exec)."""
        from interface.sugestao_combos_ui import DialogoSugestao
        if not self.proj:
            return []
        if not self.proj.sap.padroes:
            QMessageBox.information(self, "Combinações", "Crie antes os padrões de carga (Cargas externas).")
            return []
        d = DialogoSugestao(self, self.proj.sap)
        ok = preencher(d) if preencher is not None else d.exec() == QDialog.Accepted
        if not ok:
            return []
        nomes = d.criar(self.proj)
        self.editor.recarregar()
        self._modelo_mudou()
        self._lista_combos()
        if nomes:
            self.cb_combo.setCurrentText(nomes[0])
        self.log(f"{len(nomes)} combinação(ões) sugerida(s) pela {d.norma()} criadas: {', '.join(nomes[:8])}" +
                 ("…" if len(nomes) > 8 else ""))
        self.desenhar()
        return nomes

    def _formula(self, nome):
        from nucleo.modelador import formula_combinacao
        return formula_combinacao(self.proj.sap.combos[nome]["casos"])

    def _arvore_editar(self, ch):
        """Duplo clique na árvore (como no FeatureManager): abre o comando que edita o item."""
        if ch[0] in ("combo", "grupo_combos"):
            self.nova_combinacao(ch[1] if ch[0] == "combo" else None)
            return
        if ch[0] in ("plano", "linha", "arco"):
            self.esb.entrar(plano=ch[1], ferramenta="selecionar")
            if ch[0] == "linha":
                k = next((i for i, ln in enumerate(self.esb.linhas) if ln["id"] == ch[2]), None)
                if k is not None:
                    self.esb.selecionar([k])
            elif ch[0] == "arco":
                self.esb.selecionar([], [f"A{ch[2]}"])
            return
        if ch[0] == "membro":
            self.esb.editar_membro(ch[1], ch[2], ch[3])
            return
        if ch[0] in ("grupo_pecas", "secao"):
            self.esb.abrir_membro()
            return
        if ch[0] == "material":
            self.mostrar_aba("Materiais")
            return
        if ch[0] == "peso_proprio":
            self._arvore_acao("peso_proprio", ch[1])
            return
        self.abrir_pm(ch[0], editando=ch)

    def _arvore_excluir(self, ch):
        from interface.pt import perguntar
        if ch[0] == "padrao" and perguntar(self, "Excluir padrão", f"Excluir o padrão {ch[1]} e todas as "
                                                      "cargas dele?") != QMessageBox.Yes:
            return
        self.log(excluir_item(self.proj.sap, ch))
        self.destaque = None
        self.editor.recarregar()
        self._modelo_mudou()

    def mostrar_aba(self, titulo: str):
        """Aba do painel Modelo (Nós, Barras, Seções, Materiais, Cargas, Combinações, Norma)."""
        self.esconder_direita(False)
        d = self._docks["Modelo"]
        d.show()
        d.raise_()
        ab = self.editor.abas
        for k in range(ab.count()):
            if ab.tabText(k) == titulo:
                ab.setCurrentIndex(k)
                return True
        return False

    def editar_material(self, chave, escolher=None):
        """Editar material (SW): diálogo Material para as barras do membro (ou de todos os membros); OK troca."""
        from interface.material_ui import escolher_material
        from nucleo import modelador as M
        if not self.proj:
            return None
        m = self.proj.sap
        if chave and chave[0] == "membro":
            from nucleo.arvore_modelo import grupos_membros
            barras = list(grupos_membros(m).get(tuple(chave[1:]), []))
        else:
            barras = list(m.barras)
        if not barras:
            return None
        mats = {m.secoes.get(m.barras[f]["secao"], {}).get("Material") for f in barras}
        atual = next(iter(mats)) if len(mats) == 1 else None
        mt = (escolher or escolher_material)(self, atual, f"Editar material — {len(barras)} barra(s)")
        if mt is None:
            return None
        novas = M.aplicar_material(m, barras, mt.nome_modelo, mt.props())
        self.modificado = True
        self.log(f"Material {mt.nome_modelo} ({mt.biblioteca} › {mt.nome}) em {len(barras)} barra(s): "
                 + ", ".join(sorted(set(novas.values()))))
        self.editor.recarregar()
        self._modelo_mudou()
        self.desenhar()
        return novas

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
        from PySide6.QtGui import QActionGroup
        mt = m.addMenu("Tema")
        grupo = QActionGroup(mt)
        for nome, rot in (("claro", "Claro"), ("escuro", "Escuro")):
            a = mt.addAction(rot)
            a.setCheckable(True)
            a.setChecked(self.tema == nome)
            grupo.addAction(a)
            a.triggered.connect(lambda _=False, n=nome: self.definir_tema(n))
        m.addAction("Opções do gráfico (unidades, casas, legenda)…", lambda: self.opcoes_grafico())
        m.addAction("Cores das linhas (por perfil / material)…", lambda: self.cores_linhas())
        m.addSection("Catálogo e programa")
        m.addAction("Meus perfis (catálogo)…", lambda: self.meus_perfis())
        m.addAction("Atalhos de teclado…", lambda: self.mostrar_atalhos())
        return m

    def _ligar_valores_legenda(self):
        """Botões Valores/Legenda (aba Resultados) ↔ caixas do painel Exibição: um espelha o outro."""
        for a, ck in ((getattr(self, "ac_valores", None), self.ck_valores),
                      (getattr(self, "ac_legenda", None), self.ck_legenda)):
            if a is None:
                continue
            a.setChecked(ck.isChecked())
            a.toggled.connect(ck.setChecked)
            ck.toggled.connect(lambda on, a=a: a.isChecked() != on and a.setChecked(on))

    def meus_perfis(self, exec_: bool = True):
        """Catálogo do usuário (criar/editar/remover perfis) — o seletor de perfis passa a listá-los."""
        from interface.meus_perfis_ui import DialogoMeusPerfis
        d = DialogoMeusPerfis(self)
        if not exec_:
            return d
        d.exec()
        if getattr(self, "esb", None) is not None and hasattr(self.esb, "recarregar_perfis"):
            self.esb.recarregar_perfis()
        return d

    def editar_perfil(self, chave, editar=None):
        """Editar perfil das barras do membro (ou de todos os membros): diálogo com forma, dimensões e propriedades
        recalculadas; OK grava a seção editada e a atribui às barras."""
        from interface.perfil_editar_ui import editar_perfil, nome_livre
        from nucleo.modelador import catalogo
        if not self.proj:
            return None
        m = self.proj.sap
        if chave and chave[0] == "membro":
            from nucleo.arvore_modelo import grupos_membros
            barras = list(grupos_membros(m).get(tuple(chave[1:]), []))
        else:
            barras = list(m.barras)
        if not barras:
            return None
        nome = m.barras[barras[0]]["secao"]
        sec = m.secoes.get(nome)
        if sec is None:
            return None
        mat = sec.get("Material", "A36")
        gama = float((m.materiais.get(mat) or {}).get("gama", 7.849e-5) or 7.849e-5)
        r = (editar or editar_perfil)(self, sec, nome, mat, catalogo().get(sec.get("Perfil") or nome), gama)
        if not r:
            return None
        novo, s = r
        novo = nome_livre(m, novo, barras)
        s["SectionName"] = novo
        m.secoes[novo] = s
        for f in barras:
            m.barras[f]["secao"] = novo
        self.modificado = True
        self.log(f"Perfil editado {novo} (de {nome}) em {len(barras)} barra(s): A = {s['Area'] / 100:.2f} cm², "
                 f"I33 = {s['I33'] / 1e4:.4g} cm⁴, I22 = {s['I22'] / 1e4:.4g} cm⁴")
        self.editor.recarregar()
        self._modelo_mudou()
        self.desenhar()
        return novo

    def _arvore_acao(self, acao, p):
        if acao == "nova_combo":
            return self.nova_combinacao(p)
        if acao == "membro":
            self.esb.abrir_membro()
            return
        if acao == "editar_perfil":
            return self.editar_perfil(p)
        if acao == "material":
            self.editar_material(p)
            return
        if acao in ("fixacao", "link", "nodal", "dist"):
            self.abrir_pm(acao, p)
            return
        if not self.proj:
            self.novo()
        m = self.proj.sap
        if acao == "novo_padrao":
            nm, ok = QInputDialog.getText(self, "Novo padrão de carga", "Nome (ex.: LIVE, VENTO_X):")
            nm = nm.strip().replace(" ", "_")
            if ok and nm and nm not in m.padroes:
                from nucleo.conversor_sap import Padrao
                m.padroes[nm] = Padrao(nm)
                self.log(f"Padrão {nm} criado")
        elif acao == "peso_proprio":
            if p is None:
                p, ok = QInputDialog.getItem(self, "Gravidade", "Padrão de carga:", list(m.padroes), 0, False)
                if not ok:
                    return
            f, ok = QInputDialog.getDouble(self, "Gravidade (peso próprio)", f"Multiplicador do peso próprio em {p} "
                                           "(1 = peso da estrutura; 0 = sem):", m.padroes[p].peso_proprio, 0, 10, 3)
            if not ok:
                return
            m.padroes[p].peso_proprio = f
            self.log(f"{p}: peso próprio × {f:g}")
        elif acao == "so_este":
            self.arvore.ocultos = set(m.padroes) - {p}
            self.arvore.carregar(m)
            self._arvore_resultados()
            self.cb_vista.setCurrentText("Cargas (todas)")
            self.desenhar()
            return
        self.editor.recarregar()
        self._modelo_mudou()

    def entidade_pm(self, x, y):
        """Entidade do clique no PropertyManager. Fixação: o nó, ou, longe de nó, a linha (barra) inteira —
        ("barra", f) — como fixar uma aresta no SOLIDWORKS."""
        e = self.entidade_na_tela(x, y, self.pm.alvo)
        if e is None and self.pm.modo == "area":                       # dentro de um painel fechado: o painel
            return self.painel_na_tela(x, y)
        if e is None and self.pm.modo == "fixacao":
            f = self.entidade_na_tela(x, y, "barras")
            e = ("barra", f) if f is not None else None
        return e

    def painel_na_tela(self, x, y):
        """Painel fechado (3 ou 4 barras, sem nó por dentro) sob o cursor → ("painel", nós) ou None."""
        from matplotlib.path import Path as _Caminho
        from nucleo.modelador import paineis_fechados
        m, ren = self.proj.sap, self.vista.renderer
        achados = []
        for c in paineis_fechados(m):
            P = []
            for j in c:
                ren.SetWorldPoint(*m.juntas[j], 1.0)
                ren.WorldToDisplay()
                P.append(ren.GetDisplayPoint()[:2])
            P = np.array(P)
            if _Caminho(P).contains_point((x, y)):
                area = 0.5 * abs(np.dot(P[:, 0], np.roll(P[:, 1], 1)) - np.dot(P[:, 1], np.roll(P[:, 0], 1)))
                achados.append((area, tuple(c)))
        return ("painel", min(achados)[1]) if achados else None

    def entidade_na_tela(self, x, y, alvo: str, tol_px: float = 12.0):
        """Nó (alvo "nos") ou barra (alvo "barras") mais perto do clique, em pixels da vista; None se longe."""
        m, ren = self.proj.sap, self.vista.renderer
        tela = {}
        for j, p in m.juntas.items():
            ren.SetWorldPoint(*p, 1.0)
            ren.WorldToDisplay()
            tela[j] = np.array(ren.GetDisplayPoint()[:2])
        c = np.array([x, y], float)
        melhor, dmin = None, tol_px
        if alvo == "nos":
            for j, q in tela.items():
                d = float(np.linalg.norm(q - c))
                if d < dmin:
                    melhor, dmin = j, d
            return melhor
        for f, b in m.barras.items():
            a, bb = tela[b["i"]], tela[b["j"]]
            v = bb - a
            s = float(np.clip((c - a) @ v / max(v @ v, 1e-12), 0, 1))
            d = float(np.linalg.norm(a + v * s - c))
            if d < dmin:
                melhor, dmin = f, d
        return melhor

    def _perfis_3d(self, pl, cores_g: dict, md: str = "perfil"):
        """Forma real dos perfis (mesma cor da linha/legenda: por perfil, material ou única), no ponto de inserção e
        na rotação de cada barra."""
        from nucleo import cores_modelo as CM
        from interface.perfil_ui import COR_SEL_ARESTA, COR_SEL_SOLIDO, desenhar_solido, malha_modelo
        m = self.proj.sap
        if len(m.barras) > 3000:                                   # modelo enorme: só as linhas
            return
        sel = self.barras_realcadas()
        trocando = self.esb.barras_em_previa()                     # Membro estrutural: a prévia toma o lugar delas
        sel -= trocando
        for k, (g, cor) in enumerate(cores_g.items()):
            fs_g = [f for f in m.barras if CM.grupo_da_barra(m, f, md) == g and f not in sel and f not in trocando]
            if not fs_g:
                continue
            desenhar_solido(pl, malha_modelo(m, fs_g), CM.rgb(cor), nome=f"perfil_{k}",
                            opacidade=self.OPACO_NAO_SEL if sel else 1.0)      # com seleção, o resto esmaece
        if sel:                                                    # selecionados: azul claro com arestas azuis
            desenhar_solido(pl, malha_modelo(m, [f for f in sel if f in m.barras]), COR_SEL_SOLIDO,
                            arestas=COR_SEL_ARESTA, largura=2.0, nome="perfil_sel")

    OPACO_NAO_SEL = 0.3

    def barras_realcadas(self) -> set:
        """Barras selecionadas: a clicada na vista, a seleção do PropertyManager e o membro/seção escolhido na árvore."""
        if not self.proj:
            return set()
        m = self.proj.sap
        out = {self.barra_sel} if self.barra_sel in m.barras else set()
        if self.pm_ativo and self.pm.alvo != "nos":
            out |= set(self.pm.sel)
        elif self.pm_ativo and self.pm.modo == "fixacao":                # linhas escolhidas para fixar
            out |= {e[1] for e in self.pm.sel if isinstance(e, tuple)}
        elif self.destaque and self.destaque[0] == "secao":
            out |= {f for f, b in m.barras.items() if b["secao"] == self.destaque[1]}
        elif self.destaque and self.destaque[0] == "membro":
            from nucleo.arvore_modelo import grupos_membros
            out |= set(grupos_membros(m).get(tuple(self.destaque[1:]), []))
        return {f for f in out if f in m.barras}

    def _realce_plano(self, pl, m, cor):
        """Plano escolhido na árvore: retângulo translúcido + as linhas do esboço dele (ou a linha/arco escolhido)."""
        from nucleo import arvore_modelo as A
        from nucleo import esboco as S
        from nucleo import esboco_geo as G
        e = S.esboco_do_modelo(m)
        ch = self.destaque
        plano = next((p for p in S.planos_do_modelo(m) if p.nome == ch[1]), None)
        if ch[0] == "linha":
            ls = [ln for ln in e["linhas"] if ln["id"] == ch[2]]
            arcs = []
        elif ch[0] == "arco":
            ls, arcs = [], [o for o in e["arcos"] if o["id"] == ch[2]]
        elif plano is None:                                       # esboço 3D
            ls, arcs = [e["linhas"][k] for k in A.linhas_3d(m)], []
        else:
            ents = A.entidades_do_plano(m, plano)
            ls, arcs = [e["linhas"][k] for k in ents["linhas"]], [e["arcos"][k] for k in ents["arcos"]]
        if plano is not None:
            P = [plano.para_2d(q) for q in list(m.juntas.values()) + S.pontos_do_esboco(m)] or [np.zeros(2)]
            P = np.array(P)
            lo, hi = P.min(axis=0), P.max(axis=0)
            f = max(0.1 * float((hi - lo).max()), 500.0)
            cs = [plano.para_3d(c) for c in ((lo[0] - f, lo[1] - f), (hi[0] + f, lo[1] - f), (hi[0] + f, hi[1] + f),
                                              (lo[0] - f, hi[1] + f))]
            ret = pv.PolyData(np.array(cs), faces=[4, 0, 1, 2, 3])
            pl.add_mesh(ret, color="#4fc3f7", opacity=0.15, pickable=False)
            pl.add_mesh(ret.extract_feature_edges(boundary_edges=True, feature_edges=False, manifold_edges=False),
                        color="#0288d1", line_width=2, pickable=False)
        segs = [(ln["a"], ln["b"]) for ln in ls]
        for o in arcs:
            Q = G.pontos_arco(o, 4.0)
            segs += [(Q[i], Q[i + 1]) for i in range(len(Q) - 1)]
        if segs:
            pl.add_mesh(pv.line_segments_from_points(np.array(segs).reshape(-1, 3)), color=cor, line_width=6,
                        pickable=False)

    def _realces(self, pl):
        """Seleção do PropertyManager (laranja) e item escolhido na árvore (ciano)."""
        if not self.proj:
            return
        m, s = self.proj.sap, 0.012 * self._tam()
        nos, barras, cor = [], [], "#ff6d00"
        if self.pm_ativo:
            if self.pm.modo == "fixacao":
                self._pontos_fixacao(pl)
                barras.extend(e[1] for e in self.pm.sel if isinstance(e, tuple))
                nos.extend(e for e in self.pm.sel if not isinstance(e, tuple))
                self._previa_apoio(pl)
            elif self.pm.modo == "area":                         # barras do contorno + prévia das áreas fechadas
                barras.extend(e for e in self.pm.sel if not isinstance(e, tuple))
                cs, _ = self.pm.contornos_area()
                for c in cs:
                    P = np.array([m.juntas[j] for j in c])
                    pl.add_mesh(pv.PolyData(P, faces=[len(c)] + list(range(len(c)))), color="#ffb74d",
                                opacity=0.55, pickable=False)
                for e in self.pm.sel:
                    if isinstance(e, tuple) and e[0] == "painel":
                        barras.extend(f for f, b in m.barras.items() if b["i"] in e[1] and b["j"] in e[1])
            elif self.pm.modo == "link":                         # nós (soltos também) + prévia dos links em verde
                self._pontos_fixacao(pl)
                nos.extend(self.pm.sel)
                self._desenhar_links(pl, self.pm.pares_link(), cor="#43a047", nome="previa_link", largura=5)
            else:
                (nos if self.pm.alvo == "nos" else barras).extend(self.pm.sel)
        elif self.destaque:
            cor = "#00b8d4"
            if self.destaque[0] == "secao":
                barras = [f for f, b in m.barras.items() if b["secao"] == self.destaque[1]]
            elif self.destaque[0] == "membro":
                from nucleo.arvore_modelo import grupos_membros
                barras = grupos_membros(m).get(tuple(self.destaque[1:]), [])
            elif self.destaque[0] in ("plano", "linha", "arco") and not self.esb.ativo:
                self._realce_plano(pl, m, cor)
            elif self.destaque[0] == "fixacao":
                nos = [self.destaque[1]]
            elif self.destaque[0] == "link" and self.destaque[1] in m.links:
                lk = m.links[self.destaque[1]]
                nos = [lk["i"], lk["j"]]
                self._desenhar_links(pl, [(lk["i"], lk["j"])], cor=cor, nome="link_destaque", largura=6)
            elif self.destaque[0] == "grupo_links":
                self._desenhar_links(pl, [(lk["i"], lk["j"]) for lk in m.links.values()], cor=cor,
                                     nome="link_destaque", largura=6)
            elif self.destaque[0] == "nodal" and self.cb_vista.currentText().startswith("Cargas"):
                p, k = self.destaque[1:]
                if k < len(m.padroes.get(p, Padrao_vazio).nos):
                    nos = [m.padroes[p].nos[k][0]]
            elif self.destaque[0] == "dist" and self.cb_vista.currentText().startswith("Cargas"):
                p, k = self.destaque[1:]
                if k < len(m.padroes.get(p, Padrao_vazio).barras):
                    barras = [m.padroes[p].barras[k].barra]
        barras = [f for f in barras if f in m.barras]
        nos = [j for j in nos if j in m.juntas]
        if barras:
            pts = np.array([[m.juntas[m.barras[f][k]] for k in ("i", "j")] for f in barras]).reshape(-1, 3)
            el = np.arange(len(pts)).reshape(-1, 2)
            pl.add_mesh(self._linhas(pts, el), color=cor, line_width=8, pickable=False)
        if nos:
            pl.add_mesh(pv.PolyData(np.array([m.juntas[j] for j in nos])), color=cor, point_size=16,
                        render_points_as_spheres=True, pickable=False)
        if self.pm_ativo:
            qtd = (f"{len(self.pm.contornos_area()[0])} área(s) fechada(s)" if self.pm.modo == "area" else
                   f"{len(self.pm.nos_selecionados())} nó(s)" if self.pm.modo == "fixacao" else
                   f"{len(self.pm.sel)} {'nó(s)' if self.pm.alvo == 'nos' else 'barra(s)'}")
            pl.add_text(f"{self.pm.lb_titulo.text()}: {qtd} selecionado(s) — clique na vista para "
                        "pôr/tirar; Enter = OK, Esc = cancelar", position="lower_left", font_size=max(8, self._fonte() - 5),
                        color="#e65100")

    # ---- imagens -----------------------------------------------------------------------------------------------
    def _pasta_figuras(self) -> Path:
        pasta = self.proj.pasta_trabalho / "figuras"
        pasta.mkdir(parents=True, exist_ok=True)
        return pasta

    def barra_estado(self, estado: str | None, editando: str = "", cor: str = "#1565c0"):
        """Barra de status do SOLIDWORKS (embaixo, à direita): estado do esboço e o que está sendo editado."""
        if not hasattr(self, "_sb_estado"):
            self._sb_estado, self._sb_edit = QLabel(), QLabel()
            for w in (self._sb_estado, self._sb_edit):
                w.setContentsMargins(10, 0, 10, 0)
                self.statusBar().addPermanentWidget(w)
        self._sb_estado.setVisible(estado is not None)
        self._sb_edit.setVisible(estado is not None)
        if estado is not None:
            self._sb_estado.setText(estado)
            self._sb_estado.setStyleSheet(f"color: {cor}; font-weight: 600;")
            self._sb_edit.setText(editando)

    def print_janela(self, arq: str | None = None) -> str | None:
        """Print da janela inteira (painéis + vista 3D), como aparece na tela."""
        if arq is None:
            sug = str(self._pasta_figuras() / "janela.png") if self.proj else "janela.png"
            arq, _ = QFileDialog.getSaveFileName(self, "Print da janela", sug, "PNG (*.png)")
            if not arq:
                return None
        from PySide6.QtGui import QImage, QPainter
        QApplication.processEvents()
        img = self.grab().toImage()
        if self.proj:                                     # a vista OpenGL não sai no grab(): renderiza e cola no lugar
            from PySide6.QtCore import QPoint, QRect
            vi = self.vista.interactor                    # só o retângulo da vista (a alça do painel fica à vista)
            r = QRect(vi.mapTo(self, QPoint(0, 0)), vi.size())
            esc = img.width() / max(self.width(), 1)
            tmp = str(self._pasta_figuras() / "_vista_tmp.png")
            off = pv.Plotter(off_screen=True, window_size=(int(r.width() * esc), int(r.height() * esc)))
            from interface import tema as T
            T.fundo_vista(off, self.tema)
            self.desenhar(pl=off)
            self._mesma_camera(off)
            off.screenshot(tmp)
            off.close()
            pin = QPainter(img)
            pin.drawImage(int(r.x() * esc), int(r.y() * esc), QImage(tmp))
            pin.end()
            Path(tmp).unlink(missing_ok=True)
        img.save(arq)
        self.log(f"Print da janela: {arq}")
        return arq

    def titulos_figura(self) -> tuple[str, str, str]:
        """(título da vista sem a deformação, texto da deformação, título da legenda) — o que a imagem levaria."""
        cab = getattr(self, "_cab_atual", "") or ""
        dfm = getattr(self, "_txt_deformacao", "") or ""
        if dfm and f" — {dfm}; " in cab:
            cab = cab.replace(f" — {dfm}; ", " — ", 1)
        elif dfm and f" — {dfm}" in cab:
            cab = cab.replace(f" — {dfm}", "", 1)
        return cab, dfm, (getattr(self, "_titulo_legenda_atual", "") or "").replace("\n", " ")

    def salvar_figura(self, arq: str | None = None, legenda: str | None = None, perguntar: bool = False,
                      tamanho=(2000, 1250), titulos: tuple | None = None) -> str | None:
        """Só a vista 3D, renderizada de novo em alta resolução (mesma câmera, mesmos rótulos). titulos = (título da
        imagem, título da legenda) — None = os da tela; perguntar abre o diálogo para editá-los."""
        if not self.proj:
            return None
        if perguntar:
            if titulos is None:                           # título da imagem e da legenda, editáveis (09/dez)
                from interface.titulo_figura import DialogoTituloFigura
                d = DialogoTituloFigura(self, *self.titulos_figura())
                if d.exec() != QDialog.Accepted:
                    return None
                titulos = d.titulos()
            arq, _ = QFileDialog.getSaveFileName(self, "Imagem da vista", str(self._pasta_figuras() /
                                                 f"figura_{len(self.figuras) + 1:02d}.png"), "PNG (*.png)")
            if not arq:
                return None
        arq = arq or str(self._pasta_figuras() / f"figura_{len(self.figuras) + 1:02d}.png")
        off = pv.Plotter(off_screen=True, window_size=tamanho)
        off.set_background("white")
        self._tema_render = "claro"                       # figura de relatório: sempre fundo branco e texto preto
        self._titulo_fig, self._titulo_legenda_fig = titulos if titulos else (None, None)
        try:
            self.desenhar(pl=off)
        finally:
            self._tema_render = None
            self._titulo_fig = self._titulo_legenda_fig = None
        self._mesma_camera(off)
        off.screenshot(arq)
        off.close()
        legenda = legenda or f"{self.cb_combo.currentText()} — {self.cb_vista.currentText()}"
        self.figuras.append((arq, legenda))
        self.log(f"Figura salva: {arq}")
        return arq

    def barras_na_tela(self) -> list:
        """Barras cujo meio aparece na vista 3D agora (para escolher o detalhe: aproxima a vista e pega a região)."""
        m = self.proj.sap
        ren = self.vista.renderer
        w, h = ren.GetSize()
        out = []
        for f, b in m.barras.items():
            q = (m.juntas[b["i"]] + m.juntas[b["j"]]) / 2
            ren.SetWorldPoint(*q, 1.0)
            ren.WorldToDisplay()
            x, y, _ = ren.GetDisplayPoint()
            if 0 <= x <= w and 0 <= y <= h:
                out.append(f)
        return out

    def figura_utilizacao(self, arq: str | None = None, mostrar: bool = False, vistas=None,
                          escolher: bool = False) -> str | None:
        """Saída dos resultados como nas memórias: planta com U por barra (nucleo.figura_razao); vai para o relatório.
        escolher: abre o diálogo das vistas (geral + detalhes escolhidos: grupo, região da tela, retângulo…)."""
        from nucleo.figura_razao import figura_utilizacao
        if not self.proj:
            return None
        if not self.aisc:
            QMessageBox.information(self, "Figura de utilização", "Verifique pela norma primeiro (F6).")
            return None
        if escolher and vistas is None:
            from interface.figura_ui import DialogoFigura
            d = DialogoFigura(self, self.proj.sap, {f: r["razao"] for f, r in self.aisc.items()},
                              getattr(self, "_fontes_fig", None), self.barras_na_tela, self.barra_sel)
            if not d.exec():
                return None
            self._fontes_fig = d.fontes()                     # lembra os detalhes para a próxima figura
            vistas = d.vistas()
        pior = next(iter(self.aisc.values()))
        norma = pior.get("norma") or norma_do_modelo(self.proj.sap)
        arq = arq or str(self._pasta_figuras() / "utilizacao.png")
        figura_utilizacao(self.proj.sap, {f: r["razao"] for f, r in self.aisc.items()}, arq, vistas=vistas,
                          norma=norma, metodo=pior.get("metodo", "ASD"), combos=self.proj.combos_aco())
        leg = f"Índice de utilização por barra ({norma}, {pior.get('metodo', 'ASD')}) — envoltória das combinações."
        self.figuras = [f for f in self.figuras if f[0] != arq] + [(arq, leg)]
        self.log(f"Figura de utilização: {arq}")
        if mostrar:
            from PySide6.QtGui import QPixmap
            d = QDialog(self)
            d.setWindowTitle("Figura de utilização")
            v = QVBoxLayout(d)
            lb = QLabel()
            lb.setPixmap(QPixmap(arq).scaledToWidth(min(1400, self.width() - 80), Qt.SmoothTransformation))
            v.addWidget(lb)
            v.addWidget(QLabel(f"Salva em {arq} (entra no relatório)."))
            d.show()
            self._dlg_fig = d
        return arq

    def _mesma_camera(self, off):
        if self.vista.iren is None and self._camera != "esboco":
            self.camera(self._camera, off)
        else:
            off.camera_position = self.vista.camera_position
            off.camera.parallel_projection = self.vista.camera.parallel_projection
            off.camera.parallel_scale = self.vista.camera.parallel_scale

    # ---- relatório da análise (Word / SMath / PowerPoint) ------------------------------------------------------
    def combos_rodados(self) -> list[str]:
        if not self.proj:
            return []
        a = self.cb_analise.currentData()
        ordem = [self.cb_combo.itemText(k) for k in range(self.cb_combo.count())]
        feitos = {c for (c, an) in self.proj.rodadas if an == a}
        return [c for c in ordem if c in feitos] + sorted(feitos - set(ordem))

    def relatorio(self, formatos=None):
        """Botão Relatório: escolhe formatos, combinações e imagens e gera os arquivos."""
        if not self.proj:
            return None
        from interface.relatorio_ui import DialogoRelatorio
        combos = self.combos_rodados()
        if not combos:
            QMessageBox.information(self, "Relatório", "Rode a análise primeiro (F5) — o relatório usa os resultados.")
            return None
        nome = Path(str(self.proj.arquivo)).stem if getattr(self.proj, "arquivo", None) else "relatorio"
        todos = [self.cb_combo.itemText(k) for k in range(self.cb_combo.count())]
        d = DialogoRelatorio(self, combos, VISTAS[3:], self.proj.pasta_trabalho / "relatorio", f"{nome} - relatório",
                             formatos or ("word", "smath", "pptx"), self._dados_relatorio(),
                             sem_analise=[c for c in todos if c and c not in combos])
        if d.exec() != QDialog.Accepted:
            return None
        self.cfg.setValue("relatorio/dados", json.dumps(d.dados(), ensure_ascii=False))
        return self.gerar_relatorio(d.saidas(), d.combos(), d.vistas(), d.dados())

    def cores_linhas(self, preencher=None):
        """Cores das linhas/perfis na vista do modelo (por perfil, por material ou única), gravadas no modelo.
        preencher(diálogo) → True/False: testes (sem exec). Não descarta resultados (só aparência)."""
        from interface.cores_ui import DialogoCores
        if not self.proj:
            return None
        d = DialogoCores(self, self.proj.sap)
        ok = preencher(d) if preencher is not None else d.exec() == QDialog.Accepted
        if not ok:
            return None
        if preencher is not None and d.result() != QDialog.Accepted:
            d.aplicar()
        self.modificado = True
        if self.cb_vista.findText("Modelo (seções)") >= 0:           # as cores aparecem na vista do modelo
            self.cb_vista.setCurrentText("Modelo (seções)")
        self.desenhar()
        from nucleo.cores_modelo import MODOS, modo
        self.log(f"Cores das linhas: {MODOS[modo(self.proj.sap)].lower()}")
        return d

    def tabelas_resultados(self) -> list:
        """Tabelas no formato do SAP2000 para as rodadas da análise escolhida (e a verificação da norma, se feita)."""
        from nucleo import tabelas_sap
        if not self.proj:
            return []
        a = self.cb_analise.currentData()
        rods = [r for (c, an), r in sorted(self.proj.rodadas.items()) if an == a] or list(self.proj.rodadas.values())
        lim = float(self._dados_relatorio().get("limite_flecha", 360.0) or 360.0)
        return tabelas_sap.todas(self.proj, rods, getattr(self, "aisc", None), lim)

    def mostrar_tabelas(self):
        """Botão Tabelas (Ctrl+T): como o Display › Show Tables do SAP2000."""
        if not self.proj or not self.proj.rodadas:
            QMessageBox.information(self, "Tabelas", "Rode a análise primeiro (F5) — as tabelas mostram os resultados.")
            return None
        from interface.tabelas_ui import DialogoTabelas
        d = DialogoTabelas(self, self.tabelas_resultados(), self.proj.pasta_trabalho)
        self._dlg_tabelas = d
        d.show()
        return d

    def _dados_relatorio(self) -> dict:
        """Capa da última memória (QSettings), para não redigitar nº, cliente, autores…"""
        try:
            return json.loads(self.cfg.value("relatorio/dados", "") or "{}")
        except (TypeError, ValueError):
            return {}

    def imagem_analise(self, arq, combo: str, vista: str, tamanho=(1600, 1000), camera: str | None = None,
                       marcar: dict | None = None, limpa: bool = False) -> str:
        """PNG da vista 3D (tema claro) mostrando `vista` da combinação `combo`, sem mexer na tela. camera = "iso" |
        "xy" | "xz" | "yz" | "isometrica" | "perspectiva" (None = a da tela); marcar = {"rotulos"|"apoios"|"perfis"|
        "valores": bool} só nesta imagem. limpa = sem cabeçalho, sem legenda e sem nome da vista: o texto do cabeçalho
        e os dados da legenda ficam em self.ultima_imagem (o PowerPoint os põe como texto e formas editáveis)."""
        antes = (self.cb_combo.currentText(), self.cb_vista.currentText())
        cks = {k: getattr(self, f"ck_{k}") for k in (marcar or {})}
        ck_antes = {k: ck.isChecked() for k, ck in cks.items()}
        for cb, t in ((self.cb_combo, combo), (self.cb_vista, vista)):
            cb.blockSignals(True)
            cb.setCurrentText(t)
        for k, ck in cks.items():
            ck.blockSignals(True)
            ck.setChecked(bool(marcar[k]))
        off = pv.Plotter(off_screen=True, window_size=tamanho)
        off.set_background("white")
        self._tema_render = "claro"
        cam_antes = self._camera
        self._limpa_fig = limpa
        self._titulo_fig = "" if limpa else None
        self._legenda_dados = None
        self._cab_fig = ""
        try:
            self.desenhar(pl=off)
            if camera:
                self.camera(camera, off)
            else:
                self._mesma_camera(off)
            off.screenshot(str(arq))
            self.ultima_imagem = {"arquivo": str(arq), "cab": self._cab_fig, "legenda": self._legenda_dados}
        finally:
            self._camera = cam_antes
            self._tema_render = None
            self._limpa_fig = False
            self._titulo_fig = None
            off.close()
            for cb, t in zip((self.cb_combo, self.cb_vista), antes):
                cb.setCurrentText(t)
                cb.blockSignals(False)
            for k, ck in cks.items():
                ck.setChecked(ck_antes[k])
                ck.blockSignals(False)
        return str(arq)

    def imagens_pptx(self, pasta, combos: list[str], vistas: list[str]) -> list[dict]:
        """Imagens do PowerPoint: cada resultado de cada combinação de 4 ângulos (superior, frontal, perspectiva,
        isométrica), sem cabeçalho nem legenda na imagem — o texto e a escala de cores vão como peças editáveis."""
        from nucleo.pptx_analises import ANGULOS, TAMANHO_IMAGEM, aparar_margens
        pasta = Path(pasta)
        pasta.mkdir(parents=True, exist_ok=True)
        out = []
        for c in combos:
            for v in vistas:
                vis, info = [], {}
                for cam, nome in ANGULOS:
                    arq = pasta / f"{self.proj._seguro(c)} - {self.proj._seguro(v)} - {nome}.png"
                    self.imagem_analise(arq, c, v, TAMANHO_IMAGEM, cam, limpa=True)
                    aparar_margens(arq)
                    vis.append((nome, str(arq)))
                    info = self.ultima_imagem
                out.append({"titulo": f"{c} — {v}", "cab": info.get("cab", ""), "vistas": vis,
                            "legenda": info.get("legenda")})
        return out

    def imagens_memoria(self, pasta, combos: list[str], vistas: list[str]) -> dict:
        """Figuras da memória de cálculo (nucleo/memoria_mc): modelo em 3 vistas, apoios, numeração, cargas de cada
        padrão, razão pela norma e cada vista escolhida em cada combinação. {chave: arquivo}."""
        pasta = Path(pasta)
        pasta.mkdir(parents=True, exist_ok=True)
        fig = {}
        base = combos[0] if combos else self.cb_combo.currentText()

        def img(chave, combo, vista, **kw):
            arq = pasta / f"{self.proj._seguro(chave.replace(':', ' - '))}.png"
            fig[chave] = self.imagem_analise(arq, combo, vista, **kw)

        img("iso", base, "Modelo (seções)", camera="iso")
        img("planta", base, "Modelo (seções)", camera="xy")
        img("elevacao", base, "Modelo (seções)", camera="xz")
        img("secoes", base, "Modelo (seções)", camera="iso", marcar={"perfis": True})
        img("apoios", base, "Modelo (seções)", camera="iso", marcar={"apoios": True})
        img("numeracao", base, "Modelo (seções)", camera="iso", marcar={"rotulos": True})
        nomes = {self.cb_combo.itemText(k) for k in range(self.cb_combo.count())}
        for p, pad in self.proj.sap.padroes.items():
            if p in nomes and (pad.nos or pad.barras or pad.pontos or pad.peso_proprio):
                img(f"cargas:{p}", p, "Cargas", camera="iso", marcar={"valores": True})
        if getattr(self, "aisc", None):
            img("razao", base, "Razão (norma)", camera="iso")
        for c in combos:
            for v in vistas:
                img(f"{v}:{c}", c, v, camera="iso")
        return fig

    def gerar_relatorio(self, saidas: dict, combos: list[str], vistas: list[str], dados: dict | None = None) -> dict:
        """saidas = {"word"|"smath"|"pptx": caminho}; dados = capa da memória (nucleo/memoria_mc.PADRAO_DADOS) e
        "verificar" (rodar a verificação pela norma se ainda não rodou). Devolve {formato: arquivo gerado}."""
        from nucleo import memoria_mc
        from nucleo import relatorio_analise as R
        analise = self.cb_analise.currentData()
        dados = dict(dados or {})
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            if dados.pop("verificar", False) and not getattr(self, "aisc", None):   # Word, PowerPoint e SMath
                self.aisc = self.proj.verificar_aisc("1a", True, self.cb_motor.currentData())
            cont = dados.get("conteudo")
            aisc = (getattr(self, "aisc", None) or None) if R.tem(cont, "verificacao") else None
            res = R.resumos(self.proj, combos, analise)
            imagens, figuras = [], {}
            if "word" in saidas or "pptx" in saidas:
                pasta = Path(next(iter(saidas.values()))).parent / "imagens"
                pasta.mkdir(parents=True, exist_ok=True)
                if "word" in saidas:
                    figuras = self.imagens_memoria(pasta, combos, vistas)
            # fotos de cada análise em 4 ângulos: no PowerPoint, no Word (Apêndice B) e no SMath
            pasta_an = Path(next(iter(saidas.values()))).parent / "imagens"
            analises = self.imagens_pptx(pasta_an, combos, vistas) if vistas else []
            feitos = {}
            if "word" in saidas:
                feitos["word"] = memoria_mc.gerar(self.proj, saidas["word"], res, figuras,
                                                  aisc, dados, analise,
                                                  analises=analises)
            if "smath" in saidas:
                feitos["smath"] = R.gerar_smath(self.proj, saidas["smath"], res, aisc=aisc, analises=analises,
                                                passo=dados.get("passo", "pior"), dados=dados)
            if "pptx" in saidas:
                feitos["pptx"] = R.gerar_pptx(self.proj, saidas["pptx"], res, imagens, aisc=aisc, analises=analises,
                                              passo=dados.get("passo", "pior"), dados=dados)
        finally:
            QApplication.restoreOverrideCursor()
        for k, a in feitos.items():
            self.log(f"Relatório {k}: {a}")
        return feitos

    def gerar_memoria(self, saida: str | None = None):
        if not self.proj:
            return
        if not saida:
            saida, _ = QFileDialog.getSaveFileName(self, "Memória de cálculo",
                                                   str(self.proj.pasta_trabalho / "memoria.docx"), "Word (*.docx)")
        if saida:
            memoria.gerar(self.proj, saida, self.aisc, self.figuras)
            self.log(f"Memória gravada: {saida}")

    def showEvent(self, ev):
        super().showEvent(ev)
        if not getattr(self, "_mostrada", False):         # larguras dos painéis só valem com a janela na tela
            self._mostrada = True
            self._tamanhos_docks()

    def closeEvent(self, ev):
        if self._descartar_ok():
            ev.accept()
            try:
                if self.vista2 is not None:
                    self.vista2.fechar()
                self.vista.close()                  # libera a janela de render do VTK (senão cai ao sair do Python)
            except Exception:  # noqa: BLE001
                pass
        else:
            ev.ignore()


def aplicar_estilo(app: QApplication) -> str:
    """Visual do Windows 11 (estilo nativo do Qt ≥ 6.7: cantos arredondados, Segoe UI Variable, claro/escuro do
    sistema); em versões antigas do Qt cai no 'windowsvista'."""
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QStyleFactory
    chaves = [k.lower() for k in QStyleFactory.keys()]
    estilo = next((k for k in ("windows11", "windowsvista", "fusion") if k in chaves), "fusion")
    app.setStyle(estilo)
    familia = next((f for f in ("Segoe UI Variable Text", "Segoe UI") if f in QFontDatabase.families()), None)
    if familia:
        app.setFont(QFont(familia, 9))
    from PySide6.QtCore import QLibraryInfo, QTranslator
    tr = QTranslator(app)                                 # botões padrão do Qt em português (Salvar, Descartar…)
    if tr.load("qtbase_pt_BR", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(tr)
        app._tradutor = tr
    return estilo


def _imprimir(args, opc, aisc, saida):
    j = Janela(fora_da_tela=True)
    if args:
        j._carregar(Projeto.abrir(args[0]))           # erro de leitura sobe (sem caixa de diálogo)
    j.resize(1600, 950)
    j._tamanhos_docks()
    if "--motor" in opc:
        j.cb_motor.setCurrentIndex(0 if opc["--motor"] == "opensees" else 1)
    if "--combo" in opc:
        j.cb_combo.setCurrentText(opc["--combo"])
    if aisc and j.proj:
        j._verificou(j.proj.verificar_aisc("1a", motor=j.cb_motor.currentData()))
    if opc.get("--vista") == "Razão AISC":
        opc["--vista"] = "Razão (norma)"
    if "--vista" in opc:
        if opc["--vista"] not in ("Modelo (seções)", "Cargas", "Cargas (todas)", "Razão (norma)") and j.proj:
            j._rodou(j.proj.rodar(j.cb_combo.currentText(), "1a", j.cb_motor.currentData()))
        j.cb_vista.setCurrentText(opc["--vista"])
    j.print_janela(saida)
    j.modificado = False


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("opensees-interface")
    aplicar_estilo(app)
    args = sys.argv[1:]
    saida = None
    if "--print" in args:              # sem abrir janela: modelo [--vista V] [--combo C] [--aisc] --print saída.png
        k = args.index("--print")
        saida = args[k + 1]
        del args[k:k + 2]
    opc = {}
    for chave in ("--vista", "--combo", "--motor"):
        if chave in args:
            k = args.index(chave)
            opc[chave] = args[k + 1]
            del args[k:k + 2]
    aisc = "--aisc" in args
    args = [a for a in args if a != "--aisc"]
    if saida:                          # modo lote: erro vai para <saída>.erro.txt, nunca para uma janela
        try:
            _imprimir(args, opc, aisc, saida)
        except Exception:  # noqa: BLE001
            Path(saida).with_suffix(".erro.txt").write_text(traceback.format_exc(), encoding="utf-8")
            sys.exit(1)
        sys.exit(0)
    j = Janela(args[0] if args else None)
    j.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
