"""Verificar norma mais rápido (rodada 7 de tempo, 18/dez): Cb (AISC F1-1) sem recriar a interpolação a cada
chamada e as estações da norma montadas numa passada (projeto_rodadas.estacoes_norma). Resultados IGUAIS aos de
antes — as versões antigas estão copiadas abaixo como referência."""
import math

import numpy as np

from nucleo.normas import aisc360_16 as A
from nucleo import projeto_rodadas as PR


def _cb_antigo(momentos, L):
    xs = [x for x, _ in momentos]
    ms = [m for _, m in momentos]

    def m_em(x):
        for k in range(len(xs) - 1):
            if xs[k] <= x <= xs[k + 1]:
                t = 0 if xs[k + 1] == xs[k] else (x - xs[k]) / (xs[k + 1] - xs[k])
                return ms[k] + t * (ms[k + 1] - ms[k])
        return ms[-1]
    if max(abs(m) for m in ms) < 1e-9:
        return 1.0
    MA, MB, MC = (abs(m_em(L * f)) for f in (0.25, 0.5, 0.75))
    Mmax = max(abs(ms[0]), abs(ms[-1]), MA, MB, MC)   # r24: Mmax nas pontas e nos quartos, como o SAP2000
    if Mmax < 1e-9:
        return 1.0
    return min(12.5 * Mmax / (2.5 * Mmax + 3 * MA + 4 * MB + 3 * MC), 3.0)


def _iguais(a, b) -> bool:
    return type(a) is type(b) and (a == b or (a != a and b != b)) and math.copysign(1, a) == math.copysign(1, b)


def test_cb_igual_ao_de_antes():
    rng = np.random.default_rng(11)
    casos = [([(0.0, 0.0), (1000.0, 0.0)], 1000.0), ([(0.0, 5.0)], 1000.0),
             ([(0.0, 1e6), (500.0, 1e6), (500.0, -2e6), (1000.0, 3e6)], 1000.0),          # estação repetida
             ([(0.0, np.float64(2e6)), (1000.0, np.float64(-0.0))], 1000.0),
             ([(0.0, 1e6), (1000.0, float("nan"))], 1000.0), ([(0.0, 1e6), (800.0, 2e6)], 1000.0)]   # L além
    for _ in range(3000):
        n = int(rng.integers(2, 9))
        xs = np.sort(rng.uniform(0, 4000, n))
        if rng.random() < 0.3:
            xs[int(rng.integers(0, n))] = xs[0]
            xs = np.sort(xs)
        ms = rng.normal(size=n) * 10.0 ** rng.integers(-12, 9)
        casos.append(([(np.float64(x), np.float64(m)) for x, m in zip(xs, ms)], float(xs[-1] * rng.uniform(0.5, 1.2))))
    for mom, L in casos:
        assert _iguais(A.cb(mom, L), _cb_antigo(mom, L)), (mom, L)


def _estacoes_antigo(proj, rod, por_barra):
    from nucleo.saida_sap import COLS, esforcos_colunas
    est, cols = esforcos_colunas(proj.sap, proj.mapa(rod.combo), rod.final)
    vals = [list(cols[k] * m) for k, m in zip(COLS, (1e3, 1e3, 1e3, 1e6, 1e6, 1e6))]
    linhas = zip(est["x"], *vals)
    fr = est["frame"]
    k, n, c = 0, len(fr), rod.combo
    while k < n:
        f, j = fr[k], k
        while j < n and fr[j] == f:
            j += 1
        por_barra[f].setdefault(c, []).extend(
            {"x": x, "P": P, "V2": V2, "V3": V3, "T": T, "M2": M2, "M3": M3}
            for x, P, V2, V3, T, M2, M3 in (next(linhas) for _ in range(j - k)))
        k = j


def test_estacoes_da_norma_iguais(tmp_path):
    from testes.test_tempo_diagnostico_lote import _portico
    p, a = _portico(tmp_path)
    novo = {f: {} for f in p.sap.barras}
    ref = {f: {} for f in p.sap.barras}
    for rod in p.rodadas.values():
        PR.estacoes_norma(p, rod, novo)
        _estacoes_antigo(p, rod, ref)
    assert novo == ref
    for f in novo:
        for c in novo[f]:
            for x, y in zip(novo[f][c], ref[f][c]):
                assert list(x) == list(y) and all(type(x[k]) is type(y[k]) for k in x)
    assert a and all(r["razao"] >= 0 for r in a.values())
