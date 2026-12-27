"""Tempo r50: figuras determinísticas nos testes (interface/msaa.py).

Com MSAA de 8 amostras (padrão do programa) cada desenho da mesma cena variava ±1 nos pixels de borda entre cores
próximas (barra de cores de 256 cores, sombreado) — as figuras do relatório mudavam entre duas rodadas iguais.
A suíte roda sem anti-aliasing (OPENFRIM_MSAA_AMOSTRAS=0 no conftest; com 2 e 4 amostras ainda varia em blocos de
4 px, mais raro): duas renderizações iguais = bytes iguais. Fora dos
testes, sem a variável, o tema do pyvista não muda."""
import numpy as np
import pyvista as pv

import interface.app  # noqa: F401 — aplica OPENFRIM_MSAA_AMOSTRAS ao tema (como o programa)
from interface import msaa


def _barra(pl):
    """Faixas de cores próximas (jet, 256) com a barra de cores: o caso que variava com 8 amostras."""
    lin = pv.Line((0, 0, 0), (10, 0, 3), resolution=50)
    lin["v"] = np.linspace(2.77, 13.22, lin.n_points)
    at = pl.add_mesh(lin, scalars="v", cmap="jet", line_width=5, clim=(2.77, 13.22), n_colors=256,
                     show_scalar_bar=False)
    pl.add_mesh(pv.Sphere(), color="tan", smooth_shading=True, ambient=0.3, diffuse=0.7)
    pl.add_scalar_bar(title="D", mapper=at.mapper, vertical=True, interactive=False, color="k", width=0.06,
                      height=0.4, position_x=0.88, position_y=0.5, n_labels=0, outline=False, fill=False)
    pl.camera_position = [(5.0, -20.0, 8.0), (5.0, 0.0, 1.0), (0.0, 0.0, 1.0)]


def test_variavel_dos_testes_aplicada():
    assert msaa.amostras_pedidas() == 0
    assert pv.global_theme.anti_aliasing is None


def test_sem_variavel_o_tema_nao_muda(monkeypatch):
    monkeypatch.delenv(msaa.VARIAVEL, raising=False)
    tema = pv.themes.Theme()
    antes = (tema.anti_aliasing, tema.multi_samples)
    msaa.aplicar(tema)
    assert (tema.anti_aliasing, tema.multi_samples) == antes


def test_valores_da_variavel(monkeypatch):
    for v, esperado in (("0", 0), ("16", 16), ("x", None), ("-1", None), ("", None)):
        monkeypatch.setenv(msaa.VARIAVEL, v)
        assert msaa.amostras_pedidas() == esperado, v
    monkeypatch.setenv(msaa.VARIAVEL, "0")
    tema = pv.themes.Theme()
    msaa.aplicar(tema)
    assert tema.anti_aliasing is None
    monkeypatch.setenv(msaa.VARIAVEL, "2")
    msaa.aplicar(tema)
    assert (tema.anti_aliasing, tema.multi_samples) == ("msaa", 2)


def _imagens(n):
    """Plotter novo com a cena; n desenhos de novo (Render) e a imagem de cada um."""
    pl = pv.Plotter(off_screen=True, window_size=(800, 500))
    try:
        assert pl.ren_win.GetMultiSamples() == 0
        _barra(pl)
        imgs = []
        for _ in range(n):
            pl.ren_win.Render()                    # cada desenho de novo (com 8 amostras: bytes diferentes)
            imgs.append(pl.screenshot(return_img=True).tobytes())
        return imgs
    finally:
        pl.close()


def test_redesenhar_a_mesma_cena_da_os_mesmos_bytes():
    imgs = _imagens(4) + _imagens(2)               # outro plotter (contexto OpenGL e atores novos): os mesmos bytes
    assert [i == imgs[0] for i in imgs] == [True] * len(imgs)
