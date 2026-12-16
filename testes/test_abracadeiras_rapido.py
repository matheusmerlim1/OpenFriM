"""Busca do tubo de cada barra (nucleo.abracadeiras._tubos_das_barras) em blocos numpy: mesmo resultado da busca
barra a barra de antes e rápida num andaime grande (16/dez: abracadeiras() levava ~2 min com 17 mil barras)."""
import time
from types import SimpleNamespace

import numpy as np

from nucleo import abracadeiras as AB


def _antigo(m, f, tubos):
    """A busca de antes (barra a barra, tubo a tubo), como referência."""
    pi, pj = (np.asarray(m.juntas[m.barras[f][k]], float) for k in ("i", "j"))
    for k, (a, b, _) in enumerate(tubos):
        L = float(np.linalg.norm(b - a))
        u = (b - a) / L
        if all(np.linalg.norm(np.cross(p - a, u)) <= AB._TOL and -AB._TOL <= float((p - a) @ u) <= L + AB._TOL
               for p in (pi, pj)):
            return k
    return None


def _grade(nx, ny, passo=1000.0, fora=0):
    """Grade de travessas em x e y no plano z = 0, partidas a cada cruzamento, + `fora` barras soltas."""
    tubos, juntas, barras = [], {}, {}
    for j in range(ny):
        tubos.append((np.array([0.0, j * passo, 0]), np.array([(nx - 1) * passo, j * passo, 0]), "travessa"))
    for i in range(nx):
        tubos.append((np.array([i * passo, 0.0, 0]), np.array([i * passo, (ny - 1) * passo, 0]), "travessa"))
    for i in range(nx):
        for j in range(ny):
            juntas[(i, j)] = (i * passo, j * passo, 0.0)
    for i in range(nx - 1):
        for j in range(ny):
            barras[len(barras) + 1] = {"i": (i, j), "j": (i + 1, j)}
    for i in range(nx):
        for j in range(ny - 1):
            barras[len(barras) + 1] = {"i": (i, j), "j": (i, j + 1)}
    rng = np.random.default_rng(1)
    for k in range(fora):
        juntas[("f", k, 0)] = tuple(rng.uniform(0, nx * passo, 3))
        juntas[("f", k, 1)] = tuple(rng.uniform(0, nx * passo, 3))
        barras[len(barras) + 1] = {"i": ("f", k, 0), "j": ("f", k, 1)}
    return SimpleNamespace(juntas=juntas, barras=barras), tubos


def test_igual_a_busca_barra_a_barra():
    m, tubos = _grade(9, 7, fora=40)
    tubos.insert(3, tubos[3])                         # tubo repetido: fica o primeiro, como antes
    fs = list(m.barras)
    novo = AB._tubos_das_barras(m, fs, tubos, bloco=17)
    assert novo == [_antigo(m, f, tubos) for f in fs]
    assert novo.count(None) == 40 and AB._tubos_das_barras(m, [], tubos) == []


def test_rapida_em_andaime_grande():
    m, tubos = _grade(80, 80)                         # 160 tubos, 12 640 barras
    t0 = time.perf_counter()
    r = AB._tubos_das_barras(m, list(m.barras), tubos)
    assert time.perf_counter() - t0 < 10.0 and None not in r
