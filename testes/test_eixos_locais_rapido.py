"""solver.eixos_locais em float do Python (17/dez, rodada 2 de tempo): tem de dar a MESMA matriz, bit a bit (também o
sinal do zero), da versão de antes com vetores numpy — guardada aqui como referência."""
import math

import numpy as np

from nucleo.solver import eixos_locais


def eixos_antigo(xi, xj, beta=0.0):
    """eixos_locais de antes (vetores numpy)."""
    d = xj - xi
    ex = d / math.sqrt(d @ d)
    Y = np.array([0.0, 1.0, 0.0])
    proj = Y - (Y @ ex) * ex
    npr = math.sqrt(proj @ proj)
    ey = np.array([-1.0, 0.0, 0.0]) if npr < 1e-9 else proj / npr
    ez = np.array([ex[1] * ey[2] - ex[2] * ey[1], ex[2] * ey[0] - ex[0] * ey[2], ex[0] * ey[1] - ex[1] * ey[0]])
    if beta:
        c, s = np.cos(beta), np.sin(beta)
        ey, ez = c * ey + s * ez, -s * ey + c * ez
    return np.array([ex, ey, ez])


def _iguais(a, b):
    return np.array_equal(a, b) and bool((np.signbit(a) == np.signbit(b)).all())


def test_igual_a_versao_numpy_bit_a_bit():
    rng = np.random.default_rng(11)
    casos = []
    for _ in range(20000):                                      # barras quaisquer, com e sem giro
        xi, xj = rng.normal(size=3) * 10 ** rng.uniform(0, 5), rng.normal(size=3) * 10 ** rng.uniform(0, 5)
        casos.append((xi, xj, float(rng.choice([0.0, rng.uniform(-np.pi, np.pi), np.pi / 2]))))
    eixos = [np.array(v, float) for v in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1),
                                          (1, 1, 0), (1, 0, -1), (0, -2, 3), (-0.0, 5, 0), (3, -0.0, -4))]
    for v in eixos:                                             # alinhadas aos eixos, verticais, zeros com sinal
        for L in (1.0, 250.0, 1e4 / 3):
            for b in (0.0, 0.3, -np.pi / 2):
                casos.append((np.array([10.0, -0.0, 3.0]), np.array([10.0, -0.0, 3.0]) + L * v, b))
                casos.append((np.zeros(3), L * v, b))
    for xi, xj, b in casos:
        assert _iguais(eixos_locais(xi, xj, b), eixos_antigo(xi, xj, b)), (xi, xj, b)
