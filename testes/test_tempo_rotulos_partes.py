"""Parte de cada nó da malha (nucleo.flambagem_partes.rotulos_nos) em numpy (rodada 27 de tempo): o MESMO vetor do
laço de antes (copiado abaixo) — partes na ordem dos elementos, nó sem elemento = −1, cascas, vínculos."""
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.sparse import coo_matrix

from nucleo import flambagem_partes as FP


def _antigo(mod, K):
    from scipy.sparse.csgraph import connected_components
    n = len(mod.nos)
    C = coo_matrix(K)
    a, b = C.row[C.data != 0] // 6, C.col[C.data != 0] // 6
    pares = [(int(r) - 1, int(v) - 1) for r, v, *_ in (getattr(mod, "vinculos", None) or [])]
    for nos, *_ in getattr(mod, "restricoes_lin", None) or []:
        nos = [int(x) - 1 for x in nos]
        pares += [(nos[0], x) for x in nos[1:]]
    pares += [(int(c["nos"][0]) - 1, int(x) - 1) for c in getattr(mod, "cascas", None) or [] for x in c["nos"][1:]]
    if pares:
        p = np.asarray(pares, np.int64)
        a, b = np.concatenate([a, p[:, 0]]), np.concatenate([b, p[:, 1]])
    G = coo_matrix((np.ones(len(a)), (a, b)), shape=(n, n))
    _, lab = connected_components(G, directed=False)
    out = np.full(n, -1, np.int64)
    num: dict = {}
    for br in mod.barras:
        for no in (br.ni, br.nj):
            num.setdefault(int(lab[no - 1]), len(num))
    for c in getattr(mod, "cascas", None) or []:
        for no in c["nos"]:
            num.setdefault(int(lab[int(no) - 1]), len(num))
    for k in range(n):
        out[k] = num.get(int(lab[k]), -1)
    return out


def _mod(n, barras, vinculos=(), cascas=(), restr=()):
    m = SimpleNamespace(nos=[None] * n, barras=[SimpleNamespace(ni=i, nj=j) for i, j in barras],
                        vinculos=list(vinculos), cascas=[{"nos": c} for c in cascas], restricoes_lin=list(restr))
    rows, cols = [], []
    for i, j in barras:
        for a in (i, j):
            for b in (i, j):
                rows.append(6 * (a - 1))
                cols.append(6 * (b - 1))
    K = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(6 * n, 6 * n)).tocsr()
    return m, K


@pytest.mark.parametrize("seed", range(8))
def test_rotulos_iguais_ao_laco_antigo(seed):
    rng = np.random.default_rng(seed)
    n = int(rng.integers(5, 60))
    nb = int(rng.integers(0, n))
    barras = [tuple(int(x) for x in rng.integers(1, n + 1, 2)) for _ in range(nb)]
    vinc = [(int(rng.integers(1, n + 1)), int(rng.integers(1, n + 1))) for _ in range(int(rng.integers(0, 3)))]
    cascas = [[int(x) for x in rng.integers(1, n + 1, 4)] for _ in range(int(rng.integers(0, 3)))]
    restr = [([int(x) for x in rng.integers(1, n + 1, 3)], None)] if seed % 2 else []
    mod, K = _mod(n, barras, vinc, cascas, restr)
    novo, velho = FP.rotulos_nos(mod, K), _antigo(mod, K)
    assert novo.dtype == velho.dtype and np.array_equal(novo, velho)


def test_rotulos_modelo_vazio_e_sem_barras():
    for n in (0, 4):
        mod, K = _mod(n, [])
        assert np.array_equal(FP.rotulos_nos(mod, K), _antigo(mod, K))
