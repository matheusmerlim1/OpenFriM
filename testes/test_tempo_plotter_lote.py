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


def test_lote_aninhado_usa_o_de_fora_e_outro_tamanho_muda_o_tamanho():
    j = _J()
    with PL.lote(j):
        a = PL.novo(j, TAM)
        PL.devolver(j, a)
        with PL.lote(j):
            assert PL.novo(j, TAM) is a
            PL.devolver(j, a)
        assert j._plotters_lote is not None
        c = PL.novo(j, (320, 200))
        assert c is a and tuple(c.window_size) == (320, 200)      # r34: o livre muda de tamanho
        PL.devolver(j, c)
    assert a.render_window is None and c.render_window is None


def test_memo_uma_vez_por_objeto_dentro_do_lote():
    j, n = _J(), []

    def fazer():
        n.append(1)
        return len(n)
    a, b = object(), object()
    assert PL.memo(j, "x", a, fazer) == 1 and PL.memo(j, "x", a, fazer) == 2      # fora do lote: sempre
    with PL.lote(j):
        assert PL.memo(j, "x", a, fazer) == 3 and PL.memo(j, "x", a, fazer) == 3
        assert PL.memo(j, "x", b, fazer) == 4                                   # outro modelo: de novo
        assert PL.memo(j, "y", b, fazer) == 5
    assert PL.memo(j, "x", b, fazer) == 6                                       # o lote acabou


def test_tam_e_geometria_do_modelo_iguais_no_lote():
    from types import SimpleNamespace
    from interface.janela.simbolos import SimbolosMixin
    from interface.janela.vista import VistaMixin

    class _V(SimbolosMixin, VistaMixin):
        pass
    v = _V()
    v.proj = SimpleNamespace(sap=SimpleNamespace(juntas={1: np.zeros(3), 2: np.array([4000.0, 0, 0]),
                                                         3: np.array([0, 2500.0, 900.0])},
                                                 barras={7: {"i": 1, "j": 2}, 9: {"i": 2, "j": 3}}))
    fora = (v._tam(), v._geo_sap())
    with PL.lote(v):
        dentro = [(v._tam(), v._geo_sap()) for _ in range(2)]
        assert dentro[0][1][0] is dentro[1][1][0] and not dentro[0][1][0].flags.writeable
        dentro[0][1][3].append(99)                                  # a lista de nós é cópia
        assert v._geo_sap()[3] == [1, 2, 3]
    for t, g in dentro:
        assert t == fora[0]
        assert all(np.array_equal(x, y) for x, y in zip(g[:3], fora[1][:3])) and g[3][:3] == fora[1][3]


def test_figura_do_plotter_que_mudou_de_tamanho_igual_a_de_um_novo():
    """r34: o plotter do lote muda de tamanho (Word 1600 × 1000 → PowerPoint 1400 × 720 → Word) em vez de ser
    fechado e recriado — a figura do tamanho novo é a de um plotter novo daquele tamanho."""
    outro = (1400, 720)
    refs = {}
    for tam in (TAM, outro):
        pl = pv.Plotter(off_screen=True, window_size=tam)
        refs[tam] = [_figura(pl, *s) for s in SEQ[:1]][0]
        pl.close()
    j = _J()
    with PL.lote(j):
        for tam in (TAM, outro, TAM, outro):
            pl = PL.novo(j, tam)
            img = _figura(pl, *SEQ[0])
            PL.devolver(j, pl)
            assert img.shape == refs[tam].shape
            assert np.abs(img - refs[tam]).max() <= 2 and (np.abs(img - refs[tam]).max(axis=2) > 0).sum() < 50, tam
