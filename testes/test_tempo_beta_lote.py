"""β e eixos do elemento em lote (rodada 8 de tempo, 23/dez — nucleo.sap.beta_lote): iguais bit a bit a
nucleo.solver.beta_eixos(SAP_PARA_MASTAN @ e1, SAP_PARA_MASTAN @ e2, θ) barra a barra — também o sinal do zero
(vetores nos eixos com ±0, barra vertical subindo e descendo, θ de cantoneira), e o M @ v do numpy reproduzido em
todas as combinações de ±0 e valores."""
import itertools

import numpy as np

from nucleo.sap.beta_lote import beta_eixos_lote, matvec
from nucleo.sap.constantes import SAP_PARA_MASTAN
from nucleo.solver import beta_eixos


def _bits(a, b) -> bool:
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.array_equal(a.view(np.int64), b.view(np.int64))


def test_matvec_igual_ao_do_numpy_com_zeros_de_sinal():
    vals = (0.0, -0.0, 0.7, -0.7, 1.0, -1.0, 1e-300, -3e5)
    V = np.array(list(itertools.product(vals, repeat=3)))
    for M in (SAP_PARA_MASTAN, np.array([[0.5, -1.0, 0.0], [0.0, 2.0, -0.0], [3.0, 0.0, 1.0]])):
        assert _bits(matvec(M, V), np.array([M @ v for v in V]))


def _vetores():
    rng = np.random.default_rng(11)
    E1 = rng.normal(size=(400, 3))
    E1 /= np.linalg.norm(E1, axis=1)[:, None]
    E2 = np.cross(E1, rng.normal(size=(400, 3)))
    E2 /= np.linalg.norm(E2, axis=1)[:, None]
    eixos = [(1.0, 0.0, 0.0), (-1.0, 0.0, -0.0), (0.0, 1.0, 0.0), (-0.0, -1.0, 0.0), (0.0, 0.0, 1.0),
             (0.0, -0.0, -1.0), (-0.0, 0.0, 1.0), (0.6, 0.0, 0.8), (0.0, -0.6, 0.8)]
    E1 = np.vstack([E1, [e for e in eixos for _ in eixos]])
    E2 = np.vstack([E2, [e for _ in eixos for e in eixos]])
    return E1, E2


def test_igual_a_beta_eixos_barra_a_barra():
    E1, E2 = _vetores()
    thetas = [0.0 if k % 3 else (-0.0 if k % 2 else 0.3926990816987) for k in range(len(E1))]
    betas, Rs = beta_eixos_lote(E1, E2, thetas)
    for k in range(len(E1)):
        b, R = beta_eixos(SAP_PARA_MASTAN @ E1[k], SAP_PARA_MASTAN @ E2[k], thetas[k])
        assert _bits([betas[k]], [b]) and _bits(Rs[k], R), k
    assert beta_eixos_lote(np.empty((0, 3)), np.empty((0, 3)), []) == ([], [])
