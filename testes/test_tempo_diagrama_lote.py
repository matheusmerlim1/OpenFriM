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


def test_extremos_iguais_a_conta_por_barra():
    from nucleo.sap.eixos_lote import eixos_sap_lote
    m = MG.andaime_grande(3, 2, 3, 1)
    linhas = [{"Frame": f, "Station": x, "M2": (k % 5 - 2) * (x - 300) + 0.5 * (k % 3)} for k, f in enumerate(m.barras)
              for x in (0, 300, 700.0)]
    P, F, V, ext = DG.diagrama(m, linhas, "M2", 1e4)
    por = DG.estacoes_por_barra(linhas, "M2")
    vmax = max(abs(v) for est in por.values() for _, v in est)
    escala = 0.08 * 1e4 / vmax
    eixo, lado = DG.PLANO["M2"]
    fs = [f for f, est in sorted(por.items()) if f in m.barras and len(est) >= 2]
    X1, E2, E3 = eixos_sap_lote(m, fs)
    antes = []
    for ib, f in enumerate(fs):
        w = lado * (E2 if eixo == 2 else E3)[ib]
        pi = np.asarray(m.juntas[m.barras[f]["i"]], float)
        for x, v in {max(por[f], key=lambda t: t[1]), min(por[f], key=lambda t: t[1])}:
            if abs(v) > 0.05 * vmax:
                antes.append((pi + x * X1[ib] + v * escala * w, v, f))
    assert len(ext) == len(antes) > 0
    assert all(_bits(p, q) and v == u and f == g for (p, v, f), (q, u, g) in zip(ext, antes))


def _direcoes_antes(U, cache, chaves):
    W = np.empty_like(U)
    for j in range(len(U)):
        w = cache.get(int(chaves[j]) if chaves is not None else None)
        if w is None:
            u = U[j]
            w = np.cross(u, [0, 0, 1.0]) if abs(u[2]) < 0.99 else np.array([1.0, 0, 0])
            w = w / np.linalg.norm(w)
        W[j] = w
    return W


def test_direcoes_iguais_ao_laco():
    rng = np.random.default_rng(3)
    U = rng.normal(size=(4000, 3))
    U[::7] = (0.0, 0.0, 1.0)
    U[1::7] = (0.0, -0.0, -1.0)
    U[2::7, 2] = 0.99 * np.linalg.norm(U[2::7, :2], axis=1) / np.sqrt(1 - 0.99 ** 2)
    U[3::11] = (-0.0, 0.0, 0.5)
    U /= np.linalg.norm(U, axis=1)[:, None]
    chaves = rng.integers(0, 600, len(U))
    cache = {int(f): rng.normal(size=3) for f in range(0, 600, 3)}
    for c, ch in ((cache, chaves), ({}, chaves), ({}, None), (cache, chaves[:0])):
        UU = U if ch is None or len(ch) else U[:0]
        assert _bits(DG._direcoes(UU, c, ch), _direcoes_antes(UU, c, ch))
