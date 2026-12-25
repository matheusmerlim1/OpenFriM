"""Esboço na tela como no SOLIDWORKS (Esboço › Linha / Retângulo / Cota inteligente, plano, Normal a, canto de
confirmação ✓ ✗) e Membro estrutural (linhas do esboço → barras com o perfil escolhido).

Fluxo: Esboço (escolhe o plano; a vista fica normal a ele e mostra a grade) → Linha: clique no início e nos pontos
seguintes (encadeia; botão direito ou Esc termina a cadeia); a linha "puxa" do último ponto até o cursor com o
comprimento e a relação H/V; o clique gruda nas pontas/meios das linhas e nos nós que estão no plano, senão na grade.
Valores exatos: digite Δu/Δv ou comprimento/ângulo no painel e Enter. Cota inteligente (ou duplo clique / botão
Cota…): desenhe a linha à mão e depois dê o comprimento e o ângulo, como no SOLIDWORKS. ✓ sai do esboço mantendo as linhas; ✗ descarta o que foi feito nesta edição.
Membro estrutural: escolha o perfil, clique nas linhas (ou use as selecionadas no esboço) → ✓ cria/troca as barras.
"""
from __future__ import annotations
from PySide6.QtCore import QObject
from PySide6.QtWidgets import QMessageBox
from nucleo import esboco as S
from interface.esboco.paineis import PainelEsboco, PainelEscolherPlano, rolagem
from interface.esboco.painel_membro import PainelMembro
from interface.esboco.plano import PlanoMixin
from interface.esboco.plano_pm import PlanoPMMixin
from interface.esboco.painel_plano import PainelPlano
from interface.esboco.tela import TelaMixin
from interface.esboco.cliques import CliquesMixin
from interface.esboco.relacoes import RelacoesMixin
from interface.esboco.acoes_membro import AcoesMembroMixin
from interface.esboco.converter_ui import ConverterMixin
from interface.esboco.desenho import DesenhoEsbocoMixin
from interface.esboco.previa import PreviaMixin
from interface.esboco.barra_contexto import BarraContextoMixin
from interface.esboco.esbocos_ui import EsbocosMixin
from interface.esboco.face_ui import FaceChapaMixin
from interface.esboco.acoes_canto import AcoesCantoMixin
from interface.esboco.acoes_soldagem import AcoesSoldagemMixin
from interface.esboco.acoes_aparo import AcoesAparoMixin
from interface.esboco.acoes_reforco import AcoesReforcoMixin
from interface.esboco.desenho_soldagem import DesenhoSoldagemMixin
from interface.esboco.previa_solda import PreviaSoldaMixin
from interface.esboco.referencia_arvore import ReferenciaArvoreMixin
from interface.esboco.acoes_furo import AcoesFuroMixin
from interface.esboco.previa3d import Previa3DMixin
from interface.esboco.acoes_mao import AcoesMaoMixin
from interface.esboco.acoes_envolve import AcoesEnvolveMixin
from interface.esboco.acoes_plataforma import AcoesPlataformaMixin
from interface.esboco.acoes_pegaviga import AcoesPegaVigaMixin
from interface.esboco.acoes_guarda_corpo import AcoesGuardaCorpoMixin
from interface.esboco.acoes_combinar import AcoesCombinarMixin
from interface.esboco.acoes_trelica import AcoesTrelicaMixin
from interface.esboco.acoes_tubos import AcoesTubosMixin
from interface.esboco.painel_ferramenta import PainelFerramenta
from interface.esboco.acoes_chapa import AcoesChapaMixin
from interface.esboco.painel_chapa import PainelChapa
from interface.esboco.tesoura import TesouraMixin
from interface.esboco.recarregar import RecarregarMixin
from interface.esboco.acoes_grupos import AcoesGruposMixin


