"""Molde de uma operação do scipy sobre uma matriz esparsa, guardado por padrão de termos (rodada 55 de tempo).

Indexar (A[p][:, p], K[livre][:, livre]) uma matriz CSR/CSC canônica só escolhe e reordena termos: o padrão do
resultado e de onde vem cada termo dependem só do padrão de A (indptr, indices), não dos valores. O molde guarda,
para um padrão, o indptr/indices do resultado e a origem (índice em A.data) de cada termo; a próxima matriz com o
MESMO padrão (conferido termo a termo, nada de hash) sai de uma leitura indexada de A.data — os mesmos números da
operação do scipy (é só cópia), arrays iguais bit a bit. Usado pela 2ª ordem, que refatora K + KG com o mesmo padrão
a cada iteração e em cada combinação da mesma malha (nucleo.ordem_nos_cache, submatriz abaixo). Só se GUARDA dentro
de `guardando()` (a thread da 2ª ordem): a 1ª ordem e a flambagem fatoram cada matriz uma vez — não pagam a
operação extra nem a memória do molde; procurar vale sempre (lista vazia: nada)."""
from __future__ import annotations

import threading
from contextlib import contextmanager

import numpy as np


_local = threading.local()


@contextmanager
def guardando():
    """Nesta thread, as operações com molde guardam o molde das matrizes novas (2ª ordem: o mesmo padrão volta)."""
    antes = getattr(_local, "ativo", False)
    _local.ativo = True
    try:
        yield
    finally:
        _local.ativo = antes


def ativo() -> bool:
    return getattr(_local, "ativo", False)


def molde(A, operacao):
    """(indptr, indices, origem, forma, classe) de operacao(A) — origem = índice em A.data de cada termo do
    resultado; None se A não é canônica ou a operação somou/perdeu a origem de algum termo (aí não há como
    reproduzir só copiando)."""
    if not A.has_canonical_format:
        return None
    n = A.nnz
    marca = A.__class__((np.arange(1, n + 1, dtype=np.float64), A.indices, A.indptr), shape=A.shape)
    T = operacao(marca)
    origem = T.data.astype(np.int64) - 1
    if T.nnz > n or not np.array_equal(T.data, origem + 1.0) or origem.min(initial=0) < 0 or \
            origem.max(initial=-1) >= n:
        return None
    visto = np.zeros(n, bool)                # r60: todos distintos sem np.unique (o de hash do numpy 2: 1,6 s
    visto[origem] = True                     # em 5 milhões de termos; isto ~10 ms)
    if int(np.count_nonzero(visto)) != T.nnz:
        return None
    if n < 2 ** 31:                          # r60: metade da memória do molde (os mesmos índices)
        origem = origem.astype(np.int32)
    return T.indptr.copy(), T.indices.copy(), origem, T.shape, T.__class__


class Moldes:
    """Até `guardar` moldes (o mais antigo sai), de matrizes com até `max_termos` termos; seguro entre threads.
    `extra` = o que mais a operação lê (bytes: ex. os GDL livres), parte da chave."""

    def __init__(self, guardar: int = 2, max_termos: int = 4_000_000):
        self.guardar, self.max_termos = guardar, max_termos
        self.itens: list = []      # [(forma, nnz, indptr, indices, extra, valor)], o último usado no fim
        self._trava = threading.Lock()

    def guardavel(self, A) -> bool:
        if not (self.guardar > 0 and A.format in ("csr", "csc") and 0 < A.nnz):
            return False
        return A.nnz <= self.max_termos or A.nnz <= _termos_memoria()

    def achar(self, A, extra: bytes = b""):
        with self._trava:
            for k, g in enumerate(self.itens):
                if g[0] == A.shape and g[1] == A.nnz and g[4] == extra and np.array_equal(g[2], A.indptr) and \
                        np.array_equal(g[3], A.indices):
                    if k != len(self.itens) - 1:
                        self.itens.append(self.itens.pop(k))
                    return g[5]
        return None

    def por(self, A, extra: bytes, valor) -> None:
        with self._trava:
            if any(g[0] == A.shape and g[1] == A.nnz and g[4] == extra and np.array_equal(g[2], A.indptr)
                   and np.array_equal(g[3], A.indices) for g in self.itens):
                return
            self.itens.append((A.shape, A.nnz, A.indptr.copy(), A.indices.copy(), extra, valor))
            while len(self.itens) > self.guardar:
                self.itens.pop(0)

    def limpar(self) -> None:
        with self._trava:
            self.itens.clear()


BYTES_TERMO = 24             # por termo guardado: índices do padrão (4) + os do resultado (4) + origem (4), × 2 padrões
FRACAO_ORCAMENTO = 0.1       # r60: acima de max_termos, guarda se os moldes cabem em 10 % do orçamento de memória


def _termos_memoria() -> float:
    """Termos que cabem em FRACAO_ORCAMENTO do orçamento de memória (paralelo.orcamento_mb: 1/6 da RAM livre) —
    r60: o andaime de 11 mil barras (253 mil GDL, 5,1 milhões de termos) ficava sem molde pelo teto fixo de 4 milhões
    e pagava a ordem e as indexações (~0,4 s) em cada iteração da 2ª ordem."""
    from . import paralelo as PA
    try:
        return PA.orcamento_mb() * 2 ** 20 * FRACAO_ORCAMENTO / BYTES_TERMO
    except Exception:  # noqa: BLE001 — sem a medida: só o teto fixo
        return 0.0


def aplicar(A, m):
    """A matriz do molde m com os valores de A (cópias dos índices: quem recebe pode mudar a matriz no lugar, ex.
    eliminate_zeros)."""
    indptr, indices, origem, forma, classe = m
    return classe((A.data[origem], indices.copy(), indptr.copy()), shape=forma)


_sub = Moldes()


def submatriz(K, livre):
    """K[livre][:, livre].tocsc() — os mesmos arrays; padrão de K e livre já vistos: pelo molde (2ª ordem)."""
    def op(M):
        return M[livre][:, livre].tocsc()
    if not _sub.guardavel(K) or (not _sub.itens and not ativo()):
        return op(K)
    extra = np.packbits(livre).tobytes() + len(livre).to_bytes(8, "little")
    m = _sub.achar(K, extra)
    if m is not None:
        return aplicar(K, m)
    A = op(K)
    if ativo():
        m = molde(K, op)
        if m is not None and m[0].tobytes() == A.indptr.tobytes() and m[1].tobytes() == A.indices.tobytes():
            _sub.por(K, extra, m)
    return A


def limpar() -> None:
    """Esquece os moldes de submatriz (testes, memória; nucleo.solver_lote.limpar)."""
    _sub.limpar()
