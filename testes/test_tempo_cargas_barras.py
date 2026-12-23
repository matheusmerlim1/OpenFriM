"""Cargas dos trechos das barras em lote na montagem completa da malha (rodada 5 de tempo, 23/dez —
nucleo.sap.cargas_barras_lote): conferido contra mastan_cargas.aplicar_barra barra a barra (o caminho de antes) em
modelos com carga distribuída, trecho parcial, carga trapezoidal, pontual, deformação imposta e abraçadeiras que
giram — carga uniforme, variação, temperatura de cada elemento e cargas dos nós iguais bit a bit."""
import time

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.sap import cargas_barras_lote as CBL
from nucleo.sap import mastan_cargas as MC
from nucleo.sap.mastan import montar_mastan
from testes import modelos_grandes as MG


def _trapezio():
    m = MG.portico(2)
    M.carga_distribuida(m, "Q", 1, "Gravity", 2.0, 7.0, a=300.0, b=2700.0)
    M.carga_distribuida(m, "H", 3, "X", -1.0, 4.0)
    return m


def _varias():
    """Barras com 3, 2, 1 e nenhuma entrada de carga no mesmo padrão (a soma em lote vai entrada a entrada)."""
    m = MG.portico(3)
    for f, n in zip(list(m.barras)[:3], (3, 2, 1)):
        for k in range(n):
            M.carga_distribuida(m, "Q", f, ("Gravity", "X", "Y")[k], -1.5 + k, 2.0 * k - 0.0, a=100.0 * k)
    return m


MODELOS = {"grade": lambda: MG.andaime_grande(3, 1, 2, 3), "misto": MG.portico_misto, "trapezio": _trapezio,
           "solto": lambda: MG.andaime_solto(3, 1, 2, 2), "varias": _varias}


def _bits(x, y) -> bool:
    x, y = np.array(x, float), np.array(y, float)
    return x.shape == y.shape and np.array_equal(x.view(np.int64), y.view(np.int64))


def _laco(mod, pend, cg):
    for f, ids, R, cortes, nos_b in pend:
        MC.aplicar_barra(mod, f, ids, R, cortes, nos_b, cg)


def _estado(mod):
    return ([(b.carga_unif, b.carga_var, tuple(b.temperatura)) for b in mod.barras],
            [tuple(n.carga) for n in mod.nos])


@pytest.mark.parametrize("nome", sorted(MODELOS))
def test_igual_ao_laco_bit_a_bit(nome, monkeypatch):
    m = MODELOS[nome]()
    for combo in list(m.combos)[:4]:
        novo = _estado(montar_mastan(m, combo)[0])
        monkeypatch.setattr(CBL, "aplicar_barras", _laco)
        velho = _estado(montar_mastan(m, combo)[0])
        monkeypatch.undo()
        for a, b in zip(novo[0], velho[0]):
            assert all(_bits(x, y) for x, y in zip(a, b))                   # bit a bit (zero com sinal)
        assert novo[1] == velho[1]


def test_tempo_folgado():
    m = MG.andaime_grande(12, 4, 10, 2)
    combo = list(m.combos)[0]
    t0 = time.perf_counter()
    montar_mastan(m, combo)
    assert time.perf_counter() - t0 < 60.0           # medido: ~0,3 s (2 410 barras)
