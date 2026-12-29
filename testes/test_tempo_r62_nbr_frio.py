"""Tempo r62 (1): verificação NBR 8800 + NBR 14762 com KL pela flambagem global (laço barra × combinação) —
a cúbica da flexo-torção com np.convolve (= np.polymul sem o poly1d) e as cópias da Secao (k da combinação, dados de
formado a frio) sem o __init__ do dataclasses.replace. Os mesmos números, bit a bit."""
import random
from dataclasses import fields, replace

import numpy as np

from nucleo.normas import composto_elastico as CE, nbr14762 as N
from nucleo.normas.aisc360_16 import Secao
from nucleo.normas.kl_global_lote import _com_k
from testes.cronometro import mais_rapida


def _cubica_antiga(N1, N2, Nez, s1, s2, r02):
    P = np.polymul(np.polymul([1, -N1], [1, -N2]), [1, -Nez])
    return np.polysub(P, np.polymul([1, 0, 0], np.polyadd(np.multiply([1, -N1], (s1 ** 2) / r02),
                                                          np.multiply([1, -N2], (s2 ** 2) / r02))))


def _cubica_nova(N1, N2, Nez, s1, s2, r02):
    P = np.convolve(np.convolve([1, -N1], [1, -N2]), [1, -Nez])
    return np.polysub(P, np.convolve([1, 0, 0], np.polyadd(np.multiply([1, -N1], (s1 ** 2) / r02),
                                                           np.multiply([1, -N2], (s2 ** 2) / r02))))


def test_cubica_igual_bit_a_bit():
    rnd = random.Random(62)
    for _ in range(500):
        a = [rnd.uniform(1e2, 1e7) for _ in range(3)] + [rnd.uniform(-80, 80) for _ in range(2)] + \
            [rnd.uniform(1e2, 1e5)]
        assert np.array_equal(_cubica_antiga(*a), _cubica_nova(*a))


def _u():
    return Secao("U 4", "Channel", d=101.6, bf=50.8, tf=3.175, tw=3.175, A=630.0, Ix=1.0e6, Iy=1.6e5, J=2100.0,
                 Cw=3.0e8, Sx=2.0e4, Sy=4.5e3, Zx=2.4e4, Zy=8.0e3, xo=19.0)


def _iguais(a, b):
    return type(a) is type(b) and all(getattr(a, f.name) == getattr(b, f.name) for f in fields(a)) and \
        set(vars(a)) == set(vars(b))


def test_copias_iguais_ao_replace():
    sec = _u()
    k = {"kx": 0.73, "ky": 1.4, "kz": 0.9}
    assert _iguais(_com_k(sec, k), replace(sec, kx=0.73, ky=1.4, kz=0.9))
    sf = N.secao_frio(sec)
    assert _iguais(sf, replace(sec, composto=N._dados_aberto(sec)))
    assert sec.composto is None and sf.composto["formado_frio"]
    sf2 = N.secao_frio(sf)
    assert _iguais(sf2, replace(sf, composto={**sf.composto, "formado_frio": True})) and sf2.composto is not sf.composto


def test_ne_mesmo_resultado_e_mais_rapido():
    sec = N.secao_frio(_u())
    G = 200000 / 2.6
    for L in (800.0, 1500.0, 3200.0):
        CE._NE.clear()
        ne = CE.ne(sec, 200000.0, G, L, L * 0.7, L, -19.0, 0.0)
        assert ne == CE._ne(sec, 200000.0, G, L, L * 0.7, L, -19.0, 0.0)
    args = (1.2e6, 3.4e5, 7.7e5, 12.0, 30.0, 900.0)
    mais_rapida(lambda: [_cubica_nova(*args) for _ in range(300)], lambda: [_cubica_antiga(*args) for _ in range(300)])
    mais_rapida(lambda: [_com_k(sec, {"kx": 1.0, "ky": 1.0, "kz": 1.0}) for _ in range(300)],
                lambda: [replace(sec, kx=1.0, ky=1.0, kz=1.0) for _ in range(300)])


def _ambas_antiga(sec, E, nu, Fy, L, estacoes, metodo=""):
    from nucleo.normas import composto as C, nbr8800
    r88 = nbr8800.verificar_barra(sec, E, nu, Fy, L, estacoes, metodo)
    r14 = N.verificar_barra(sec, E, nu, Fy, L, estacoes, metodo)
    r = r14 if r14.razao > r88.razao else r88
    r.detalhes = {**(r.detalhes or {}), "razoes_normas": {C.N8800: r88.razao, C.N14762: r14.razao},
                  "norma_governante": C.N14762 if r is r14 else C.N8800}
    return r


def test_ambas_secao_frio_uma_vez_mesmo_resultado(monkeypatch):
    """verificar_ambas faz a Secao de formado a frio 1× (antes: 1× para saber se é frio e outra na verificar_barra)."""
    sec = _u()
    rnd = random.Random(7)
    for _ in range(30):
        est = {"C1": [{"x": x, "P": rnd.uniform(-9e4, 3e4), "M2": rnd.uniform(-2e5, 2e5), "M3": rnd.uniform(-2e6, 2e6),
                       "V2": 0.0, "V3": 0.0, "T": 0.0} for x in (0.0, 600.0, 1200.0)]}
        assert repr(N.verificar_ambas(sec, 2e5, 0.3, 250.0, 1200.0, est)) == \
            repr(_ambas_antiga(sec, 2e5, 0.3, 250.0, 1200.0, est))
    n = []
    orig = N._dados_aberto
    monkeypatch.setattr(N, "_dados_aberto", lambda s: (n.append(1), orig(s))[1])
    N.verificar_ambas(sec, 2e5, 0.3, 250.0, 1200.0, est)
    assert len(n) == 1
