"""Rodada 42 de tempo — Cm/Cb do lote com floats do Python: asd89.cm_cb_listas (Cmx, Cmy e Cb da F1.3 de uma vez,
sem arrays de 10 números nem um dict por estação) e aisc360_16.pares (o cb da AISC 360, NBR 8800 e composto com
floats em vez de np.float64 um a um). Os mesmos números de cm_eixos/_cb_asd/cb com as fatias numpy, bit a bit —
estações fora de ordem, x repetido, momentos nulos, NaN — e a verificação ASD 89/API do galpão igual à feita com as
funções de antes. Galpão sintético 2 538 barras com KL global, ASD 89: kl_global_lote.escolher 0,405 → 0,285 s."""
import math

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.normas import asd89 as A
from nucleo.normas import aisc360_16 as S
from nucleo.projeto import Projeto
from testes.modelos_galpao import galpao


def _segmentos(n=4000, seed=7):
    rng = np.random.default_rng(seed)
    for k in range(n):
        m = int(rng.integers(1, 12))
        xs = np.sort(rng.uniform(0, 5000, m))
        if k % 5 == 0:
            xs = rng.permutation(xs)                 # fora de ordem
        if k % 7 == 0 and m > 2:
            xs[1] = xs[0]                            # x repetido (ordenação estável)
        m3 = rng.standard_normal(m) * 10 ** rng.uniform(-8, 8)
        m2 = rng.standard_normal(m) * 10 ** rng.uniform(-8, 8)
        if k % 6 == 0:
            m3[[0, -1]] = 0.0                        # pontas sem momento: Cm = 1
        if k % 11 == 0:
            m2[:] = 0.0
        if k % 13 == 0:
            m3[0] = 1e-12                            # limiar 1e-6
        if k % 97 == 0:
            m3[m // 2] = math.nan
        yield xs, m3, m2


def _hex(v):
    return None if v is None else float(v).hex()


def test_cm_cb_iguais_bit_a_bit():
    for xs, m3, m2 in _segmentos():
        for cm in (0.85, 0.6):
            ref = A.cm_eixos(xs, m3, m2, cm) + (A._cb_asd([{"x": x, "M3": m} for x, m in zip(xs, m3)]),)
            novo = A.cm_cb_listas(xs, m3, m2, cm, True)
            assert list(map(_hex, novo)) == list(map(_hex, ref)), (xs, m3, m2)
            assert A.cm_cb_listas(xs, m3, m2, cm, False)[:2] == novo[:2]
            assert A.cm_cb_listas(xs, m3, m2, cm, False)[2] is None


def test_cb_pares_igual():
    for xs, m3, _ in _segmentos(2000, 3):
        if np.isnan(m3).any():
            continue
        L = float(xs.max()) or 1.0
        assert _hex(S.cb(S.pares(xs, m3), L)) == _hex(S.cb(list(zip(xs, m3)), L))
    assert S.pares([1.0, 2.0], [3.0, 4.0]) == [(1.0, 3.0), (2.0, 4.0)]


def _ref_cm_cb(xs, m3s, m2s, cm, com_cb):
    """A conta de antes da r42 (cm_eixos com as fatias e _cb_asd com um dict por estação)."""
    cmx, cmy = A.cm_eixos(xs, m3s, m2s, cm)
    return cmx, cmy, (A._cb_asd([{"x": x, "M3": m} for x, m in zip(xs, m3s)]) if com_cb else None)


@pytest.mark.parametrize("norma", ["AISC ASD 1989", "API RP 2A-WSD"])
def test_verificacao_igual_a_de_antes(tmp_path, monkeypatch, norma):
    m = galpao(3, 8, n_combos=5, n_strength=5)
    m.verificacao = {"Norma": norma, "KLGlobal": "Yes"}
    proj = Projeto.abrir(str(M.escrever_s2k(m, tmp_path / "g.$2k")), tmp_path / "trab")
    chamadas = []
    orig = A.cm_cb_listas
    monkeypatch.setattr(A, "cm_cb_listas", lambda *a: (chamadas.append(1), orig(*a))[1])
    novo = proj.verificar_aisc("1a", motor="interno")
    assert chamadas
    monkeypatch.setattr(A, "cm_cb_listas", lambda *a: (chamadas.append(0), _ref_cm_cb(*a))[1])
    proj.sap.verificacao["Cm"] = "0.85"              # mesma conta, outra chave: calcula de novo
    proj.atualizar()
    velho = proj.verificar_aisc("1a", motor="interno")
    assert 0 in chamadas, "a 2ª verificação não foi calculada"
    assert novo and novo.keys() == velho.keys()
    assert {f: repr(r) for f, r in novo.items()} == {f: repr(r) for f, r in velho.items()}
