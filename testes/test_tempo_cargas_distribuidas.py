"""Setas das cargas distribuídas numa conta por trecho (rodada 12 de tempo, 23/dez): os mesmos pontos e vetores do
laço de antes (simbolos._desenhar_cargas até a rodada 11), bit a bit — inclusive q = 0 (sinal vira 1), −0, carga
negativa, trapezoidal e trecho de comprimento zero (nan)."""
import warnings

import numpy as np

from interface.janela.cargas_distribuidas import setas_trecho


def _antigo(pi, u, direcao, a, bb, qa, qb, fc, qmax, tam):
    n = max(2, int(round((bb - a) / (tam / 45))) + 1)
    caudas, vetores = [], []
    for s in np.linspace(a, bb, n):
        q = (qa + (qb - qa) * (s - a) / (bb - a)) * fc
        comp = (0.04 + 0.06 * abs(q) / qmax) * tam
        d = direcao * (np.sign(q) or 1.0)
        ponta = pi + u * s
        caudas.append(ponta - d * comp)
        vetores.append(d * comp)
    return np.array(caudas), np.array(vetores)


def test_setas_iguais_ao_laco_antigo_bit_a_bit():
    rng = np.random.default_rng(11)
    casos = [(0.0, 3000.0, -2.5, -2.5), (100.0, 2900.0, 0.0, 4.0), (0.0, 1500.0, 3.0, -3.0), (0.0, 800.0, 0.0, 0.0),
             (0.0, 800.0, -0.0, -0.0), (500.0, 500.0, 1.0, 2.0), (0.0, 12345.6, 1e-7, 7.7)]
    for k in range(40):
        a = float(rng.uniform(0, 2000))
        casos.append((a, a + float(rng.uniform(1, 9000)), float(rng.normal() * 5), float(rng.normal() * 5)))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for a, bb, qa, qb in casos:
            pi = rng.normal(size=3) * 1e3
            u = rng.normal(size=3)
            u = u / np.linalg.norm(u)
            d = np.array([0.0, 0.0, -1.0]) if rng.random() < 0.5 else u[[1, 2, 0]]
            for fc in (1.0, -1.35, 0.7):
                args = (pi, u, d, a, bb, qa, qb, fc, 6.2, 18000.0)
                c0, v0 = _antigo(*args)
                c1, v1 = setas_trecho(*args)
                assert c0.tobytes() == c1.tobytes() and v0.tobytes() == v1.tobytes(), (a, bb, qa, qb, fc)
