"""Plotter fora da tela reaproveitado nas figuras de um lote (rodada 12 de tempo, 23/dez): criar o plotter e o 1º
Render (contexto OpenGL) custavam ~0,13 s por figura; a memória do andaime grande com 6 combinações (168 figuras)
caiu de ~108 s para ~21 s junto com as linhas de carga numa malha. A figura tem de sair IGUAL à de um plotter novo
(pixel a pixel): o plotter devolvido volta ao estado de novo, inclusive o "ainda não desenhado" do pyvista (sem isso
o widget dos eixos saía 1 desenho adiantado)."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pv = pytest.importorskip("pyvista")

from interface.janela import legenda_faixa as LF  # noqa: E402
from interface.janela import plotter_lote as PL  # noqa: E402

TAM = (1600, 1000)                 # o da memória (com 640 × 400 o widget dos eixos não mostrava a diferença)


class _J:
    pass


def _figura(pl, qual, legenda, rotulos, eixos):
    """Como a janela desenha: clear, malha (com barra de cores), eixos e texto antes da câmera, render() no meio,
    camada de cima e faixa das legendas."""
    pl.clear()
    pl.set_background("white")
    m = pv.Cube(x_length=3).triangulate().subdivide(1)
    m["v"] = np.arange(m.n_points, dtype=float)
    pl.add_mesh(m, scalars="v", show_scalar_bar=legenda, style="wireframe", line_width=3)
    if rotulos:
        pts = np.random.default_rng(1).normal(size=(12, 3))
        pl.add_point_labels(pts, [f"Q = {k}" for k in range(12)], always_visible=True, show_points=False,
                            point_size=0, shape_opacity=0.75)
    if eixos:
        pl.add_axes(color="black")
        pl.add_text("*Isométrica", position=(6, 4), font_size=10, color="black", name="nome_vista")
    from interface.janela.simbolos import SimbolosMixin
    sobre = SimbolosMixin._camada_sobre(pl)                  # camada de cima (links) como na vista
    sobre.AddActor(pl.add_mesh(pv.Line((0, 0, 0), (2, 2, 2)), color="purple", line_width=4))
    pl.camera_position = [(10, 10, 10), (0, 0, 0), (0, 0, 1)]
    {"iso": pl.view_isometric, "xy": pl.view_xy, "xz": pl.view_xz}[qual]()
    (pl.disable_parallel_projection if qual == "iso" else pl.enable_parallel_projection)()
    pl.reset_camera()
    pl.camera.zoom(1.15)
    pl.render()
    LF.separar(pl)
    return np.asarray(pl.screenshot(), int)


SEQ = [("iso", True, False, True), ("xy", False, True, True), ("xz", True, True, False), ("iso", False, False, True),
       ("xy", True, False, True)]


def test_figuras_do_lote_iguais_as_de_um_plotter_novo():
    novos = []
    for s in SEQ:
        pl = pv.Plotter(off_screen=True, window_size=TAM)
        novos.append(_figura(pl, *s))
        pl.close()
    j = _J()
    criados = []
    with PL.lote(j):
        for s, ref in zip(SEQ, novos):
            pl = PL.novo(j, TAM)
            criados.append(pl)
            img = _figura(pl, *s)
            PL.devolver(j, pl)
            assert np.abs(img - ref).max() <= 2, s           # o desenho é o mesmo (só ruído de 1–2 níveis)
            assert (np.abs(img - ref).max(axis=2) > 0).sum() < 50, s
    assert len({id(p) for p in criados}) == 1                 # um plotter só no lote
    assert criados[0].render_window is None                   # fechado no fim do lote
    assert j._plotters_lote is None


def test_fora_do_lote_plotter_novo_e_fechado():
    j = _J()
    a = PL.novo(j, TAM)
    PL.devolver(j, a)
    b = PL.novo(j, TAM)
    assert a is not b and a.render_window is None
    PL.devolver(j, b)


def test_lote_aninhado_usa_o_de_fora_e_tamanhos_diferentes_tem_plotters_diferentes():
    j = _J()
    with PL.lote(j):
        a = PL.novo(j, TAM)
        PL.devolver(j, a)
        with PL.lote(j):
            assert PL.novo(j, TAM) is a
            PL.devolver(j, a)
        assert j._plotters_lote is not None
        c = PL.novo(j, (320, 200))
        assert c is not a
        PL.devolver(j, c)
    assert a.render_window is None and c.render_window is None
