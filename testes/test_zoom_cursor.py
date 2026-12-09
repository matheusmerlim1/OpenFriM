"""Zoom no ponto sob o mouse (pedido 09/dez: "no solid o zoom foca no ponto; aqui só vai no centro")."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from interface.navegacao import deslocamento_zoom  # noqa: E402


def test_deslocamento_zoom():
    assert np.allclose(deslocamento_zoom((0, 0, 0), (10, 0, 0), 2.0), (5, 0, 0))
    assert np.allclose(deslocamento_zoom((0, 0, 0), (10, 0, 0), 0.5), (-10, 0, 0))
    assert np.allclose(deslocamento_zoom((1, 2, 3), (1, 2, 3), 3.0), (0, 0, 0))


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.mark.parametrize("paralela", [True, False])
def test_ponto_sob_o_cursor_fica_parado(app, paralela):
    from interface.app import Janela
    from nucleo.projeto import Projeto
    from interface.navegacao import Navegacao
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(Projeto.novo())
        j.vista.ren_win.SetSize(800, 600)
        j.camera("xz" if paralela else "iso")
        j.vista.render()
        nav = Navegacao.__new__(Navegacao)
        nav.j = j
        x, y = 650, 120                                   # longe do centro
        P0 = nav.ponto_na_tela(x, y)
        s0 = j.vista.camera.parallel_scale if paralela else j.vista.camera.distance
        nav.zoom_no_ponto(x, y, 2.0)
        P1 = nav.ponto_na_tela(x, y)
        assert np.allclose(P0, P1, atol=1e-6 * max(1.0, np.abs(P0).max()) + 1e-3)
        s1 = j.vista.camera.parallel_scale if paralela else j.vista.camera.distance
        assert s1 == pytest.approx(s0 / 2.0, rel=1e-6)    # aproximou mesmo
    finally:
        j.modificado = False
        j.close()
