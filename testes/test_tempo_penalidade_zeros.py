"""Rodada 31 de tempo — vínculos e molas de sapata somados à K sem tirar os zeros explícitos dos blocos das barras
(solver_lote.Estrutura._esparsa com solver_rapido.soma_com_zeros): o K + P do scipy tirava os zeros de TODA a matriz
(uma mola bastava) e a ordem MMD da LU simétrica preenchia bem mais (andaime de 119 mil GDL com 3 molas: 9,3 → 5,8
milhões de termos na LU, 0,63 → 0,33 s). Mesmos valores na matriz; resultado igual ao de antes a menos do
arredondamento da outra ordem de eliminação."""
import numpy as np
import scipy.sparse as sp

from nucleo import solver as S
from nucleo import solver_lote as SL
from nucleo import solver_rapido as SR
from nucleo.sap.mastan import montar_mastan
from testes import modelos_grandes as MG


def _antiga(est, mod, fator=1e5):
    """A montagem de antes (somas do scipy)."""
    from nucleo.sapatas_molas import triplas
    d = est.dofs
    K = sp.coo_matrix((est.kgl.ravel(), (np.repeat(d, 12, axis=1).ravel(), np.tile(d, (1, 12)).ravel())),
                      shape=(est.ndof, est.ndof)).tocsr()
    if getattr(mod, "vinculos", None):
        dg = np.abs(K.diagonal())
        pi, pj, pv = [], [], []
        for a, b, gdl in mod.vinculos:
            for g, v in enumerate(gdl):
                if v:
                    ia, ib = 6 * (a - 1) + g, 6 * (b - 1) + g
                    kp = fator * max(dg[ia], dg[ib], 1.0)
                    pi += [ia, ib, ia, ib]
                    pj += [ia, ib, ib, ia]
                    pv += [kp, kp, -kp, -kp]
        K = K + sp.coo_matrix((pv, (pi, pj)), shape=K.shape).tocsr()
    mi, mj, mv = triplas(mod)
    return K + sp.coo_matrix((mv, (mi, mj)), shape=K.shape).tocsr() if mv else K


def _com_molas_e_vinculos(mod, n_vinc=4):
    pes = [i + 1 for i, no in enumerate(mod.nos) if any(no.restricao)]
    mod.molas = [(n, 1, 1e3) for n in pes[:3]] + [(pes[0], 3, 5e6)]
    b = mod.barras
    mod.vinculos = [(b[k].ni, b[k].nj, [True, False, True, False, False, True]) for k in range(n_vinc)]
    mod.vinculos.append((b[0].ni, b[-1].nj, [False, True, False, True, False, False]))   # fora do padrão de K
    return mod


def test_mesmos_valores_e_padrao_das_barras():
    SL.limpar()
    mod, _ = montar_mastan(MG.andaime_grande(3, 1, 2, 1), "C1")
    est = SL.estrutura(_com_molas_e_vinculos(mod))
    velha = _antiga(est, mod)
    assert np.array_equal(est.K.toarray(), velha.toarray())
    assert est.K.nnz > velha.nnz
    so_barras = est._esparsa(est.kgl)                    # sem mod: os blocos 12×12 com os zeros
    padrao = set(zip(*[a.tolist() for a in est.K.tocoo().coords]))
    assert set(zip(*[a.tolist() for a in so_barras.tocoo().coords])) <= padrao


def test_resultado_igual_e_lu_menor():
    SL.limpar()
    mod, _ = montar_mastan(MG.andaime_grande(6, 2, 3, 1), "C1")
    mod = _com_molas_e_vinculos(mod, 0)
    est = SL.estrutura(mod)
    assert est.ndof > SL.GDL_ESPARSO
    livre, _ = SR.livres(mod, est, SR._restricoes(mod, False))
    termos = [SR.fator_simetrico(K[livre][:, livre].tocsc())[0] for K in (est.K, _antiga(est, mod))]
    nova, velha = (lu.L.nnz + lu.U.nnz for lu in termos)
    assert nova < velha
    novo = S.resolver_1a_ordem(mod)
    SL.limpar()
    orig = SL.Estrutura._esparsa
    SL.Estrutura._esparsa = lambda self, kgl, m=None, fator=1e5: (_antiga(self, m) if m is not None
                                                                   else orig(self, kgl))
    try:
        velho = S.resolver_1a_ordem(mod)
    finally:
        SL.Estrutura._esparsa = orig
        SL.limpar()
    for x, y in ((novo.desloc, velho.desloc), (novo.reacoes, velho.reacoes), (novo.esforcos, velho.esforcos)):
        assert np.abs(x - y).max() <= 1e-10 * np.abs(y).max()
