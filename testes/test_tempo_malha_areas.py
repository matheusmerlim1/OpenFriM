"""Malha das áreas de casca a cada combinação (rodada 5 de tempo, 23/dez): pontos da malha em lote (areas.malha),
canto mais perto em lote, carga nodal da casca sem np.add por nó e Localizador sem numpy por coordenada — as MESMAS
contas (conferido bit a bit contra o código de antes no .$2k da laje e do pórtico misto). Laje de 3 600 cascas,
8 combinações: rodar 1,6 → 1,2 s."""
import math

import numpy as np

from nucleo import areas as AR
from nucleo.sap.chapas_sap import Localizador


def _malha_laco(P, tamanho):
    L1 = max(np.linalg.norm(P[1] - P[0]), np.linalg.norm(P[2] - P[3]))
    L2 = max(np.linalg.norm(P[3] - P[0]), np.linalg.norm(P[2] - P[1]))
    n1, n2 = max(1, math.ceil(L1 / tamanho - 1e-9)), max(1, math.ceil(L2 / tamanho - 1e-9))
    pts = []
    for j in range(n2 + 1):
        s = j / n2
        for i in range(n1 + 1):
            r = i / n1
            pts.append((1 - r) * (1 - s) * P[0] + r * (1 - s) * P[1] + r * s * P[2] + (1 - r) * s * P[3])
    return np.array(pts)


def test_malha_igual_ao_laco_bit_a_bit():
    r = np.random.default_rng(0)
    for _ in range(40):
        P, t = r.normal(0, 3000, (4, 3)), r.uniform(100, 900)
        pts, elem = AR.malha(P, t)
        assert np.array_equal(pts, _malha_laco(P, t))
        assert max(max(e) for e in elem) == len(pts) - 1


def test_localizador_mesmas_celulas_e_mesmo_no():
    r = np.random.default_rng(2)
    loc = Localizador(1.0)
    pts = np.r_[r.normal(0, 50, (300, 3)), [[-0.0, 1.0, -1.0], [2.9999999, -3.0000001, 0.5]]]
    for p in pts:
        assert loc._k(p) == tuple(int(np.floor(v / 1.0)) for v in p)
    for k, p in enumerate(pts[:200]):
        loc.por(p, k)
    for k, p in enumerate(pts[:200]):
        assert loc.achar(p + 1e-4) == k
    assert loc.achar(np.array([1e6, 0.0, 0.0])) is None
