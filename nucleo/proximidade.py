"""Busca de pontos próximos (tolerância pequena) sem carregar o SciPy.

`scipy.spatial` (cKDTree) puxa o SciPy inteiro (~45 MB de DLL: scipy, sparse, OpenBLAS) — na abertura do programa
pela rede isso custava segundos só para juntar os pontos coincidentes do esboço (Sistema, 18/dez). Aqui é uma grade
de células do tamanho da tolerância: pontos a até `tol` um do outro estão na mesma célula ou numa vizinha (27), e
só esses pares são medidos. O resultado é o mesmo da cKDTree: distância euclidiana `<= tol`.
"""
from __future__ import annotations

import math
from collections import defaultdict
from itertools import product

import numpy as np

_VIZINHAS = list(product((-1, 0, 1), repeat=3))


def _grade(P, tol: float) -> tuple[np.ndarray, dict]:
    """Célula (inteiros) de cada ponto e {célula: [índices]}."""
    cel = np.floor(P / tol).astype(np.int64)
    if cel.shape[1] < 3:                                      # pontos 2D: 3ª coordenada 0
        cel = np.hstack([cel, np.zeros((len(cel), 3 - cel.shape[1]), np.int64)])
    grupos = defaultdict(list)
    for i, c in enumerate(map(tuple, cel.tolist())):
        grupos[c].append(i)
    return cel, grupos


def _vizinhos(c, grupos):
    x, y, z = c
    for dx, dy, dz in _VIZINHAS:
        yield from grupos.get((x + dx, y + dy, z + dz), ())


def pares_proximos(P, tol: float) -> list[tuple[int, int]]:
    """Pares (i, j), i < j, com |P[i] − P[j]| <= tol (= cKDTree(P).query_pairs(tol)), em ordem crescente."""
    P = np.asarray(P, float)
    if len(P) < 2:
        return []
    P = P.reshape(len(P), -1)
    if tol <= 0:
        raise ValueError("tolerância tem de ser positiva")
    cel, grupos = _grade(P, tol)
    L = P.tolist()
    pares = []
    for i, c in enumerate(map(tuple, cel.tolist())):
        pi = L[i]
        pares += [(i, j) for j in _vizinhos(c, grupos) if j > i and math.dist(pi, L[j]) <= tol]
    return sorted(pares)


def perto_de(nos, X, tol: float) -> np.ndarray:
    """Máscara: o ponto X[k] está a até `tol` de algum ponto de `nos` (= cKDTree(nos).query(X)[0] <= tol)."""
    nos, X = np.asarray(nos, float), np.asarray(X, float)
    out = np.zeros(len(X), bool)
    if not len(X) or not len(nos):
        return out
    nos, X = nos.reshape(len(nos), -1), X.reshape(len(X), -1)
    if tol <= 0:
        raise ValueError("tolerância tem de ser positiva")
    _, grupos = _grade(nos, tol)
    celx, _ = _grade(X, tol)
    N, LX = nos.tolist(), X.tolist()
    for k, c in enumerate(map(tuple, celx.tolist())):
        out[k] = any(math.dist(LX[k], N[j]) <= tol for j in _vizinhos(c, grupos))
    return out
