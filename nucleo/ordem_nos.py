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
    s1 = np.zeros(A.shape[1], np.uint64)
    s2 = np.zeros(A.shape[1], np.uint64)
    for c0, c1 in _faixas(ip):          # tempo-57: por faixas de colunas (somas inteiras: as mesmas, sem os
        cheias = c0 + np.flatnonzero(cont[c0:c1] > 0)       # 4 vetores de 8 bytes por termo — ~1,9 GB no galpão)
        if not cheias.size:
            continue
        idx = A.indices[ip[c0]:ip[c1]].astype(np.uint64)
        ini = ip[cheias] - ip[c0]
        s1[cheias] = np.add.reduceat(idx, ini)
        idx2 = idx * idx
        idx *= np.uint64(7)
        idx2 += idx
        s2[cheias] = np.add.reduceat(idx2, ini)
    chave = cont.astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15) + s1 * np.uint64(0xBF58476D1CE4E5B9) + s2
    _, g = np.unique(chave, return_inverse=True)                # uma chave por padrão (soma com estouro: hash)
    return g.ravel()


FAIXA = 4_000_000            # termos por faixa em grupos() (~100 MB de transitórios)


def _faixas(ip):
    """(c0, c1): faixas de colunas com ~FAIXA termos cada (ip = indptr)."""
    n = len(ip) - 1
    c0 = 0
    while c0 < n:
        c1 = int(np.searchsorted(ip, ip[c0] + FAIXA, side="right")) - 1
        c1 = min(n, max(c1, c0 + 1))
        yield c0, c1
        c0 = c1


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
    pelos_nos = False
    if ng > n // 2 and nos is not None and len(nos) == n:
        g = np.unique(np.asarray(nos), return_inverse=True)[1].ravel()
        ng = int(g.max()) + 1 if n else 0
        pelos_nos = True
    if ng > n // 2:
        return None
    if pelos_nos:       # tempo r66: os GDL de um nó têm padrões DIFERENTES — o grafo é a união de todas as colunas
        c = A.tocoo()   # (com uma coluna por nó, a de um GDL só com a diagonal deixava o nó sem vizinhos e a MMD
        C = coo_matrix((np.full(c.nnz, -1.0), (g[c.row], g[c.col])), shape=(ng, ng)).tocsr()    # sem rumo:
        del c           # chapa com furo, malha uniforme de 15 mm, 40 mil GDL: 66 s → <1 s a fatoração)
    else:
        rep = np.empty(ng, np.int64)
        rep[g] = np.arange(n)                                 # uma coluna de cada grupo (o padrão é o mesmo)
        c = A[:, rep].tocoo()
        C = coo_matrix((np.full(c.nnz, -1.0), (g[c.row], c.col)), shape=(ng, ng)).tocsr()
    C.data[:] = -1.0                                          # soma dos repetidos → só o padrão
    C = (C + diags(np.asarray(abs(C).sum(axis=1)).ravel() * 2.0 + 1.0)).tocsc()     # diagonal dominante
    perm = perm_mmd(C)
    if perm is None:
        return None
    pos = np.empty(ng, np.int64)
    pos[np.argsort(perm)] = np.arange(ng)                    # posição de cada grupo na ordem de eliminação
    return np.lexsort((np.arange(n), pos[g]))


def perm_mmd(C) -> np.ndarray | None:
    """perm_c da LU simétrica de C (SuperLU, ordem MMD de C + Cᵀ, pós-ordem da árvore de eliminação) SEM a
    fatoração: tempo-57 — a LU de C só dava a ordem e o SuperLU reservava ~20 vezes os termos de C (galpão em cascas
    de 270 mil nós: +1,8 GB transitórios). A ILU com tudo descartado calcula a mesma perm_c (get_perm_c e sp_preorder
    são os mesmos, antes da fatoração) com a reserva de 1 vez os termos. None se o SuperLU recusa C."""
    from scipy.sparse.linalg import spilu
    try:
        lc = spilu(C, drop_tol=1e300, fill_factor=1, permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0,
                   options={"SymmetricMode": True})
    except RuntimeError:
        return None
    return np.asarray(lc.perm_c)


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


class Caixa:
    """A matriz livre entregue à fatoração para ser SOLTA (tempo-57): com a ordem dos nós, assim que A[p][:, p]
    existe a A original sai da memória — no galpão em cascas eram K, A e A[p][:, p] vivas (~1 GB cada) durante a
    reserva do SuperLU. Quem cria a caixa não guarda outra referência a A. refazer() = a mesma A (a volta à LU
    antiga a pede de novo). esperar(t): thread que lê A (o hash da chave) — soltar() espera por ela."""
    __slots__ = ("A", "shape", "refazer", "_antes")

    def __init__(self, A, refazer):
        self.A, self.shape, self.refazer, self._antes = A, A.shape, refazer, []

    def esperar(self, t) -> None:
        self._antes.append(t)

    def soltar(self) -> None:
        for t in self._antes:
            t.join()
        self._antes.clear()
        self.A = None

    def matriz(self):
        return self.A if self.A is not None else self.refazer()


def matriz(X):
    """A matriz de X (Caixa ou a própria matriz) — a A guardada ou refeita."""
    return X.matriz() if isinstance(X, Caixa) else X


def fatorar(A, splu, nos=None):
    """LU simétrica de A pela ordem dos nós (LUPermutada); None se ordem() não se aplica (quem chama faz a de
    antes). RuntimeError do SuperLU (singular) sobe. nos: o de ordem(). r55: sem nos, ordem e A[p][:, p] guardadas
    por padrão de termos (nucleo.ordem_nos_cache: iterações da 2ª ordem e combinações da mesma malha). A pode
    ser uma Caixa (com nos): solta depois da permutada."""
    if nos is None:
        A = matriz(A)
        from .ordem_nos_cache import permutada
        p, Ap = permutada(A, lambda M: ordem(M, splu))
    else:                                               # casca-3: grupos pelos nós, sem o cache por padrão
        M = A.A if isinstance(A, Caixa) else A
        p = ordem(M, splu, nos)
        Ap = None if p is None else M[p][:, p].tocsc()
        del M
        if Ap is not None and isinstance(A, Caixa):
            A.soltar()                                  # tempo-57: A sai antes da LU (a reserva do SuperLU)
    if p is None:
        return None
    Ap.eliminate_zeros()
    lu = splu(Ap, permc_spec="NATURAL", diag_pivot_thresh=0.0, options={"SymmetricMode": True})
    return LUPermutada(lu, p)
