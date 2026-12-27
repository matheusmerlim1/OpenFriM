"""Rodada 55 de tempo — cores da vista "Razão (norma)" (interface/janela/vista_razao._rgb): um pv.Color por COR da
faixa, não por razão distinta (andaime de 12 260 barras, ~13 mil razões distintas: 0,17 s → ~0,01 s por desenho).
As mesmas cores, ponto a ponto, que o pv.Color de cada valor distinto de antes."""
import numpy as np
import pytest

pv = pytest.importorskip("pyvista")

from interface.janela import vista_razao as VR  # noqa: E402
from interface.janela.constantes import faixa_aisc  # noqa: E402
from testes.cronometro import mais_rapida  # noqa: E402


def _antigo(valores):
    v = np.asarray([float(x) for x in valores], float).reshape(-1)
    if not len(v):
        return np.zeros((0, 3), np.uint8)
    uni, inv = np.unique(v, return_inverse=True)
    cores = np.array([pv.Color(faixa_aisc(float(x))).int_rgb for x in uni], np.uint8).reshape(-1, 3)
    return cores[inv.reshape(-1)]


@pytest.mark.parametrize("valores", [[], [0.0], [0.5, 0.5000001, 0.7, 0.9, 1.0, 1.0000001, 7.0, -1.0, np.inf],
                                     list(np.random.default_rng(2).uniform(0, 1.6, 5000))])
def test_mesmas_cores(valores):
    a, b = VR._rgb(valores), _antigo(valores)
    assert a.dtype == b.dtype and a.shape == b.shape and np.array_equal(a, b)


def test_mais_rapido_com_muitas_razoes():
    v = np.random.default_rng(3).uniform(0, 1.6, 13000)
    mais_rapida(lambda: VR._rgb(v), lambda: _antigo(v), fator=0.5)
