"""Resultante das forças nos nós de um padrão (texto da árvore, memória): soma em ordem por np.cumsum (rodada 9 de
tempo, 18/dez) em vez de uma conta numpy por carga — o MESMO número, bit a bit, do laço de antes (copiado)."""
import numpy as np

from nucleo.memoria_calculo.calculos import _soma_em_ordem


def _laco_antigo(F, nos):
    for _, v in nos:
        F += np.asarray(v[:3], float)
    return F


def test_mesma_soma_bit_a_bit():
    rng = np.random.default_rng(3)
    for n in (1, 2, 17, 5000):
        esc = 10.0 ** rng.integers(-6, 9, (n, 1))
        nos = [(k, v) for k, v in enumerate(rng.normal(size=(n, 6)) * esc)]
        nos += [(0, (1e16, -1.0, 3.0, 0, 0, 0)), (1, [1.0, 1e-17, -1e16, 0.0, 0.0, 0.0])]
        F0 = rng.normal(size=3) * 1e5
        a, b = _laco_antigo(F0.copy(), nos), _soma_em_ordem(F0.copy(), nos)
        assert a.tobytes() == b.tobytes()


def test_formato_irregular_vai_pelo_laco():
    F = np.zeros(3)
    try:
        _laco_antigo(F.copy(), [(0, (1.0, 2.0))])
        esperado = None
    except ValueError as e:
        esperado = type(e)
    try:
        _soma_em_ordem(F.copy(), [(0, (1.0, 2.0))])
        obtido = None
    except ValueError as e:
        obtido = type(e)
    assert esperado is obtido is ValueError
