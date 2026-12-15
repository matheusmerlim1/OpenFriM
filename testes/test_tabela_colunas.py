"""Colunas das tabelas (15/dez): largura arrastável, ordem por arrastar e menu do botão direito no cabeçalho."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def app():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_menu_move_oculta_mostra_e_volta_ao_original(app):
    from PySide6.QtWidgets import QHeaderView
    from interface import tabela_colunas as TC
    from interface.resultados_painel import COL_BARRAS, _Tab
    t = _Tab(COL_BARRAS)
    hh = t.horizontalHeader()
    assert hh.sectionsMovable() and hh.sectionResizeMode(0) == QHeaderView.Interactive
    t.preencher([[1, "W200X26.6", 2000, "", "", 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 0.5]])
    hh.resizeSection(5, 40)                                   # usuário estreita a coluna P
    t.preencher([[2, "W200X26.6", 2000, "", "", 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 0.5]])
    assert hh.sectionSize(5) == 40                            # preencher de novo não desfaz a largura escolhida
    nomes = [a.text() for a in TC.menu(t, 5).actions()]
    assert any("para a esquerda" in n for n in nomes) and any(n.startswith("Ocultar") for n in nomes)
    TC.mover(t, 5, -1)
    assert hh.visualIndex(5) == 4
    TC.mover(t, 0, -1)                                        # já é a primeira: nada muda
    assert hh.visualIndex(0) == 0
    hh.setSectionHidden(3, True)
    sub = next(a.menu() for a in TC.menu(t, 0).actions() if a.text() == "Mostrar coluna")
    assert [a.text() for a in sub.actions()] == [COL_BARRAS[3]]
    TC.original(t)
    assert all(hh.visualIndex(c) == c and not hh.isSectionHidden(c) for c in range(hh.count()))
    t.cellClicked.emit(0, 0)                                  # coluna 0 lógica continua a do número da barra
    assert t.item(0, 0).data(0) == 2


def test_tabela_do_editor_tambem_tem_menu(app):
    from interface.editor_abas.util import Tabela
    t = Tabela(["A", "B"])
    assert t.horizontalHeader().sectionsMovable()
    assert t.horizontalHeader().contextMenuPolicy() == __import__("PySide6.QtCore", fromlist=["Qt"]).Qt.CustomContextMenu
