"""Rodada 10 de tempo: T·v e Tᵀ·v das barras (nucleo/solver_lote_giro) iguais BIT A BIT ao einsum de antes, com ±0,
inf e nan, e a Estrutura com a R transposta guardada dá os mesmos esforços."""
import numpy as np
import pytest

from nucleo import solver_lote as SL
from nucleo import solver_lote_giro as G
from testes import modelos_grandes as MG


def _local_antes(R, v):
    return np.einsum("mpi,mai->map", R, v.reshape(len(R), 4, 3)).reshape(len(R), 12)


def _global_antes(R, v):
    return np.einsum("mpi,map->mai", R, v.reshape(len(R), 4, 3)).reshape(len(R), 12)


def _dados(m, seed, adverso):
    rng = np.random.default_rng(seed)
    if adverso:                                  # zeros com sinal, eixos alinhados (R com 0 e ±1), subnormais
        R = rng.choice([0.0, -0.0, 1.0, -1.0, 0.5, np.nan, -np.nan], size=(m, 3, 3))
        v = rng.choice([0.0, -0.0, 2.0, -3.0, 1e-300, 5e-324, np.inf, -np.inf, np.nan, -np.nan], size=(m, 12))
    else:
        R = rng.standard_normal((m, 3, 3))
        v = rng.standard_normal((m, 12)) * 10.0 ** rng.integers(-8, 8, (m, 12))
        v[::7] = -0.0
        R[::11, 0, :] = -0.0
        v[::13, 3:6] = (np.inf, -np.inf, np.nan)
    return R, v


@pytest.mark.parametrize("m", [0, 1, 5, 1000, 3001])
@pytest.mark.parametrize("seed", [0, 1])
@pytest.mark.parametrize("adverso", [False, True])
def test_igual_ao_einsum(m, seed, adverso):
    R, v = _dados(m, seed, adverso)
    for novo, antes in ((G.para_local, _local_antes), (G.para_global, _global_antes)):
        a, b = novo(R, v), antes(R, v)
        assert a.shape == b.shape and a.flags.c_contiguous and a.tobytes() == b.tobytes()
        assert novo(R, v, G.transposta(R)).tobytes() == b.tobytes()


def test_sem_aviso_de_inf():
    R = np.full((2, 3, 3), np.inf)
    with np.errstate(all="raise"):
        assert np.isnan(G.para_local(R, np.zeros((2, 12)))).all()
        assert np.isnan(G.para_global(R, np.zeros((2, 12)))).all()


def test_reexportadas():
    assert SL.para_local is G.para_local and SL.para_global is G.para_global


@pytest.mark.parametrize("fab", [lambda: MG.andaime_grande(3, 1, 2, 3), lambda: MG.portico(3)])
def test_estrutura_mesmos_esforcos(fab):
    m = fab()
    from nucleo.sap.mastan import montar_mastan
    mod, _ = montar_mastan(m, next(iter(m.combos)))
    est = SL.Estrutura(mod, SL._liberados(mod))
    assert est.Rt.tobytes() == np.ascontiguousarray(est.R.transpose(1, 2, 0)).tobytes()
    rng = np.random.default_rng(4)
    d = rng.standard_normal(est.ndof)
    F, f = est.cargas(mod)
    esf = est.esforcos(d, f)
    antes = np.einsum("mij,mj->mi", est.k, _local_antes(est.R, d[est.dofs])) + f
    assert esf.tobytes() == antes.tobytes()
