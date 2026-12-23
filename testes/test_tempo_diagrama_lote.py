"""Diagrama por estações em lote (rodada 6 de tempo, 23/dez — nucleo.diagrama.faixas_lote): pontos, faces e valores
iguais bit a bit ao laço antigo de faixa() barra a barra, com trechos que cruzam o zero, saltos (estações repetidas),
valores nulos e barras de uma estação só; e o desenho do andaime grande fica dentro do tempo folgado."""
import time

import numpy as np

from nucleo import diagrama as DG
from testes import modelos_grandes as MG


def _laco_antigo(B, U, W, ests, escala):
    P, F, V = [], [], []
    for pi, x1, w, est in zip(B, U, W, ests):
        pts, faces, vals = DG.faixa(pi, x1, w, est, escala)
        n0 = len(P)
        P += pts
        k = 0
        while k < len(faces):
            F += [faces[k]] + [n0 + i for i in faces[k + 1:k + 1 + faces[k]]]
            k += faces[k] + 1
        V += vals
    return np.array(P, float).reshape(-1, 3), np.array(F, int), np.array(V, float)


def _bits(a, b) -> bool:
    a, b = np.asarray(a), np.asarray(b)
    return a.shape == b.shape and a.dtype.kind == b.dtype.kind and np.array_equal(a, b) and (
        a.dtype.kind != "f" or np.array_equal(a.view(np.int64), b.view(np.int64)))


def test_faixas_lote_igual_ao_laco():
    rng = np.random.default_rng(11)
    n = 300
    B = rng.uniform(-9000, 9000, (n, 3))
    U = rng.normal(size=(n, 3))
    W = rng.normal(size=(n, 3))
    ests = []
    for k in range(n):
        xs = np.sort(rng.uniform(0, 3000, rng.integers(2, 9))).tolist()
        if k % 4 == 0:
            xs.insert(1, xs[0])                                 # salto: duas estações no mesmo x
        vs = rng.normal(size=len(xs)).tolist()
        if k % 5 == 0:
            vs[0] = 0.0
        if k % 7 == 0:
            vs[-1] = -0.0
        ests.append(list(zip(xs, vs)))
    for escala in (1.0, 123.456, 1e-3):
        novo, velho = DG.faixas_lote(B, U, W, ests, escala), _laco_antigo(B, U, W, ests, escala)
        assert all(_bits(a, b) for a, b in zip(novo, velho))


def test_faixas_lote_vazio_e_sem_trecho():
    B = U = W = np.ones((2, 3))
    for ests in ([[(0.0, 1.0), (0.0, 2.0)], [(5.0, 1.0), (5.0, -1.0)]], []):
        novo = DG.faixas_lote(B[:len(ests)], U[:len(ests)], W[:len(ests)], ests, 2.0)
        assert all(_bits(a, b) for a, b in zip(novo, _laco_antigo(B, U, W, ests, 2.0)))


def test_diagrama_grande_no_tempo():
    m = MG.andaime_grande(12, 4, 10, 1)
    linhas = [{"Frame": f, "Station": x, "M3": (k % 13 - 6.0) * (x - 250.0)} for k, f in enumerate(m.barras)
              for x in (0.0, 250.0, 500.0)]
    t0 = time.perf_counter()
    P, F, V, ext = DG.diagrama(m, linhas, "M3", 1e4)
    gasto = time.perf_counter() - t0
    assert len(P) == len(V) and F.size % 4 == 0 and ext
    assert gasto < 10.0                                   # medido: ~0,1 s (2 410 barras); laço antigo ~0,3 s
