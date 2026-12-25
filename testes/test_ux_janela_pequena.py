"""UX A01 (25/dez): a janela não encolhia abaixo de 1086×920 (o painel Exibição exigia 592 px de altura) e passava de
notebook 1366×768 e de 1920×1080 com escala de 150 % (1280×720 lógicos, ~640 px úteis). Agora a Exibição rola e a
vista 3D pede menos; a janela cabe em 1280×640 com a barra de status visível."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def j():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j.resize(1500, 900)
    j.show()
    yield j
    j.modificado = False
    j.close()


def test_minimo_cabe_em_1280x640(j):
    m = j.minimumSizeHint()
    assert m.width() <= 1280 and m.height() <= 640, m.toTuple()


def test_encolhe_e_mostra_a_barra_de_status(j):
    from PySide6.QtWidgets import QApplication, QScrollArea
    j.resize(1280, 640)
    QApplication.processEvents()
    assert j.width() <= 1280 and j.height() <= 640, j.size().toTuple()
    sb = j.statusBar()
    assert sb.isVisible() and sb.geometry().bottom() <= j.height()
    assert isinstance(j._docks["Exibição"].widget(), QScrollArea)          # rola em vez de empurrar a janela
    assert j.cb_vista.isVisibleTo(j._docks["Exibição"].widget().widget())
