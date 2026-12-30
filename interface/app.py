"""OpenFriM (opensees-interface) — janela principal.

Modelar na tela (nós, barras, seções, materiais, apoios, rótulas, cargas, combinações, norma) ou abrir um modelo do
SAP2000 (.$2k) → rodar no OpenSees (ou no solver interno) → ver na vista 3D no estilo do SAP2000 (modelo com apoios,
cargas com setas e valores, deformada com deslocamentos, esforços, razão AISC por barra, modos de flambagem, rótulas
plásticas) → print da janela / imagem da vista → memória de cálculo (.docx).

uso: python -P -m interface.app [arquivo.$2k]      (ou o executável OpenFriM.exe)
"""

from __future__ import annotations
import sys
import traceback
from pathlib import Path
from nucleo import blas_threads
blas_threads.limitar()                  # antes do numpy (pyvista): OpenBLAS com até 8 threads (nucleo/blas_threads)
import pyvista as pv  # noqa: E402
from pyvistaqt import QtInteractor
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox, QGridLayout, QWidget  # noqa: F401 (reexportado)
from interface.esboco.canto import CantoConfirmacao
from interface.esboco.controle import ControleEsboco
from nucleo.projeto import Projeto, definir_opensees, opensees_disponivel
from interface.janela.constantes import (  # noqa: F401
    CAMERAS,
    FAIXAS_AISC,
    Padrao_vazio,
    TENSAO_VISTA,
    VERSAO,
    VISTAS,
    _PadraoVazio,
    faixa_aisc)
from interface.janela.dialogo_iges import DialogoIGES  # noqa: F401
from interface.janela.analise import AnaliseMixin, Trabalho  # noqa: F401
from interface.janela.menus import MenusMixin
from interface.janela.barra_arquivo import BarraArquivoMixin
from interface.janela.ribbon import RibbonMixin
from interface.janela.arquivo import ArquivoMixin
from interface.janela.vista import VistaMixin
from interface.janela.simbolos import SimbolosMixin
from interface.janela.desenho import DesenhoMixin
from interface.janela.cascas import CascasMixin
from interface.janela.legenda import LegendaMixin
from interface.janela.grafico import GraficoMixin
from interface.janela.layout import LayoutMixin
from interface.janela.mouse import MouseMixin
from interface.janela.cargas import CargasMixin
from interface.janela.carga_clique import CargaCliqueMixin
from interface.janela.perfis import PerfisMixin
from interface.janela.selecao import SelecaoMixin
from interface.janela.barra_unica import BarraUnicaMixin
from interface.janela.figuras import FigurasMixin
from interface.janela.relatorio import RelatorioMixin
from interface.janela.fadiga_icamento import FadigaIcamentoMixin
from interface.janela.abracadeiras import AbracadeirasMixin
from interface.janela.memoria_andaime import MemoriaAndaimeMixin
from interface.janela.origem import OrigemMixin
from interface.janela.animacao import AnimacaoMixin
from interface.janela.recentes import RecentesMixin
from interface.janela.sem_solidworks import SemSolidworksMixin
from interface.janela.arvore_flutuante import ArvoreFlutuanteMixin
from interface.janela.titulo_vista import TituloVistaMixin
from interface.janela.edicao_modelo import EdicaoModeloMixin
from interface.janela.versao_modelo import VersaoModeloMixin
pv.global_theme.allow_empty_mesh = True          # modelo só de cascas: malha de barras vazia
from interface import msaa as _msaa  # noqa: E402
_msaa.aplicar()                                  # r50: OPENFRIM_MSAA_AMOSTRAS (testes: 4, figuras iguais byte a byte)
from interface import lut_rapida as _lut  # noqa: E402
_lut.instalar()                                  # r51: tabela de cores 1× por mapa (mesmos bytes)


