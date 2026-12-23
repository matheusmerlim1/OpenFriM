"""Cargas distribuídas da malha leve por blocos de padrão (rodada 6 de tempo, 23/dez — malha_leve.estrutura_casos):
cada padrão (e o peso próprio) vira um bloco calculado uma vez por molde e cada combinação só junta os blocos. Conferido
contra a montagem de antes (todas as entradas numa lista só → _estrutura): elemento, origem, direção, posição na lista
da barra, média e variação iguais bit a bit — com trechos parciais, trapézios, várias cargas na mesma barra, padrão
repetido, padrão sem carga distribuída e sem peso próprio."""
import time

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.sap import malha_leve as ML
from nucleo.sap.constantes import GRAVIDADE
from nucleo.sap.mastan_cargas import malha
from nucleo.sap.modelo_sap import padrao
from testes import modelos_grandes as MG


def _trapezio():
    m = MG.portico(3)
    M.carga_distribuida(m, "Q", 1, "Gravity", 2.0, 7.0, a=300.0, b=2700.0)
    M.carga_distribuida(m, "Q", 1, "Gravity", -1.0, 1.0, a=100.0, b=900.0)
    M.carga_distribuida(m, "H", 3, "X", -1.0, 4.0)
    M.carga_distribuida(m, "H", 1, "X", 0.5, 0.5, a=1000.0, b=2000.0)
    return m


MODELOS = {"trapezio": _trapezio, "solto": lambda: MG.andaime_solto(3, 1, 2, 3), "misto": MG.portico_misto,
           "grade": lambda: MG.andaime_grande(3, 1, 2, 3)}


def _antes(pr, m, nomes, com_peso, pesos):
    """A montagem de antes de 23/dez: todas as entradas numa lista só."""
    slot_de = {f: k for k, f in enumerate(pr["frames"])}
    ent = []
    for k, nome in enumerate(nomes):
        for cb in padrao(m, nome).barras:
            if cb.barra in slot_de:
                ent.append((slot_de[cb.barra], k, cb.direcao, cb.trechos))
    if com_peso:
        for f, L, q in pesos:
            if f in slot_de:
                ent.append((slot_de[f], len(nomes), GRAVIDADE, [(0.0, L, q, q)]))
    return ML._estrutura(pr, ent)


def _molde(m):
    moldes, cache = [], {}
    combo = list(m.combos)[0]
    malha(m, combo, moldes, leve=True, cache=cache)
    return moldes[0][2], cache


@pytest.mark.parametrize("nome", sorted(MODELOS))
def test_blocos_iguais_a_lista_unica(nome):
    m = MODELOS[nome]()
    molde, cache = _molde(m)
    pesos = cache.get("pesos") or []
    pats = list(m.padroes)
    casos = [tuple(pats), tuple(pats[::-1]), (pats[0], pats[0]), (pats[-1],)]
    for nomes in casos:
        for com_peso in (True, False):
            pr = ML.preparo(molde)
            pr.pop("estruturas", None)
            novo = ML.estrutura_casos(pr, m, nomes, com_peso, pesos)
            velho = _antes(pr, m, nomes, com_peso, pesos)
            if velho is None:
                assert novo is None
                continue
            assert set(novo) >= set(velho)
            for k in velho:
                assert novo[k].dtype == velho[k].dtype and novo[k].shape == velho[k].shape, k
                assert np.array_equal(np.asarray(novo[k]).view(np.uint8), np.asarray(velho[k]).view(np.uint8)), k


def test_sem_carga_nenhuma():
    m = MG.portico(1)
    molde, _ = _molde(m)
    pr = ML.preparo(molde)
    assert ML._juntar(pr, [None, None]) is None


def test_tempo_folgado():
    m = MG.andaime_grande(12, 4, 10, 6)
    molde, cache = _molde(m)
    pr = ML.preparo(molde)
    pats = tuple(m.padroes)
    ML.estrutura_casos(pr, m, pats, True, cache.get("pesos") or [])
    t0 = time.perf_counter()
    for k in range(1, len(pats)):                       # combinações novas com padrões já vistos: só junta
        ML.estrutura_casos(pr, m, pats[:k], True, cache.get("pesos") or [])
    assert time.perf_counter() - t0 < 30.0              # medido: ~10 ms cada (2 410 barras)
