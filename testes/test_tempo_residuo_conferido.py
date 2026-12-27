"""Rodada 29 de tempo — LU simétrica (solver_rapido.lu_simetrica) conferida pelo resíduo só nas CONFERIDAS primeiras
soluções com lado direito não nulo: depois só se os números são finitos. Na flambagem cada iteração do ARPACK fazia
o A·x da conferência (~13 % do resolver; galpão de 1 913 barras, 7 combinações em série: ~7,0 → ~6,65 s). Mesmos
números; LU que falha na conferência continua indo à LU antiga em toda solução."""
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve

from nucleo import solver_rapido as SR
from nucleo.modelador import escrever_s2k
from nucleo.projeto import Projeto
from testes.modelos_galpao import galpao


def _spd(n=40, seed=3):
    rng = np.random.default_rng(seed)
    B = sp.random(n, n, density=0.1, random_state=seed, format="csc")
    return (B @ B.T + n * sp.eye(n, format="csc")).tocsc(), rng


class _Contando:
    def __init__(self, A):
        self.A, self.n = A, 0
        self.shape = A.shape                 # r51: lu_simetrica lê A.shape (a K não fica com a fatoração)

    def __matmul__(self, x):
        self.n += 1
        return self.A @ x


def test_confere_so_as_primeiras(monkeypatch):
    A, rng = _spd()
    P = _Contando(A)
    resolve = SR.lu_simetrica(P, SR.fator_simetrico(A))
    resolve(np.zeros(A.shape[0]))                                  # b nulo não conta
    bs = [rng.standard_normal(A.shape[0]) for _ in range(6)]
    xs = [resolve(b) for b in bs]
    assert P.n == 1 + SR.CONFERIDAS
    for b, x in zip(bs, xs):
        assert np.allclose(x, spsolve(A, b), rtol=1e-10, atol=0)
    x = resolve(bs[0])
    assert np.array_equal(x, xs[0])                                # a mesma solução de antes


def test_lu_que_falha_vai_sempre_a_antiga():
    A, rng = _spd(seed=5)

    class Ruim:
        def solve(self, b):
            return np.full_like(b, 1.0)
    resolve = SR.lu_simetrica(A, (Ruim(), SR.fator_simetrico(A)[1]))
    for _ in range(SR.CONFERIDAS + 2):
        b = rng.standard_normal(A.shape[0])
        assert np.allclose(resolve(b), spsolve(A, b), rtol=1e-10, atol=0)


def test_flambagem_igual(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_FLAMB_SERIAL", "1")
    out = []
    for k, conf in enumerate((10 ** 9, SR.CONFERIDAS)):
        monkeypatch.setattr(SR, "CONFERIDAS", conf)
        d = tmp_path / str(k)
        d.mkdir()
        proj = Projeto.abrir(str(escrever_s2k(galpao(4, 10, n_combos=2, n_strength=2), d / "g.$2k")), d / "t")
        rods = proj.rodar_varias(proj.combos_aco(), "flamb", "interno")
        out.append([(r.combo, [lam for lam, _ in r.modos], [v for _, v in r.modos]) for r in rods])
    for (ca, la, va), (cb, lb, vb) in zip(*out):
        assert ca == cb and la == lb and all(np.array_equal(x, y) for x, y in zip(va, vb))
