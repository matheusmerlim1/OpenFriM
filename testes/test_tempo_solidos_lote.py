"""Rodada 16: nas figuras de um lote (memória de cálculo, PowerPoint) o sólido dos perfis (malha, normais e arestas,
perfil_ui.solido_pronto) é feito uma vez por conjunto de barras (selecao._solido); fora do lote, a cada desenho.
O desenhado é o mesmo: os mesmos pontos, células e arestas que o desenhar_solido de antes calculava."""
import numpy as np
import pytest

pytest.importorskip("pyvista")

from interface import perfil_ui as PU  # noqa: E402
from interface.janela.selecao import SelecaoMixin  # noqa: E402
from testes.modelos_grandes import andaime_grande  # noqa: E402


class _J:
    _solido = SelecaoMixin._solido


def _contar(monkeypatch):
    n = []
    orig = PU.malha_modelo

    def contar(m, barras=None):
        n.append(1)
        return orig(m, barras)
    monkeypatch.setattr(PU, "malha_modelo", contar)
    return n


def _iguais(a, b):
    for x, y in zip(a, b):
        assert np.array_equal(np.asarray(x.points), np.asarray(y.points))
        assert np.array_equal(np.asarray(x.faces if x.n_cells and x.faces.size else x.lines),
                              np.asarray(y.faces if y.n_cells and y.faces.size else y.lines))
        for k in x.point_data:
            assert np.array_equal(x.point_data[k], y.point_data[k])


def test_solido_uma_vez_por_conjunto_no_lote_e_sempre_fora(monkeypatch):
    m = andaime_grande(2, 1, 1, n_combos=1)
    fs = list(m.barras)
    antes = PU.solido_pronto(PU.malha_modelo(m, fs))          # o que o desenhar_solido calculava a cada desenho
    n = _contar(monkeypatch)
    j = _J()
    j._plotters_lote = {}                                     # dentro do lote
    a = j._solido(m, fs)
    assert j._solido(m, fs) is a and len(n) == 1
    j._solido(m, fs[:3])                                      # outro conjunto: outro sólido
    assert len(n) == 2
    _iguais(antes, a)
    j._plotters_lote, j._memo_lote = None, {}                 # fora do lote: de novo a cada desenho
    j._solido(m, fs)
    j._solido(m, fs)
    assert len(n) == 4


def test_desenhar_com_o_solido_pronto_igual_ao_de_antes():
    import pyvista as pv
    m = andaime_grande(2, 1, 1, n_combos=1)
    malha = PU.malha_modelo(m)
    pl1, pl2 = pv.Plotter(off_screen=True), pv.Plotter(off_screen=True)
    try:
        PU.desenhar_solido(pl1, malha, "#ff0000", nome="s")
        PU.desenhar_solido(pl2, None, "#ff0000", nome="s", pronto=PU.solido_pronto(malha))
        assert set(pl1.actors) == set(pl2.actors) == {"s", "s_arestas"}
        _iguais([pl1.actors[k].mapper.dataset for k in ("s", "s_arestas")],
                [pl2.actors[k].mapper.dataset for k in ("s", "s_arestas")])
        assert pl1.actors["s"].GetPickable() == pl2.actors["s"].GetPickable() == 1
        assert PU.desenhar_solido(pl1, None, "#ff0000") is None and PU.solido_pronto(None) is None
    finally:
        pl1.close()
        pl2.close()
