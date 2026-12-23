"""Busca de pontos próximos (tolerância pequena) sem carregar o SciPy.

`scipy.spatial` (cKDTree) puxa o SciPy inteiro (~45 MB de DLL: scipy, sparse, OpenBLAS) — na abertura do programa
pela rede isso custava segundos só para juntar os pontos coincidentes do esboço (Sistema, 18/dez). Aqui é uma grade
de células do tamanho da tolerância: pontos a até `tol` um do outro estão na mesma célula ou numa vizinha (27), e
só esses pares são medidos. O resultado é o mesmo da cKDTree: distância euclidiana `<= tol`.

Rodada 6 de tempo (23/dez): os candidatos (mesma célula ou vizinha) saem em lote — células ordenadas e
`searchsorted` por vizinha, em vez de 27 consultas a um dict por ponto (35 mil pontos no esboço do andaime de 17 mil
barras: ~0,3 s por estado do esboço) — e a decisão continua no `math.dist` de cada candidato, a mesma conta de antes.
"""
from __future__ import annotations

import math
from itertools import product

import numpy as np

_VIZINHAS = np.array(list(product((-1, 0, 1), repeat=3)), np.int64)


def _celulas(P, tol: float) -> np.ndarray:
    """Célula (inteiros, 3 colunas) de cada ponto."""
    cel = np.floor(P / tol).astype(np.int64)
    if cel.shape[1] < 3:                                      # pontos 2D: 3ª coordenada 0
        cel = np.hstack([cel, np.zeros((len(cel), 3 - cel.shape[1]), np.int64)])
    return np.ascontiguousarray(cel[:, :3])


def _candidatos(cel_a: np.ndarray, cel_b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(ia, jb): todos os pares ponto de A × ponto de B na mesma célula ou numa das 26 vizinhas (cada par uma vez:
    a célula de B é uma só). Cada eixo vira a posição do valor entre os valores de B (np.unique) e a célula, um
    inteiro só — sem estouro: < (nº de pontos de B)³."""
    U = [np.unique(cel_b[:, k]) for k in range(3)]
    n = [len(u) for u in U]
    escala = (n[1] * n[2], n[2], 1)
    kb = sum(np.searchsorted(U[k], cel_b[:, k]) * escala[k] for k in range(3))
    ordem = np.argsort(kb, kind="stable")
    kb_ord = kb[ordem]
    pos = {}                                                  # (eixo, desvio) → (posição em U, existe)
    for k in range(3):
        for d in (-1, 0, 1):
            v = cel_a[:, k] + d
            r = np.minimum(np.searchsorted(U[k], v), n[k] - 1)
            pos[k, d] = (r, U[k][r] == v)
    IA, JB = [], []
    for d in _VIZINHAS.tolist():
        (r0, o0), (r1, o1), (r2, o2) = pos[0, d[0]], pos[1, d[1]], pos[2, d[2]]
        ok = np.flatnonzero(o0 & o1 & o2)
        if not len(ok):
            continue
        q = r0[ok] * escala[0] + r1[ok] * escala[1] + r2[ok]
        ini = np.searchsorted(kb_ord, q, "left")
        nt = np.searchsorted(kb_ord, q, "right") - ini
        tem = np.flatnonzero(nt)
        if not len(tem):
            continue
        nt = nt[tem]
        ia = np.repeat(ok[tem], nt)
        off = np.arange(len(ia)) - np.repeat(np.cumsum(nt) - nt, nt)
        IA.append(ia)
        JB.append(ordem[np.repeat(ini[tem], nt) + off])
    if not IA:
        return np.zeros(0, np.int64), np.zeros(0, np.int64)
    return np.concatenate(IA), np.concatenate(JB)


def pares_proximos(P, tol: float) -> list[tuple[int, int]]:
    """Pares (i, j), i < j, com |P[i] − P[j]| <= tol (= cKDTree(P).query_pairs(tol)), em ordem crescente."""
    P = np.asarray(P, float)
    if len(P) < 2:
        return []
    P = P.reshape(len(P), -1)
    if tol <= 0:
        raise ValueError("tolerância tem de ser positiva")
    cel = _celulas(P, tol)
    i, j = _candidatos(cel, cel)
    sel = j > i
    L = P.tolist()
    return sorted((a, b) for a, b in zip(i[sel].tolist(), j[sel].tolist()) if math.dist(L[a], L[b]) <= tol)


def perto_de(nos, X, tol: float) -> np.ndarray:
    """Máscara: o ponto X[k] está a até `tol` de algum ponto de `nos` (= cKDTree(nos).query(X)[0] <= tol)."""
    nos, X = np.asarray(nos, float), np.asarray(X, float)
    out = np.zeros(len(X), bool)
    if not len(X) or not len(nos):
        return out
    nos, X = nos.reshape(len(nos), -1), X.reshape(len(X), -1)
    if tol <= 0:
        raise ValueError("tolerância tem de ser positiva")
    k, j = _candidatos(_celulas(X, tol), _celulas(nos, tol))
    N, LX = nos.tolist(), X.tolist()
    for a, b in zip(k.tolist(), j.tolist()):
        if not out[a] and math.dist(LX[a], N[b]) <= tol:
            out[a] = True
    return out
