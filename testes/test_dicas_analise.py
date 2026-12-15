"""Dica de cada análise no combo Análise (pedido de 16/dez): o que é e quando usar."""
import os

import pytest

from nucleo.analises_info import DICAS, dica
from nucleo.projeto import ANALISES


def test_toda_analise_tem_dica_com_indicacao():
    assert set(DICAS) == set(ANALISES)
    for k in ANALISES:
        assert "Indicada para" in dica(k) and len(dica(k)) > 120
    assert dica("nada") == ""


def test_combo_mostra_a_dica_no_item_e_no_proprio_combo():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    from PySide6.QtCore import Qt
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.dicas_analise import aplicar
    cb = QtWidgets.QComboBox()
    for k, v in ANALISES.items():
        cb.addItem(v, k)
    aplicar(cb)
    assert cb.itemData(1, Qt.ToolTipRole) == dica("2a")
    cb.setCurrentIndex(2)
    assert cb.toolTip() == dica("flamb")
