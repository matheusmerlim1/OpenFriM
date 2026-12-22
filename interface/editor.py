"""Painel "Modelo" (coluna da direita): tabelas de nós, barras, seções, materiais, cargas, áreas, combinações e norma.

22/dez (pedido do usuário): as tabelas são SÓ DE CONSULTA — seleção, ordenação, cópia e o sincronismo com a vista
continuam; o que entra no modelo entra pelo painel de edição que aparece à esquerda (interface/editor_abas/edicao.py:
duplo clique numa linha ou Editar…). Unidades na tela: mm, kN, kN/m, kN·m, MPa, kN/m³ (internamente N e mm). Toda
edição vai direto para o ModeloSAP e emite `mudou`; a janela descarta resultados velhos e redesenha.
"""

from __future__ import annotations
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QMessageBox, QTabWidget, QVBoxLayout, QWidget
from nucleo import modelador as M  # noqa: F401 (reexportado)
from nucleo.conversor_sap import DIRECOES, CargaBarra, Padrao  # noqa: F401 (reexportado)
from interface.editor_abas.constantes import DIRS, ROTULAS  # noqa: F401
from interface.editor_abas.util import Tabela, botao, combo, escrever_fatores, fmt, ler_fatores, num  # noqa: F401
from interface.editor_abas.nos_barras import NosBarrasMixin
from interface.editor_abas.secoes_materiais import SecoesMateriaisMixin
from interface.editor_abas.cargas import CargasEditorMixin
from interface.editor_abas.combos_norma import CombosNormaMixin
from interface.editor_abas.edicao import EdicaoMixin


LINHAS_GRANDE = 5000           # nós + barras + cargas: acima disto as abas pesadas carregam só quando vistas


def linhas_modelo(m) -> int:
    """Linhas das tabelas pesadas do editor (nós, barras, cargas nodais e distribuídas, áreas)."""
    n = len(m.juntas) + len(m.barras) + len(getattr(m, "areas", {}) or {})
    for p in m.padroes.values():
        n += len(p.nos) + sum(len(c.trechos) for c in p.barras)
    return n


class EditorModelo(EdicaoMixin, NosBarrasMixin, SecoesMateriaisMixin, CargasEditorMixin, CombosNormaMixin, QWidget):
    mudou = Signal()
    barra_escolhida = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.m = None
        self.forms, self.paineis = {}, {}                 # comandos e painéis de edição da esquerda (por aba)
        v = QVBoxLayout(self)
        v.setContentsMargins(2, 2, 2, 2)
        self.abas = QTabWidget()
        self.abas.tabBar().setUsesScrollButtons(True)
        v.addWidget(self.abas)
        self._aba_nos()
        self._aba_barras()
        self._aba_secoes()
        self._aba_materiais()
        self._aba_cargas()
        from interface.areas_ui import AbaAreas
        self.aba_areas = AbaAreas(self)
        self._aba(self.aba_areas, "Áreas")
        self._aba_combos()
        self._aba_norma()
        self._pendentes = {}                               # abas pesadas a carregar quando vistas (modelo grande)
        self.abas.currentChanged.connect(lambda *_: self._carregar_pendente())
        self.setEnabled(False)

    # ---- comum -------------------------------------------------------------------------------------------------
    def definir_modelo(self, m):
        if self._edicao:                                   # outro modelo: painel de edição do anterior fecha
            self.fechar_edicao()
        self.m = m
        self.setEnabled(m is not None)
        self.recarregar()

    def recarregar(self):
        """Tabelas a partir do modelo. Modelo grande (> LINHAS_GRANDE linhas de nós + barras + cargas): as abas
        pesadas (Nós, Barras, Cargas, Áreas) só são preenchidas quando aparecem na tela — antes, abrir um modelo de
        17 000 barras e 100 000 cargas preenchia todas na hora (17/dez); toda edição chama recarregar."""
        if self.m is None:
            return
        pesadas = {"Nós": self._carregar_nos, "Barras": self._carregar_barras, "Cargas": self._carregar_cargas,
                   "Áreas": self.aba_areas.carregar}
        if linhas_modelo(self.m) <= LINHAS_GRANDE:
            self._pendentes = {}
            for f in (self._carregar_nos, self._carregar_barras, self._carregar_secoes, self._carregar_materiais,
                      self._carregar_cargas, self.aba_areas.carregar, self._carregar_combos, self._carregar_norma):
                f()
        else:
            self._pendentes = pesadas
            for f in (self._carregar_secoes, self._carregar_materiais, self._carregar_combos, self._carregar_norma):
                f()
            self._carregar_pendente()
        self._atualizar_edicao()

    def _carregar_pendente(self, forcar: bool = False):
        """Preenche a aba atual se ela ficou para depois (só com o painel na tela, ou forcar=True: print da janela
        sem mostrá-la — `--print` deixava a aba Nós vazia no modelo grande, 17/dez)."""
        if not self._pendentes or not (forcar or self.isVisible()):
            return
        f = self._pendentes.pop(self.abas.tabText(self.abas.currentIndex()), None)
        if f is not None:
            f()

    def carregar_tudo(self):
        """Preenche já as abas que ficaram para depois (exportar/ler todas as tabelas)."""
        while self._pendentes:
            self._pendentes.popitem()[1]()

    def showEvent(self, ev):
        super().showEvent(ev)
        self._carregar_pendente()

    def _editou(self, recarregar=False):
        if recarregar:
            self.recarregar()
        self.mudou.emit()

    def _erro(self, e):
        QMessageBox.warning(self, "Modelo", str(e))
        self.recarregar()

    # ---- nós ---------------------------------------------------------------------------------------------------
    def _aba(self, w, titulo):
        """Aba com rolagem: o painel pode ficar estreito (antes a aba Combinações travava o painel em ~700 px)."""
        from PySide6.QtWidgets import QFrame, QScrollArea
        sa = QScrollArea()
        sa.setWidget(w)
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        self.abas.addTab(sa, titulo)


    # ---- materiais ---------------------------------------------------------------------------------------------
    CAMPOS_MAT = [("E", 1.0), ("nu", 1.0), ("gama", 1e-6), ("Fy", 1.0), ("Fu", 1.0)]   # tela = interno / fator
