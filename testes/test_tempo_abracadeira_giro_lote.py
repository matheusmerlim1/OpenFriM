"""Giro das abraçadeiras em lote (rodada 6 de tempo, 23/dez — abracadeira_giro._orientar_lote): β, cargas
distribuídas (uniforme e variável) e o registro (eixos antes/depois) iguais bit a bit a _orientar elemento a
elemento, com barra vertical, β inicial nulo, carga nula e y alvo com zero negativo (aplicar() no modelo inteiro:
test_abracadeira_giro; montar_mastan do andaime grande com o mesmo hash de antes)."""
import copy

import numpy as np

from nucleo import abracadeira_giro as AG
from nucleo.modelo import Barra, Modelo, No
from nucleo.solver import _eixos_base, beta_alvo


def _modelo(n=400, seed=8):
    rng = np.random.default_rng(seed)
    mod = Modelo()
    for k in range(2 * n):
        mod.nos.append(No(k + 1, *map(float, rng.uniform(-5e3, 5e3, 3))))
    mod.nos[3] = No(4, mod.nos[2].x, mod.nos[2].y, mod.nos[2].z + 900.0)      # vertical
    for k in range(n):
        b = Barra(k + 1, 2 * k + 1, 2 * k + 2, 1, 1, beta=float(rng.uniform(-3, 3)) * (k % 3 != 0))
        b.carga_unif = tuple(float(v) for v in rng.normal(size=3) * (k % 4 != 0))
        if k % 2:
            b.carga_var = tuple(float(v) for v in rng.normal(size=3))
        mod.barras.append(b)
    alvos = [rng.normal(size=3) for _ in range(n)]
    alvos[5] = np.array([0.0, -0.0, 1.0])
    return mod, alvos


def _bits(a, b) -> bool:
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.array_equal(a.view(np.int64), b.view(np.int64))


def test_orientar_lote_igual_a_orientar():
    mod, alvos = _modelo()
    velho = copy.deepcopy(mod)
    reg = []
    d_velho = [AG._orientar(velho, b, y, reg) for b, y in zip(velho.barras, alvos)]
    pend, giros, d_novo = [], [], []
    for b, y in zip(mod.barras, alvos):
        ni, nj = mod.no(b.ni), mod.no(b.nj)
        e = _eixos_base((ni.x, ni.y, ni.z), (nj.x, nj.y, nj.z))
        beta = beta_alvo(e, y)
        pend.append((b, e, b.beta, beta, b.id))
        d_novo.append(beta - b.beta)
        b.beta = beta
    AG._orientar_lote(pend, giros)
    assert not pend and _bits(d_novo, d_velho)
    for a, b in zip(mod.barras, velho.barras):
        assert a.beta == b.beta and _bits(a.carga_unif, b.carga_unif) and _bits(a.carga_var, b.carga_var)
        assert all(type(v) is float for v in a.carga_unif + a.carga_var)
    assert [g[0] for g in giros] == [r[0] for r in reg] == [g[1] for g in giros]
    assert all(_bits(g[2], r[1]) and _bits(g[3], r[2]) for g, r in zip(giros, reg))


def test_orientar_lote_vazio():
    pend = []
    AG._orientar_lote(pend, None)
    assert pend == []
