"""andaime_exc.barras_por_tubo vetorizado (16/dez): o mesmo resultado da busca antiga (tubo a tubo, barra a barra,
_na_reta) e rápido num andaime grande."""
import time

import numpy as np

from nucleo import andaime_exc as AE
from nucleo import modelador as M


def _antigo(m, tubos, barras):
    out = []
    for a, b, _ in tubos:
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = float(np.linalg.norm(b - a))
        u = (b - a) / L
        out.append([f for f in barras if f in m.barras and AE._na_reta(m, f, a, u, L)])
    return out


def _grade(nx, ny, nz, passo=2000.0, ruido=0.0, seed=1):
    """Montantes e longarinas/travessas numa grade, cada tubo partido em 2 barras; ruído (mm) nos nós do meio."""
    rng = np.random.default_rng(seed)
    m = M.novo_modelo()
    m.secoes["T"] = M.secao_parametrica("T", "Pipe", "A36", 48.3, tw=3.2)
    tubos = []

    def tubo(a, b, papel):
        a, b = np.asarray(a, float), np.asarray(b, float)
        meio = (a + b) / 2 + rng.uniform(-ruido, ruido, 3)
        n0, n1, n2 = (M.adicionar_no(m, *p) for p in (a, meio, b))
        M.adicionar_barra(m, n0, n1, "T")
        M.adicionar_barra(m, n1, n2, "T")
        tubos.append((a, b, papel))
    H = nz * passo
    for i in range(nx + 1):
        for j in range(ny + 1):
            tubo((i * passo, j * passo, 0), (i * passo, j * passo, H), "montante")
    for k in range(1, nz + 1):
        for j in range(ny + 1):
            tubo((0, j * passo, k * passo), (nx * passo, j * passo, k * passo), "longarina")
        for i in range(nx + 1):
            tubo((i * passo, 0, k * passo), (i * passo, ny * passo, k * passo), "travessa")
    return m, tubos


def test_igual_ao_antigo_com_ruido_e_barra_ausente():
    m, tubos = _grade(3, 2, 2, ruido=1.5)
    barras = list(m.barras) + [99999] + list(m.barras)[:3]              # ausente e repetidas, como antes
    tubos.append(((0, 0, 0), (0, 0, 0.5 * 2000), "diagonal"))          # tubo curto: só pedaços dentro do trecho
    assert AE.barras_por_tubo(m, tubos, barras, bloco=5) == _antigo(m, tubos, barras)
    assert AE.barras_por_tubo(m, [], barras) == [] and AE.barras_por_tubo(m, tubos, []) == [[] for _ in tubos]


def test_rapido_em_andaime_grande():
    m, tubos = _grade(12, 6, 10)                                         # ~1 700 tubos, ~3 400 barras
    t0 = time.perf_counter()
    r = AE.barras_por_tubo(m, tubos, list(m.barras))
    dt = time.perf_counter() - t0
    assert all(len(g) == 2 for g in r)
    assert dt < 20.0, f"{dt:.1f} s"                                      # limite folgado (máquina lenta/carregada)
