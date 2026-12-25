"""Rodada 32 de tempo — LU simétrica pela ordem dos nós (nucleo.ordem_nos): o SuperLU reserva memória conforme os
termos da matriz e a rigidez guarda os zeros dos blocos das barras desde a r30/r31 (edbf945: andaime de 143 mil GDL
com 3 molas, 1ª ordem 821 → 1 830 MB reservados). A ordem MMD sai do grafo dos nós e a matriz vai ao SuperLU sem os
zeros, na ordem natural: 1 830 → 876 MB com o mesmo tempo (0,88 → 0,90 s); 2ª ordem ~15,6 → ~6,8 kB por GDL.
Mesmo resultado a menos do arredondamento da outra ordem de eliminação."""
import numpy as np
import pytest

from nucleo import ordem_nos as ON
from nucleo import solver as S
from nucleo import solver_lote as SL
from nucleo import solver_rapido as SR
from nucleo.sap.mastan import montar_mastan
from nucleo.superlu_dono import splu
from testes import modelos_grandes as MG
from testes.test_tempo_penalidade_zeros import _com_molas_e_vinculos


def _matriz(args=(6, 2, 3, 1)):
    SL.limpar()
    mod, _ = montar_mastan(MG.andaime_grande(*args), "C1")
    mod = _com_molas_e_vinculos(mod, 2)
    est = SL.estrutura(mod)
    livre, _ = SR.livres(mod, est, SR._restricoes(mod, False))
    return mod, est.K[livre][:, livre].tocsc(), livre


def test_grupos_sao_os_nos():
    _, A, livre = _matriz()
    g = ON.grupos(A)
    no = np.flatnonzero(livre) // 6
    for k in np.unique(g)[:200]:                       # cada grupo dentro de um nó só
        assert np.unique(no[g == k]).size == 1
    assert np.unique(g).size <= np.unique(no).size + 2 * 6 * 3     # quase um grupo por nó (vínculos partem alguns)


def test_mesma_solucao_e_menos_termos_no_superlu(monkeypatch):
    _, A, _ = _matriz()
    assert A.shape[0] >= ON.MIN_GDL
    b = np.random.default_rng(3).standard_normal((A.shape[0], 2))
    lu_nos, _ = SR.fator_simetrico(A)
    assert isinstance(lu_nos, ON.LUPermutada)
    monkeypatch.setattr(SR, "ORDEM_NOS", False)
    lu_mmd, _ = SR.fator_simetrico(A)
    assert not isinstance(lu_mmd, ON.LUPermutada)
    for bb in (b[:, 0], b):
        x, y = lu_nos.solve(bb), lu_mmd.solve(bb)
        assert np.abs(x - y).max() <= 1e-9 * np.abs(y).max()
    assert lu_nos.L.shape == A.shape and np.array_equal(lu_nos.perm_r, lu_nos.perm_c)
    nnz_nos, nnz_mmd = lu_nos.L.nnz + lu_nos.U.nnz, lu_mmd.L.nnz + lu_mmd.U.nnz
    assert nnz_nos <= 1.15 * nnz_mmd                   # preenchimento parecido
    p = ON.ordem(A, splu)
    Ap = A[p][:, p].tocsc()
    Ap.eliminate_zeros()
    assert Ap.nnz < 0.5 * A.nnz                        # o SuperLU reserva por estes termos (os zeros saem)


def test_matriz_pequena_ou_sem_nos_fica_como_antes():
    _, A, _ = _matriz((3, 1, 2, 1))
    assert A.shape[0] < ON.MIN_GDL and ON.ordem(A, splu) is None
    _, A, _ = _matriz()
    B = A.copy()
    B.eliminate_zeros()                                # sem os zeros: cada coluna com padrão próprio, quase
    if np.unique(ON.grupos(B)).size > B.shape[0] // 2:
        assert ON.ordem(B, splu) is None


@pytest.mark.parametrize("ordem", ["1a", "2a"])
def test_resultado_igual_ao_da_ordem_mmd(ordem, monkeypatch):
    mod, _, _ = _matriz((8, 3, 4, 1))
    f = S.resolver_1a_ordem if ordem == "1a" else S.resolver_2a_ordem
    novo = f(mod)
    SL.limpar()
    monkeypatch.setattr(SR, "ORDEM_NOS", False)
    velho = f(mod)
    SL.limpar()
    for x, y in ((novo.desloc, velho.desloc), (novo.reacoes, velho.reacoes), (novo.esforcos, velho.esforcos)):
        assert np.abs(x - y).max() <= 1e-9 * np.abs(y).max()


def test_inercia_igual(monkeypatch):
    """Pivôs negativos (aviso de 2ª ordem instável) iguais com a ordem dos nós: permutação simétrica."""
    _, A, _ = _matriz()
    M = A.copy()
    d = M.diagonal()
    M.setdiag(d - 0.5 * np.sort(np.abs(d))[len(d) // 50])     # alguns pivôs negativos; o padrão (zeros) fica
    lu, _ = SR.fator_simetrico(M)
    assert isinstance(lu, ON.LUPermutada)
    neg = SR.lu_simetrica(M, (lu, 1.0)).negativos()
    monkeypatch.setattr(SR, "ORDEM_NOS", False)
    ref = SR.lu_simetrica(M).negativos()
    assert neg == ref and neg > 0