class Janela(VersaoModeloMixin, MenusMixin, BarraArquivoMixin, RibbonMixin, ArquivoMixin, AnaliseMixin, VistaMixin,
             SimbolosMixin, DesenhoMixin, CascasMixin, LegendaMixin, GraficoMixin, LayoutMixin, MouseMixin,
             CargasMixin, PerfisMixin, SelecaoMixin, FigurasMixin, RelatorioMixin, FadigaIcamentoMixin,
             AbracadeirasMixin, MemoriaAndaimeMixin, OrigemMixin, AnimacaoMixin, RecentesMixin, SemSolidworksMixin,
             ArvoreFlutuanteMixin, BarraUnicaMixin, TituloVistaMixin, CargaCliqueMixin, EdicaoModeloMixin,
             QMainWindow):
    """Janela principal. Cada assunto está num mixin de interface/janela/ (menus, arquivo, análise, desenho…);
    aqui ficam só a montagem (__init__) e os eventos de mostrar/fechar."""
    RESERVA_PLOTTER = True                 # plotter das figuras guardado entre relatórios (plotter_lote, r40)

    def __init__(self, arquivo: str | None = None, fora_da_tela: bool = False):
        super().__init__()
        self.resize(1500, 900)
        from interface.icone_app import icone_app
        self.setWindowIcon(icone_app())                # ícone próprio (não o do Python)
        # OPENFRIM_CONFIG = .ini próprio (testes); fora da tela = cópia temporária (scripts não gravam no registro)
        from interface import config_janela
        self.cfg = config_janela.abrir(fora_da_tela)
        from nucleo import pasta_trabalho as _PT           # figuras/relatórios: pasta local, ou ao lado (escolha)
        _PT.AO_LADO = self.cfg.value("trabalho/ao_lado", "0") == "1"
        from nucleo.grafico import OpcoesGrafico
        self.grafico = OpcoesGrafico.de_texto(self.cfg.value("grafico/opcoes", ""))
        self._faixa_atual = None                  # (mín, máx, unidade) do resultado na tela — diálogo de opções
        exe = self.cfg.value("opensees_exe", "")
        if exe and Path(exe).exists():
            definir_opensees(exe)
        aster = self.cfg.value("code_aster_exe", "")
        if aster and Path(aster).exists():
            from nucleo import motor_code_aster
            motor_code_aster.definir(aster)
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
        T.aplicar_qt(QApplication.instance(), self.tema)     # também o claro: o Windows em modo escuro não o segue
        T.aplicar_status(self.statusBar(), self.tema)
        from interface import fundo_vista
        fundo_vista.aplicar(self)                            # tema ou o fundo escolhido
        self._tag_clique = self._tag_direito = None
        if self.vista.iren is not None:                     # fora da tela (testes) não há interator
            self.vista.enable_element_picking(callback=self._clicou, mode="cell", show=False, show_message=False,
                                              left_clicking=True)
            it = self.vista.iren.interactor
            self._tag_clique = it.AddObserver("LeftButtonPressEvent", self._clique_tela, 10.0)
            self._tag_direito = it.AddObserver("RightButtonPressEvent", self._fim_sequencia, 10.0)
            it.AddObserver("RightButtonPressEvent", self._direito_apertou, 9.0)      # menu do perfil (16/dez)
            it.AddObserver("RightButtonReleaseEvent", self._direito_soltou, 10.0)
            it.AddObserver("MouseMoveEvent", self._mouse_moveu, 10.0)
            self._tag_soltar = it.AddObserver("LeftButtonReleaseEvent", self._soltou, 10.0)
        self.esb = ControleEsboco(self)
        from interface.navegacao import Navegacao
        self.nav = Navegacao(self)                           # mouse e atalhos do SOLIDWORKS na vista 3D
        from interface.giro_pivo import GiroPivo
        self.giro_pivo = GiroPivo(self)                      # girar em torno do perfil/chapa clicado (19/dez)
        self.vista.interactor.installEventFilter(self)      # Esc/Del/Enter com o foco na vista 3D
        self._menus()
        self._barra_ferramentas()
        self._paineis()
        self._caixa_unidades()                              # unidades dos resultados (canto inferior direito, SAP2000)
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
        from interface import erros_ui
        self.aviso_erros = erros_ui.instalar(self)               # todo erro vai para o registro (⚙ › Registro de erros)
        from interface import procurar_comando
        procurar_comando.instalar(self)                          # caixa Procurar comando (Ctrl+Shift+P)
        from interface.atalhos import aplicar_salvos
        aplicar_salvos(self, self.cfg)                           # atalhos personalizados pelo usuário
        from nucleo import atualizacao as _atu
        if not fora_da_tela and not _atu.desligada():          # ao abrir: procura versão nova no GitHub (2º plano)
            from interface.temporizador import depois
            depois(2500, self, lambda: self.procurar_atualizacao(manual=False))   # preso à janela
        if not fora_da_tela:
            _atu.renovar_instalador()
            from interface import integridade_ui
            integridade_ui.instalar(self)                    # manifesto assinado (só no executável, 2º plano)
        self._aquecer = not fora_da_tela             # catálogo de perfis etc. depois da 1ª pintura (aquecer)
        if not opensees_disponivel():
            self.log("OpenSees.exe não encontrado — o instalador do OpenFriM baixa o OpenSees do site oficial; se já "
                     "tem um, use Arquivo › Configurar OpenSees. Até lá dá para usar o solver interno (1ª/2ª ordem "
                     "e flambagem).")


    # ---- escolher o resultado (aba 7 Resultados, pasta Resultados da árvore, lista Mostrar da Exibição) --------
    CATEGORIA = {"Deformada": "desloc", "Razão (norma)": "razao", "Modelo (seções)": "modelo"}


    # ---- câmera ------------------------------------------------------------------------------------------------
    NOMES_VISTA = {"iso": "*Isométrica", "xy": "*Superior", "xz": "*Frontal", "yz": "*Direita", "esboco": "*Normal a"}


    COR_AREA = {"carga":"#b0bec5", "diafragma": "#4fc3f7", "corpo": "#ffb74d", "membrana": "#81c784",
                "placa": "#aed581", "casca": "#66bb6a"}


    # ---- legenda (escala de cores) arrastável, como a do SOLIDWORKS Simulation --------------------------------
    NOME_LIMITE = {"Deformada": "δ adm", "Razão (norma)": "razão 1,0"}


    OPACO_NAO_SEL = 0.3


    def showEvent(self, ev):
        super().showEvent(ev)
        if not getattr(self, "_mostrada", False):         # larguras dos painéis só valem com a janela na tela
            self._mostrada = True
            self._tamanhos_docks()
            if getattr(self, "_aquecer", False):
                from interface import aquecer
                aquecer.agendar(self)

    def closeEvent(self, ev):
        if self._descartar_ok():
            ev.accept()
            self._fechada = True                    # respostas em 2º plano (atualização) não abrem caixa depois
            if hasattr(self, "_anim_timer"):
                self._anim_timer.stop()
            self.esperar_trabalhos()                # QThread rodando não pode ser apagado com a janela
            otim = getattr(self, "dlg_otimizada", None)
            if otim is not None:                    # variantes rodando: para a linha de fundo antes de sair
                otim.close()
            if getattr(self, "_servidor_instancia", None) is not None:
                self._servidor_instancia.fechar()           # 2º clique duplo não manda mais para esta janela
            try:
                if self.vista2 is not None:
                    self.vista2.fechar()
                self.vista.close()                  # libera a janela de render do VTK (senão cai ao sair do Python)
                from interface.janela.plotter_lote import liberar
                liberar(self)                       # e a do plotter de reserva das figuras (r40)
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
    from interface import tradutor_qt                     # botões padrão do Qt em português (Cancelar, Fechar…)
    tradutor_qt.instalar(app, "pt")
    return estilo


