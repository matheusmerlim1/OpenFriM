"""Linhas das cargas distribuídas numa malha só por cor (rodada 12 de tempo, 23/dez): eram um add_mesh por trecho
(71 mil atores no andaime grande; as 39 figuras de cargas da memória 81 → 3 s). Os mesmos segmentos, na mesma ordem,
e a mesma imagem."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pv = pytest.importorskip("pyvista")

from interface.janela.linhas_lote import polilinhas  # noqa: E402


def _lista():
    rng = np.random.default_rng(5)
    return [rng.normal(size=(int(n), 3)) * 100 for n in rng.integers(2, 9, 60)] + [np.zeros((0, 3))]


def test_mesmos_pontos_e_segmentos_que_um_lines_from_points_por_polilinha():
    lista = _lista()
    p = polilinhas(lista)
    pts, cel, desl = [], [], 0
    for x in lista:
        if not len(x):
            continue
        q = pv.lines_from_points(x)
        pts.append(np.asarray(q.points))
        cel.append(q.lines.reshape(-1, 3)[:, 1:] + desl)
        desl += len(x)
    assert np.asarray(p.points).tobytes() == np.concatenate(pts).tobytes()
    assert np.array_equal(p.lines.reshape(-1, 3)[:, 1:], np.concatenate(cel))
    assert set(p.lines.reshape(-1, 3)[:, 0].tolist()) == {2}
    assert polilinhas([]).n_points == 0


def test_mesma_imagem_que_um_ator_por_polilinha():
    lista = _lista()
    imgs = []
    for juntas in (False, True):
        pl = pv.Plotter(off_screen=True, window_size=(300, 200))
        pl.set_background("white")
        if juntas:
            pl.add_mesh(polilinhas(lista), color="#1565c0", line_width=2, pickable=False)
        else:
            for x in lista[:-1]:
                pl.add_mesh(pv.lines_from_points(x), color="#1565c0", line_width=2, pickable=False)
        pl.camera_position = "iso"
        pl.reset_camera()
        imgs.append(np.asarray(pl.screenshot(), int))
        pl.close()
    assert np.abs(imgs[0] - imgs[1]).max() <= 2


def test_vista_cargas_usa_uma_malha_de_linhas_por_cor():
    from interface.janela import simbolos, simbolos_cargas        # r51: as setas das cargas em simbolos_cargas
    src = "".join(open(m.__file__, encoding="utf-8").read() for m in (simbolos, simbolos_cargas))
    assert "pv.lines_from_points(lin)" not in src and "polilinhas(linhas)" in src
