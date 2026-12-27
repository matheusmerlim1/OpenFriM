"""Ordem de eliminação da LU simétrica calculada no grafo dos nós (rodada 32 de tempo, 25/dez).

O SuperLU reserva memória para L e U em proporção ao nº de termos da matriz que recebe (~20 vezes), não ao que a
fatoração vai precisar. Desde as rodadas 30/31 a rigidez guarda os zeros explícitos dos blocos 12×12 das barras
(a ordem MMD de A + Aᵀ sai muito melhor com eles: menos preenchimento, fatoração ~2× mais rápida), o que triplica
os termos e a memória reservada (andaime de 143 mil GDL: 600 → 1 560 MB numa fatoração).

Aqui a ordem MMD é feita numa matriz pequena, um termo por par de nós (as colunas com o mesmo padrão de termos —
os GDL livres de um nó — viram um nó só), os GDL são postos nessa ordem e a matriz SEM os zeros explícitos é
fatorada na ordem natural: o mesmo preenchimento (ou quase) da ordem com os zeros e a reserva de memória da matriz
sem eles (1 560 → 780 MB, mesmo tempo). Resultado igual a menos do arredondamento da outra ordem de eliminação."""
from __future__ import annotations

import numpy as np

MIN_GDL = 2000              # abaixo disso: a fatoração de antes (MMD direto na matriz; a memória não pesa)


def grupos(A) -> np.ndarray:
    """Grupo (supernó) de cada coluna de A (CSC): colunas com o mesmo padrão de termos, contando os zeros
    explícitos. Dois somatórios dos índices e a contagem identificam o padrão (uma colisão só
    piora a ordem de eliminação, nunca o resultado)."""
    ip = A.indptr
    cont = np.diff(ip)
    idx = A.indices.astype(np.uint64)
    cheias = cont > 0
    s1 = np.zeros(A.shape[1], np.uint64)
    s2 = np.zeros(A.shape[1], np.uint64)
    if idx.size:
        ini = ip[:-1][cheias]
        s1[cheias] = np.add.reduceat(idx, ini)
        s2[cheias] = np.add.reduceat(idx * idx + np.uint64(7) * idx, ini)
    chave = cont.astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15) + s1 * np.uint64(0xBF58476D1CE4E5B9) + s2
    _, g = np.unique(chave, return_inverse=True)                # uma chave por padrão (soma com estouro: hash)
    return g.ravel()


def ordem(A, splu, nos=None) -> np.ndarray | None:
    """Permutação p (A[p][:, p] fatorada na ordem natural) pela ordem MMD do grafo dos grupos; None se a matriz é
    pequena ou não há grupos (cada coluna com padrão próprio: nada a ganhar). nos = nó de cada coluna (casca-3): se
    os padrões não agrupam (cascas: translação, giro e giro normal com padrões diferentes), os grupos são os nós."""
    from scipy.sparse import coo_matrix, diags
    n = A.shape[0]
    if n < MIN_GDL:
        return None
    g = grupos(A)
    ng = int(g.max()) + 1 if n else 0
    if ng > n // 2 and nos is not None and len(nos) == n:
        g = np.unique(np.asarray(nos), return_inverse=True)[1].ravel()
        ng = int(g.max()) + 1 if n else 0
    if ng > n // 2:
        return None
    rep = np.empty(ng, np.int64)
    rep[g] = np.arange(n)                                     # uma coluna de cada grupo (o padrão é o mesmo)
    c = A[:, rep].tocoo()
    C = coo_matrix((np.full(c.nnz, -1.0), (g[c.row], c.col)), shape=(ng, ng)).tocsr()
    C.data[:] = -1.0                                          # soma dos repetidos → só o padrão
    C = (C + diags(np.asarray(abs(C).sum(axis=1)).ravel() * 2.0 + 1.0)).tocsc()     # diagonal dominante
    try:
        lc = splu(C, permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0, options={"SymmetricMode": True})
    except RuntimeError:
        return None
    pos = np.empty(ng, np.int64)
    pos[np.argsort(np.asarray(lc.perm_c))] = np.arange(ng)   # posição de cada grupo na ordem de eliminação
    return np.lexsort((np.arange(n), pos[g]))


class LUPermutada:
    """A LU de A[p][:, p] com a interface da de A: solve(b) devolve A⁻¹·b; L, U, perm_r, perm_c, nnz são os da
    fatoração permutada (a inércia — pivôs negativos — é a mesma: permutação simétrica)."""
    __slots__ = ("_lu", "_p")

    def __init__(self, lu, p: np.ndarray):
        self._lu, self._p = lu, p

    def solve(self, b, *a, **kw):
        b = np.asarray(b)
        y = self._lu.solve(b[self._p], *a, **kw)
        x = np.empty_like(y)
        x[self._p] = y
        return x

    def __getattr__(self, nome):
        return getattr(self._lu, nome)


def fatorar(A, splu, nos=None):
    """LU simétrica de A pela ordem dos nós (LUPermutada); None se ordem() não se aplica (quem chama faz a de
    antes). RuntimeError do SuperLU (singular) sobe. nos: o de ordem(). r55: sem nos, ordem e A[p][:, p] guardadas
    por padrão de termos (nucleo.ordem_nos_cache: iterações da 2ª ordem e combinações da mesma malha)."""
    if nos is None:
        from .ordem_nos_cache import permutada
        p, Ap = permutada(A, lambda M: ordem(M, splu))
    else:                                               # casca-3: grupos pelos nós, sem o cache por padrão
        p = ordem(A, splu, nos)
        Ap = None if p is None else A[p][:, p].tocsc()
    if p is None:
        return None
    Ap.eliminate_zeros()
    lu = splu(Ap, permc_spec="NATURAL", diag_pivot_thresh=0.0, options={"SymmetricMode": True})
    return LUPermutada(lu, p)
