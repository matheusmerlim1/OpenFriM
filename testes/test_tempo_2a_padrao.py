"""Rodada 30 de tempo — 2ª ordem do solver interno com K + KG no padrão completo dos blocos das barras
(solver_rapido.soma_com_zeros): o K + KG do scipy tirava os zeros explícitos dos blocos 12×12 e a ordem MMD da LU
simétrica achava uma ordem pior (andaime de 213 mil GDL: 21 → 12 milhões de termos na LU, 1,7 → 0,7 s por
iteração; 18 mil barras, 4 combinações: ~99 → ~45 s). Mesmos valores na matriz; resultado igual ao de antes a menos
do arredondamento da outra ordem de eliminação (~1e-12 do maior valor) e ao da montagem densa (1e-9)."""
import numpy as np
import scipy.sparse as sp

from nucleo import solver as S
from nucleo import solver_lote as SL
from nucleo import solver_rapido as SR
from nucleo.sap.mastan import montar_mastan
from testes import modelos_grandes as MG


def _dif(a, b) -> float:
    out = 0.0
    for x, y in ((a.desloc, b.desloc), (a.reacoes, b.reacoes), (a.esforcos, b.esforcos)):
        out = max(out, float(np.abs(x - y).max() / max(np.abs(y).max(), 1e-30)))
    return out


def test_soma_mesmos_valores_com_zeros():
    K = sp.random(30, 30, density=0.2, random_state=1, format="csr")
    K.data[::3] = 0.0                                     # zeros explícitos guardados
    i, j = K.nonzero()
    G = sp.random(30, 30, density=0.2, random_state=2, format="csr")
    G = G + sp.csr_matrix((-K[i[:5], j[:5]].A1, (i[:5], j[:5])), shape=K.shape)   # somas que dão zero exato
    T = SR.soma_com_zeros(K, G)
    ref = (K + G).tocsr()
    assert np.array_equal(T.toarray(), ref.toarray())
    assert T.nnz > ref.nnz and T.nnz >= K.nnz           # o padrão de K fica (zeros inclusive)
    G2 = sp.csr_matrix((np.arange(1.0, 6.0), (i[5:10], j[5:10])), shape=K.shape)   # padrão dentro do de K
    guardado = {}
    for _ in range(2):                                   # a 2ª vez usa as posições guardadas
        T2 = SR.soma_com_zeros(K, G2, guardado)
        assert np.array_equal(T2.toarray(), (K + G2).toarray()) and T2.nnz == K.nnz
        assert np.array_equal(T2.indices, K.indices) and "soma" in guardado
    kc = K.tocoo()
    padrao = set(zip(*[a.tolist() for a in T.tocoo().coords]))
    assert set(zip(kc.row.tolist(), kc.col.tolist())) <= padrao


def test_2a_padrao_da_1a_e_igual():
    """A matriz fatorada na 2ª ordem tem o padrão da K da 1ª ordem; o resultado é o de antes (K + KG do scipy) e o
    da montagem densa."""
    SL.limpar()
    m = MG.andaime_grande(3, 2, 2, 1)                   # 2 520 GDL: a densa (lote=False) cabe em 1/6 da RAM (r31)
    mod, _ = montar_mastan(m, "C1")
    assert SL.estrutura(mod).ndof > SL.GDL_ESPARSO
    vistos = []
    orig = SR.fator_simetrico

    def espia(A):
        vistos.append(A.nnz)
        return orig(A)
    SR.fator_simetrico = espia
    try:
        novo = S.resolver_2a_ordem(mod)
        n1 = list(vistos)
        SR.soma_com_zeros, antiga = (lambda K, G, g=None: K + G), SR.soma_com_zeros
        try:
            SL.limpar()
            velho = S.resolver_2a_ordem(mod)
        finally:
            SR.soma_com_zeros = antiga
    finally:
        SR.fator_simetrico = orig
    assert len(set(n1)) == 1                            # 1ª ordem e iterações: o mesmo padrão
    assert _dif(novo, velho) < 1e-10
    assert _dif(novo, S.resolver_2a_ordem(mod, lote=False)) < 1e-9
