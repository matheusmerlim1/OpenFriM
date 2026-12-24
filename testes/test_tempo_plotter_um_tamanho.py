"""Plotter do lote um tamanho por vez (rodada 27 de tempo): ao pedir outro tamanho, os plotters LIVRES dos outros
tamanhos são fechados (cada um segura o contexto OpenGL e as imagens do tamanho dele — o pico de RAM da memória do
galpão médio caiu ~100 MB); o que está em uso fica; o mesmo tamanho continua reaproveitado; a figura do plotter
recriado é igual à de um plotter novo."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pv = pytest.importorskip("pyvista")

from interface.janela import plotter_lote as PL  # noqa: E402

A, B = (320, 200), (280, 160)


class _J:
    pass


def _fig(pl):
    pl.set_background("white")
    pl.add_mesh(pv.Cube(), color="red")
    pl.camera_position = [(5, 4, 3), (0, 0, 0), (0, 0, 1)]
    return np.asarray(pl.screenshot(), int)


def test_livre_de_outro_tamanho_fecha_e_mesmo_tamanho_reaproveita():
    j = _J()
    with PL.lote(j):
        a = PL.novo(j, A)
        PL.devolver(j, a)
        assert PL.novo(j, A) is a                       # mesmo tamanho: o mesmo plotter
        PL.devolver(j, a)
        b = PL.novo(j, B)                               # outro tamanho: o livre de A sai
        assert list(j._plotters_lote) == [B] and a.render_window is None
        PL.devolver(j, b)
        assert j._plotters_uso == []
    assert j._plotters_lote is None and b.render_window is None


def test_em_uso_nao_fecha():
    j = _J()
    with PL.lote(j):
        a = PL.novo(j, A)                               # ainda desenhando (não devolvido)
        b = PL.novo(j, B)
        assert set(j._plotters_lote) == {A, B} and a.render_window is not None
        PL.devolver(j, b)
        PL.devolver(j, a)
        c = PL.novo(j, B)                               # B já existe: nada fecha
        assert c is b and a.render_window is not None
        PL.devolver(j, c)


def test_figura_do_plotter_recriado_igual_a_um_novo():
    novo = pv.Plotter(off_screen=True, window_size=A)
    ref = _fig(novo)
    novo.close()
    j = _J()
    with PL.lote(j):
        for tam in (A, B, A):
            pl = PL.novo(j, tam)
            img = _fig(pl)
            PL.devolver(j, pl)
    assert img.shape == ref.shape and np.array_equal(img, ref)
