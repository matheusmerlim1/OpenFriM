"""Tempo r35: Analisar abraçadeiras levava 1,6–2,2 s na plataforma nativa (87 ms offscreen) — cada add_mesh/add_actor
do pyvistaqt desenha a janela (Render ~9 ms), e um desenho do andaime com as abraçadeiras somava ~23 Render. Agora
desenhar() na vista da tela suspende o Render e desenha uma vez no fim: a cena e a imagem são as do desenho de antes
(_desenhar_vista sem suspender, Render a cada ator). Com QT_QPA_PLATFORM=windows a imagem é comparada pixel a pixel."""
import re

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from testes.test_abracadeiras_vista import _verificado
from testes.test_simulacoes import app, j  # noqa: F401


def _contar_render(j):
    """Pedidos de Render que valem (fora da suspensão) — na offscreen a janela não desenha, mas o pedido conta."""
    pl, n = j.vista, []
    orig = pl.render

    def render():
        if not pl.suppress_rendering:
            n.append(1)
        return orig()
    pl.render = render
    return n, lambda: pl.__dict__.pop("render", None)


def _cena(j):
    from pyvista.plotting.utilities.regression import image_from_window
    atores = sorted((re.sub(r"\(Addr=\w+\)", "", k), bool(a.GetVisibility())) for k, a in j.vista.actors.items())
    rw = j.vista.render_window
    rw.MakeCurrent()
    rw.Render()
    img = np.array(image_from_window(rw), copy=True) if rw.GetReadyForRendering() else None
    return atores, img, tuple(map(tuple, j.vista.camera_position))


def test_um_render_e_mesma_imagem(j, tmp_path):  # noqa: F811
    j.setAttribute(Qt.WA_DontShowOnScreen, True)         # mostrada (fora da tela): a vista desenha de verdade
    j.resize(1200, 800)
    j.show()
    QApplication.processEvents()
    _verificado(j, tmp_path, "todas")
    n, soltar = _contar_render(j)
    try:
        j.desenhar()
        novo = len(n)
        depois = _cena(j)
        n.clear()
        j._desenhar_vista(False, j.vista)                # o desenho de antes: Render a cada ator
        antes_n = len(n)
        antes = _cena(j)
    finally:
        soltar()
    assert novo == 1 and antes_n > 10, (novo, antes_n)
    assert depois[0] == antes[0] and "abrac_maior" in dict(depois[0]) and depois[2] == antes[2]
    if antes[1] is not None:                             # plataforma nativa: os pixels
        assert depois[1].shape == antes[1].shape and np.array_equal(depois[1], antes[1])
    assert not j.vista.suppress_rendering


def test_suspensao_de_fora_continua(j, tmp_path):  # noqa: F811
    _verificado(j, tmp_path, "todas")
    j.vista.suppress_rendering = True                    # quem já suspendeu continua no comando
    try:
        j.desenhar()
        assert j.vista.suppress_rendering
    finally:
        j.vista.suppress_rendering = False
