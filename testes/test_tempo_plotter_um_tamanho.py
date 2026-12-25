"""Plotter do lote um tamanho por vez (rodada 27 de tempo): ao pedir outro tamanho, os plotters LIVRES dos outros
tamanhos são fechados (cada um segura o contexto OpenGL e as imagens do tamanho dele — o pico de RAM da memória do
galpão médio caiu ~100 MB); o que está em uso fica; o mesmo tamanho continua reaproveitado; a figura do plotter
recriado é igual à de um plotter novo.
Rodada 34: o livre de outro tamanho não fecha — muda de tamanho e serve (criar ~0,3 s + fechar ~0,14 s, 3× por
relatório); continua um plotter por vez e a figura igual à de um plotter novo daquele tamanho."""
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
    pl.clear()                                          # como a janela desenha (desenhar começa com clear: luzes)
    pl.set_background("white")
    pl.add_mesh(pv.Cube(), color="red")
    pl.camera_position = [(5, 4, 3), (0, 0, 0), (0, 0, 1)]
    return np.asarray(pl.screenshot(), int)


def test_livre_de_outro_tamanho_muda_de_tamanho_e_mesmo_tamanho_reaproveita(monkeypatch):
    j = _J()
    criados = []
    orig = pv.Plotter.__init__
    monkeypatch.setattr(pv.Plotter, "__init__", lambda self, *a, **k: (criados.append(1), orig(self, *a, **k))[1])
    with PL.lote(j):
        a = PL.novo(j, A)
        PL.devolver(j, a)
        assert PL.novo(j, A) is a                       # mesmo tamanho: o mesmo plotter
        PL.devolver(j, a)
        b = PL.novo(j, B)                               # outro tamanho: o livre de A muda para B (r34)
        assert b is a and list(j._plotters_lote) == [B] and tuple(b.window_size) == B
        assert b.render_window is not None and len(criados) == 1
        PL.devolver(j, b)
        assert j._plotters_uso == []
    assert j._plotters_lote is None and b.render_window is None


def test_varios_livres_um_muda_de_tamanho_os_outros_fecham():
    j = _J()
    with PL.lote(j):
        a, b = PL.novo(j, A), PL.novo(j, B)              # dois em uso ao mesmo tempo
        PL.devolver(j, a)
        PL.devolver(j, b)
        c = PL.novo(j, (300, 180))
        assert list(j._plotters_lote) == [(300, 180)] and c is a and b.render_window is None
        PL.devolver(j, c)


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
            if tam == B:
                imgb = img
    assert img.shape == ref.shape and np.array_equal(img, ref)
    novo = pv.Plotter(off_screen=True, window_size=B)      # o que mudou de A para B = um novo de B
    refb = _fig(novo)
    novo.close()
    assert imgb.shape == refb.shape and np.array_equal(imgb, refb)
