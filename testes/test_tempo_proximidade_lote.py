"""nucleo.proximidade com os candidatos em lote (rodada 6 de tempo, 23/dez): os mesmos pares e a mesma máscara da
versão de antes (dict de células, 27 consultas por ponto — guardada aqui como referência), em pontos 1D, 2D e 3D,
coincidentes, quase coincidentes (dos dois lados da tolerância) e coordenadas negativas e grandes."""
import math
import time
from collections import defaultdict
from itertools import product

import numpy as np
import pytest

from nucleo import proximidade as PX

_VIZ = list(product((-1, 0, 1), repeat=3))


def _grade(P, tol):
    cel = np.floor(P / tol).astype(np.int64)
    if cel.shape[1] < 3:
        cel = np.hstack([cel, np.zeros((len(cel), 3 - cel.shape[1]), np.int64)])
    g = defaultdict(list)
    for i, c in enumerate(map(tuple, cel.tolist())):
        g[c].append(i)
    return cel, g


def _viz(c, g):
    x, y, z = c
    for dx, dy, dz in _VIZ:
        yield from g.get((x + dx, y + dy, z + dz), ())


def pares_antes(P, tol):
    P = np.asarray(P, float)
    if len(P) < 2:
        return []
    P = P.reshape(len(P), -1)
    cel, g = _grade(P, tol)
    L = P.tolist()
    out = []
    for i, c in enumerate(map(tuple, cel.tolist())):
        out += [(i, j) for j in _viz(c, g) if j > i and math.dist(L[i], L[j]) <= tol]
    return sorted(out)


def perto_antes(nos, X, tol):
    nos, X = np.asarray(nos, float), np.asarray(X, float)
    out = np.zeros(len(X), bool)
    if not len(X) or not len(nos):
        return out
    nos, X = nos.reshape(len(nos), -1), X.reshape(len(X), -1)
    _, g = _grade(nos, tol)
    cx, _ = _grade(X, tol)
    N, LX = nos.tolist(), X.tolist()
    for k, c in enumerate(map(tuple, cx.tolist())):
        out[k] = any(math.dist(LX[k], N[j]) <= tol for j in _viz(c, g))
    return out


def _pontos(rng, n, tol, dim, escala=5000.0):
    P = np.round(rng.uniform(-escala, escala, (n, dim)), 0)
    m = n - n // 2
    P[n // 2:] = P[:m] + rng.uniform(-1.2 * tol, 1.2 * tol, (m, dim)) * (rng.random((m, 1)) < 0.7)
    return P


@pytest.mark.parametrize("n,tol,dim,escala", [(4000, 1e-3, 3, 5e3), (2000, 0.5, 3, 5e3), (1500, 2.0, 2, 5e3),
                                              (800, 1.0, 1, 5e3), (500, 1e-3, 3, 1e9), (60, 1e4, 3, 5e3),
                                              (2, 1.0, 3, 5e3), (1, 1.0, 3, 5e3)])
def test_igual_a_versao_de_antes(n, tol, dim, escala):
    rng = np.random.default_rng(n + dim)
    P = _pontos(rng, n, tol, dim, escala)
    assert PX.pares_proximos(P, tol) == pares_antes(P, tol)
    X = np.vstack([P[::3] + 0.5 * tol, P[1::4] - 0.99 * tol, P[::5] + 1.01 * tol])
    assert np.array_equal(PX.perto_de(P, X, tol), perto_antes(P, X, tol))
    assert np.array_equal(PX.perto_de(X, P, tol), perto_antes(X, P, tol))


def test_vazios_e_tolerancia():
    assert PX.pares_proximos(np.zeros((0, 3)), 1.0) == []
    assert PX.perto_de(np.zeros((0, 3)), np.ones((2, 3)), 1.0).tolist() == [False, False]
    with pytest.raises(ValueError):
        PX.pares_proximos(np.zeros((3, 3)), 0.0)


def test_tempo_folgado():
    rng = np.random.default_rng(1)
    P = _pontos(rng, 40000, 1e-3, 3)
    t0 = time.perf_counter()
    PX.pares_proximos(P, 1e-3)
    PX.perto_de(P, P[::2], 1e-3)
    assert time.perf_counter() - t0 < 20.0                # medido: ~0,2 s (antes ~0,45 s)
