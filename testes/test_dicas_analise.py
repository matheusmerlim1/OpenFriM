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


def test_todo_motor_tem_dica_e_o_combo_motor_mostra():
    """16/dez: o combo Motor ganha a mesma dica ao passar o mouse (o que é cada motor e quando usar)."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from nucleo.analises_info import DICAS_MOTOR, dica_motor
    from nucleo.projeto import MOTORES
    assert set(DICAS_MOTOR) == set(MOTORES)
    for k in MOTORES:
        assert "Indicado para" in dica_motor(k) and len(dica_motor(k)) > 120
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    from PySide6.QtCore import Qt
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.dicas_analise import aplicar
    cb = QtWidgets.QComboBox()
    for k, v in MOTORES.items():
        cb.addItem(v, k)
    aplicar(cb, motor=True)
    assert cb.itemData(1, Qt.ToolTipRole) == dica_motor("interno")
    cb.setCurrentIndex(3)
    assert cb.toolTip() == dica_motor("code_aster")


def test_combo_motor_da_janela_tem_dica(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    from PySide6.QtCore import Qt
    from nucleo.analises_info import dica_motor
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    monkeypatch.setenv("OPENFRIM_CONFIG", str(tmp_path / "cfg.ini"))
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    try:
        cb = j.cb_motor
        assert all(cb.itemData(i, Qt.ToolTipRole) == dica_motor(cb.itemData(i)) for i in range(cb.count()))
        assert cb.toolTip() == dica_motor(cb.currentData())
    finally:
        j.modificado = False
        j.close()