def _imprimir(args, opc, aisc, saida):
    j = Janela(fora_da_tela=True)
    if args:
        j._carregar(Projeto.abrir(args[0]))           # erro de leitura sobe (sem caixa de diálogo)
    j.resize(1600, 950)
    j._tamanhos_docks()
    if "--motor" in opc:
        j.cb_motor.setCurrentIndex(max(0, j.cb_motor.findData(opc["--motor"])))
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
    from interface import icone_app
    icone_app.definir_id_windows()                 # antes da janela: a barra de tarefas usa o ícone do OpenFriM
    app = QApplication.instance() or QApplication(sys.argv)
    from interface import coletor_tela
    coletor_tela.instalar(app)                     # lixo cíclico só na linha da tela (r36: travamento do relatório)
    app.setApplicationName("opensees-interface")
    icone_app.aplicar(app)
    aplicar_estilo(app)
    from interface import idioma_qt
    idioma_qt.iniciar(app=app)                     # ⚙ › Idioma (inglês/espanhol: ganchos antes da janela)
    from interface import instancia
    args, opc, aisc, saida = instancia.argumentos(sys.argv)   # [--vista V] [--combo C] [--aisc] --print saída.png
    if saida:                          # modo lote: erro vai para <saída>.erro.txt, nunca para uma janela
        try:
            _imprimir(args, opc, aisc, saida)
        except Exception:  # noqa: BLE001
            Path(saida).with_suffix(".erro.txt").write_text(traceback.format_exc(), encoding="utf-8")
            sys.exit(1)
        sys.exit(0)
    if instancia.encaminhar(args):                 # já aberto: o arquivo vai para a janela que existe (17/dez)
        sys.exit(0)
    from interface import associacao
    associacao.no_inicio()                         # .$2k / .s2k abrem com dois cliques (HKCU, sem administrador)
    j = Janela()                                   # janela na tela já; o modelo carrega depois, com a barra
    j.show()
    from nucleo.sem_gc import congelar_programa
    congelar_programa()                            # o programa fora das coletas completas do coletor (rodada 7)
    if instancia.primeira():
        j._servidor_instancia = instancia.Servidor(j.receber_arquivo)
    if args:
        from interface.temporizador import depois
        depois(0, j, lambda: j.abrir(args[0]))
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