class ControleEsboco(RecarregarMixin, PlanoMixin, PlanoPMMixin, TelaMixin, CliquesMixin, RelacoesMixin,
                     ConverterMixin, AcoesMembroMixin, AcoesGruposMixin, DesenhoEsbocoMixin, PreviaMixin, BarraContextoMixin,
                     EsbocosMixin, AcoesChapaMixin, FaceChapaMixin, AcoesCantoMixin, AcoesSoldagemMixin,
                     AcoesAparoMixin, AcoesReforcoMixin, DesenhoSoldagemMixin, PreviaSoldaMixin,
                     ReferenciaArvoreMixin, AcoesFuroMixin, Previa3DMixin, AcoesCombinarMixin, AcoesGuardaCorpoMixin,
                     AcoesPegaVigaMixin,
                     AcoesPlataformaMixin, AcoesMaoMixin, AcoesEnvolveMixin, AcoesTrelicaMixin, AcoesTubosMixin,
                     TesouraMixin, QObject):
    """Estado do esboço/membro estrutural ligado à janela principal (j)."""

    def __init__(self, j):
        super().__init__(j)
        self.j = j
        self.ativo = False            # editando um esboço
        self.membro = False           # PropertyManager do Membro estrutural aberto
        self.ferramenta = "linha"
        self.plano: S.Plano | None = None
        self.ini = None               # último ponto (uv) da cadeia de linhas / 1º canto do retângulo
        self.arrasto = None           # ponto sendo arrastado (ferramenta Selecionar)
        self.trecho_vermelho = None   # Cortar/Aparar: trecho que o clique tiraria (prévia vermelha)
        self._fs, self._fs_pts = {}, []   # seleção da ferramenta de soldagem (a prévia lê antes de abrir)
        self.historico: list = []     # Ctrl+Z: estados do modelo antes de cada operação do esboço/membro
        self.refazer: list = []       # Ctrl+Y
        self.sel: list[int] = []      # linhas selecionadas (índices em m.esboco["linhas"])
        self._copia = None
        self._docs_direita = []
        self.cursor = None            # (uv, relação, encaixe) do último movimento do mouse
        self.dica_linha = None        # linha que o cursor tocou: pontas e meio à mostra (como o SOLIDWORKS)
        self.modo3d = False           # Esboço 3D (SOLIDWORKS 3D Sketch): Tab troca o plano que o cursor segue
        self.base3d = "XY"            # XY / XZ / YZ / livre
        self.ini3d = None             # último ponto (3D) da cadeia no esboço 3D
        self._snap3d = None           # ponto 3D existente onde o cursor grudou (pode estar fora do plano ativo)
        self._snap_ref = None         # entidade onde o cursor grudou (meio/sobre a linha) → relação automática
        self._ini_info = None         # (encaixe, ref) do 1º clique da linha
        self.pts: list = []           # cliques já dados na ferramenta de vários cliques (círculo, arco, retângulos…)
        self.tang = None              # (direção uv, ref) do Arco tangente
        self.sel_ext: list[str] = []  # pontos/arcos selecionados (refs "L5.a", "P3", "A2", "A2.c", "O")
        self._est = (None, None)      # (assinatura, estado) — cache do estado de definição
        self._cota_pend: list[str] = []  # Cota inteligente: entidades já clicadas
        self.tipo_previa_cota = None     # tipo da cota que acompanha o cursor (prévia)
        self.cota_sel = None          # cota selecionada (clique no valor; Del apaga, arrastar move)
        self._cotas_tela = []         # [(k, posição 3D do texto, texto)] da última pintura — clique/duplo clique
        self.escolhendo = None        # ferramenta à espera do plano (SOLIDWORKS: Esboço → clique num plano)
        self.plano_sob = None         # plano sob o cursor (vista ou árvore) enquanto escolhe
        self.pe = PainelEsboco()
        self.pmb = PainelMembro()
        self.pep = PainelEscolherPlano()
        self.area_pe, self.area_pmb = rolagem(self.pe), rolagem(self.pmb)
        self.pmp = PainelPlano()                                    # PropertyManager "Plano" (referências)
        self.area_pmp = rolagem(self.pmp)
        self.pmp.ok.connect(self.aplicar_plano_pm)
        self.pmp.cancelar.connect(lambda: self.cancelar_pm("plano"))
        self.pmp.mudou.connect(lambda: self.atualizar_plano_pm() if self.criando_plano else None)
        self.pep.cancelar.connect(lambda: self.cancelar_escolha())
        self.pep.passou.connect(lambda n: self.passar_plano(n) if self.escolhendo else None)
        self.pep.escolheu.connect(lambda n: self.escolher_plano(n))
        self.pep.editar.connect(lambda n: self.editar_esboco(n, self.escolhendo or "selecionar"))
        self.pe.ok.connect(lambda: self.sair(True))
        self.pe.cancelar.connect(lambda: self.cancelar_pm("esboco"))
        self.pfs = PainelFerramenta()                               # PropertyManager das ferramentas de soldagem
        self.area_pfs = rolagem(self.pfs)
        self.pfs.ok.connect(lambda: self.aplicar_solda() if self.ferr_solda != "aparar" else self.fechar_solda())
        self.pfs.cancelar.connect(lambda: self.cancelar_pm("solda"))
        self.pfs.mudou.connect(self._fs_mudou)
        self.pch = PainelChapa()                                    # PropertyManager Chapa (Ressalto extrudado)
        self.area_pch = rolagem(self.pch)
        self.pch.ok.connect(self.aplicar_chapa)
        self.pch.cancelar.connect(lambda: self.cancelar_pm("chapa"))
        self.pch.mudou.connect(lambda: self.j.desenhar() if self.chapa_pm else None)
        self.pch.esboco_mudou.connect(self.trocar_esboco_chapa)
        self.pmb.ok.connect(self.aplicar_membro)
        self.pmb.cancelar.connect(lambda: self.cancelar_pm("membro"))
        self.pmb.adicionar.connect(lambda: self.adicionar_coord(False))
        self.pmb.modo_mudou.connect(lambda _: self.j.desenhar() if self.membro else None)
        self.pe.cb_plano.currentIndexChanged.connect(self._plano_escolhido)
        self.pe.bt_novo_plano.clicked.connect(lambda *_: self.abrir_plano_pm())
        self.pe.bt_normal.clicked.connect(lambda *_: self.normal_a())
        for chave, b in self.pe.bt_ferr.items():
            b.clicked.connect(lambda *_, c=chave: self.usar(c))
        self.pe.bt_inicio.clicked.connect(lambda *_: self.comecar_em((self.pe.sp_u0.value(), self.pe.sp_v0.value())))
        self.pe.bt_inserir.clicked.connect(lambda *_: self.inserir_digitado())
        self.pe.bt_apagar.clicked.connect(lambda *_: self.apagar_selecionadas())
        self.pe.bt_membro.clicked.connect(lambda *_: self.abrir_membro())
        self.pe.bt_cota.clicked.connect(lambda *_: self.dialogo_cota(self.sel[0]) if self.sel else
                                        QMessageBox.information(self.j, "Cota inteligente",
                                                                "Selecione uma linha (clique nela ou na lista)."))
        self.pe.lista.itemSelectionChanged.connect(self._lista_mudou)
        self.pe.rel.relacao.connect(self.adicionar_relacao)
        self.pe.rel.cotar.connect(self.cotar_selecao)
        self.pe.rel.apagar.connect(self.apagar_relacao)
        self.pe.rel.editar_cota.connect(self.editar_cota)
        self.pe.bt_arestas.clicked.connect(lambda *_: self.acao_arestas())
        self.ligar_painel_furo()                                    # painel Furo (Hole Wizard) no PM do esboço
        for chave, b in self.pe.bt_acao.items():
            b.clicked.connect(lambda *_, c=chave: getattr(self, "acao_" + c)())
        self.pe.sp_grade.valueChanged.connect(lambda _: self.j.desenhar() if self.ativo else None)
        self.pe.ck_ver_grade.toggled.connect(lambda _: self.j.desenhar() if self.ativo else None)
        self.pe.prop.construcao.connect(lambda _: self.acao_construcao())
        self.pe.prop.parametros.connect(self.mudar_parametros)
        self.pe.prop.ponto.connect(self.mudar_ponto)
        self.pe.prop.apagar_rel.connect(self._apagar_rel_prop)
        self.pe.multi.relacao.connect(self.adicionar_relacao)
        self.pe.prop.relacao.connect(self.adicionar_relacao)
        self.pe.multi.apagar_rel.connect(self._apagar_rel_prop)
        self.pe.multi.construcao.connect(lambda _: self.acao_construcao())
        self.pe.prop.editar_cota.connect(self.editar_cota)
        self.pmb.bt_todas.clicked.connect(lambda *_: self._membro_sel([k for k, ln in enumerate(self.linhas)
                                                                        if not ln["perfil"]]))
        self.pmb.bt_limpar.clicked.connect(lambda *_: self._membro_sel([]))
        self.pmb.seletor.mudou.connect(lambda _: self.j.desenhar() if self.membro else None)
        self.pmb.sp_ang.valueChanged.connect(lambda _: self.j.desenhar() if self.membro else None)
        self.pmb.ck_ver3d.toggled.connect(lambda _: self.j.desenhar() if self.membro else None)
        self.pmb.perfil_mudou.connect(lambda: self.j.desenhar() if self.membro else None)
        self.ligar_recarregar()                                     # botão Recarregar (Ctrl+B) dos painéis
        self.ligar_grupos()                                         # grupos + bolinhas do Membro estrutural
        for area in (self.pep, self.area_pmp, self.area_pfs, self.area_pch):   # vão para a pilha só quando abertos:
            j.destroyed.connect(area.deleteLater)       # sem dono, os lambdas deles prendiam a janela fechada (r33)

    PREVIA_COTA = ("cota_prev_seg", "cota_prev_tri", "cota_prev_txt")
