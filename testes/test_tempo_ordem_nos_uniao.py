"""Tempo r66 (achado do casca-4): chapa com furo em membrana, malha UNIFORME de 10 mm — o SuperLU levava mais de
15 min para fatorar (graduada, 9 s). Com os GDL agrupados pelos NÓS (ordem_nos.ordem, quando os padrões não
agrupam), o grafo da MMD saía de UMA coluna de cada nó; nas cascas de membrana a última coluna do nó (GDL sem
rigidez cruzada, só a diagonal) deixava o nó sem vizinhos e a ordem de eliminação ficava ao acaso: preenchimento
enorme. Agora o grafo é a união das colunas do nó. Chapa 1 500 × 500 com furo Ø 100 (test_casca4_controle._furo),
malha uniforme 15 mm (40 mil GDL): 66 s → 0,85 s; 10 mm (89 mil GDL): > 15 min → 2 s."""
import numpy as np
from scipy.sparse import coo_matrix, diags, identity, kron

from nucleo import ordem_nos as ON
from nucleo.superlu_dono import splu


def _membrana(nx: int, ny: int):
    """Grade nx × ny de nós com 3 GDL: ux, uy acoplados aos vizinhos (laplaciano 2D) e um 3º GDL só com a
    diagonal (como o giro normal sem rigidez cruzada) — o 3º é a ÚLTIMA coluna de cada nó. Padrões diferentes
    por GDL (bordas, cantos) fazem os grupos por padrão passarem de n/2: ordem() agrupa pelos nós."""
    def lap(k):
        return diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(k, k))
    L = (kron(identity(ny), lap(nx)) + kron(lap(ny), identity(nx))).tocoo()
    nn = nx * ny
    r, c, v = [], [], []
    for a in (0, 1):
        for b in (0, 1):
            r.append(3 * L.row + a)
            c.append(3 * L.col + b)
            v.append(L.data * (1.0 if a == b else 0.3) + (1e-3 * (L.row % 7) if a != b else 0.0))
    d = np.arange(nn)
    r.append(3 * d + 2)
    c.append(3 * d + 2)
    v.append(np.full(nn, 5.0))
    A = coo_matrix((np.concatenate(v), (np.concatenate(r), np.concatenate(c))), shape=(3 * nn, 3 * nn)).tocsc()
    A = (A + A.T) * 0.5 + diags(np.full(3 * nn, 4.0))
    return A.tocsc(), np.repeat(d, 3)


def test_grafo_dos_nos_pela_uniao_das_colunas():
    A, nos = _membrana(60, 40)                         # 7 200 GDL
    assert A.shape[0] >= ON.MIN_GDL
    g = ON.grupos(A)
    assert int(g.max()) + 1 > A.shape[0] // 2          # padrões não agrupam: vai pelos nós
    lu = ON.fatorar(A, splu, nos)
    assert lu is not None
    ref = splu(A, permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0, options={"SymmetricMode": True})
    assert lu.nnz <= 2.0 * ref.nnz, (lu.nnz, ref.nnz)  # antes: ordem sem rumo, várias vezes o preenchimento
    b = np.random.default_rng(66).normal(size=A.shape[0])
    assert np.allclose(lu.solve(b), ref.solve(b), rtol=1e-9, atol=1e-12)
