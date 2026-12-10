"""Painel "Modelo": edição por tabelas (nós, barras, seções, materiais, cargas, combinações, norma).

Unidades na tela: mm, kN, kN/m, kN·m, MPa, kN/m³ (internamente N e mm). Toda edição vai direto para o ModeloSAP e
emite `mudou`; a janela descarta resultados velhos e redesenha.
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


class EditorModelo(NosBarrasMixin, SecoesMateriaisMixin, CargasEditorMixin, CombosNormaMixin, QWidget):
    mudou = Signal()
    barra_escolhida = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.m = None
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
        self.setEnabled(False)

    # ---- comum -------------------------------------------------------------------------------------------------
    def definir_modelo(self, m):
        self.m = m
        self.setEnabled(m is not None)
        self.recarregar()

    def recarregar(self):
        if self.m is None:
            return
        for f in (self._carregar_nos, self._carregar_barras, self._carregar_secoes, self._carregar_materiais,
                  self._carregar_cargas, self.aba_areas.carregar, self._carregar_combos, self._carregar_norma):
            f()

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
