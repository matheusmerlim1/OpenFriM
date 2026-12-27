"""Ordem dos nós guardada por padrão de termos (rodada 55 de tempo, 27/dez).

A 2ª ordem fatora K + KG(N) a cada iteração e em todas as combinações da mesma malha, sempre com o MESMO padrão
de termos (solver_rapido.soma_com_zeros soma KG nas posições de K) — só os valores mudam. A ordem de eliminação
de nucleo.ordem_nos depende só do padrão (a matriz dos grupos tem −1 em todo termo e a diagonal pela contagem),
assim como a matriz permutada A[p][:, p]: o padrão dela e de onde vem cada termo. Aqui, para um padrão já visto,
a permutação p e a origem de cada termo de A[p][:, p] (índices em A.data) são guardadas: a próxima matriz com o
mesmo padrão (indptr e indices IGUAIS, conferidos termo a termo — nada de hash) pula a ordem MMD do grafo dos nós
e as duas indexações do scipy; os valores saem por uma leitura indexada de A.data, os mesmos números (é só cópia),
e a fatoração recebe arrays idênticos aos de antes → resultado igual bit a bit.

Galpão sintético de 1 913 barras (64 mil GDL), uma iteração: ordem 22 ms + permutação 10 ms → ~5 ms.
Memória: até GUARDAR padrões de até MAX_TERMOS termos (indptr, indices e a origem de cada termo da permutada:
~16 bytes por termo; galpão de 1,2 milhão de termos ≈ 20 MB); o mais antigo sai. Seguro entre threads (trava)."""
from __future__ import annotations

import threading

import numpy as np

GUARDAR = 2
MAX_TERMOS = 4_000_000

_trava = threading.Lock()
_guardados: list = []            # [(n, nnz, indptr, indices, p, indptr_p, indices_p, origem)], o último usado no fim


def _achar(A):
    for k, g in enumerate(_guardados):
        if g[0] == A.shape[0] and g[1] == A.nnz and np.array_equal(g[2], A.indptr) and \
                np.array_equal(g[3], A.indices):
            if k != len(_guardados) - 1:
                _guardados.append(_guardados.pop(k))
            return g
    return None


def _modelo_permutado(A, p: np.ndarray):
    """(indptr, indices, origem) de A[p][:, p].tocsc(), origem = índice em A.data de cada termo; None se a
    indexação do scipy somou ou perdeu termos (repetidos) — aí não há como reproduzir só copiando."""
    from scipy.sparse import csc_matrix
    n = A.nnz
    marca = csc_matrix((np.arange(1, n + 1, dtype=np.float64), A.indices, A.indptr), shape=A.shape)
    T = marca[p][:, p].tocsc()
    if T.nnz != n:
        return None
    origem = T.data.astype(np.int64) - 1
    if not np.array_equal(T.data, origem + 1.0) or origem.min(initial=0) < 0 or \
            np.unique(origem).size != n:
        return None
    return T.indptr.copy(), T.indices.copy(), origem


def permutada(A, ordem):
    """(p, A[p][:, p] em CSC) — a mesma matriz (arrays iguais) da indexação do scipy; p = ordem(A) (None: None,
    None). Padrão já visto: sem a ordem nem a indexação."""
    from scipy.sparse import csc_matrix
    guardavel = GUARDAR > 0 and A.format == "csc" and 0 < A.nnz <= MAX_TERMOS
    if guardavel:
        with _trava:
            g = _achar(A)
        if g is not None:
            p, ip, ix, origem = g[4], g[5], g[6], g[7]
            return p, csc_matrix((A.data[origem], ix.copy(), ip.copy()), shape=A.shape)
    p = ordem(A)
    if p is None:
        return None, None
    Ap = A[p][:, p].tocsc()
    if guardavel:
        m = _modelo_permutado(A, p)
        if m is not None and np.array_equal(m[0], Ap.indptr) and np.array_equal(m[1], Ap.indices):
            with _trava:
                if _achar(A) is None:
                    _guardados.append((A.shape[0], A.nnz, A.indptr.copy(), A.indices.copy(), p, *m))
                    while len(_guardados) > GUARDAR:
                        _guardados.pop(0)
    return p, Ap


def limpar() -> None:
    """Esquece os padrões guardados (testes, memória)."""
    with _trava:
        _guardados.clear()
