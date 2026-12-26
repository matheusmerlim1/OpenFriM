"""Rodada 42 de tempo — Cm/Cb do lote com floats do Python: asd89.cm_cb_listas (Cmx, Cmy e Cb da F1.3 de uma vez,
sem arrays de 10 números nem um dict por estação) e aisc360_16.pares (o cb da AISC 360, NBR 8800 e composto com
floats em vez de np.float64 um a um). Os mesmos números de cm_eixos/_cb_asd/cb com as fatias numpy, bit a bit —
estações fora de ordem, x repetido, momentos nulos, NaN — e a verificação ASD 89/API do galpão igual à feita com as
funções de antes. Depois, asd89.cm_cb_segmento: os extremos de todas as barras da combinação de uma vez
(lote.Combo.extremos, numpy só com abs/max/comparação) — os mesmos números de cm_cb_listas. Galpão sintético 2 538
barras com KL global, ASD 89: kl_global_lote.escolher 0,405 → 0,285 → 0,241 s."""
import math

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.normas import asd89 as A
from nucleo.normas import aisc360_16 as S
from nucleo.normas.lote import Combo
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
    orig = A.cm_cb_segmento
    monkeypatch.setattr(A, "cm_cb_segmento", lambda *a: (chamadas.append(1), orig(*a))[1])
    novo = proj.verificar_aisc("1a", motor="interno")
    assert chamadas and all(c == 1 for c in chamadas)
    monkeypatch.setattr(A, "cm_cb_segmento", lambda *a: None)       # sem os extremos: as contas de antes da r42
    monkeypatch.setattr(A, "cm_cb_listas", lambda *a: (chamadas.append(0), _ref_cm_cb(*a))[1])
    proj.sap.verificacao["Cm"] = "0.85"              # mesma conta, outra chave: calcula de novo
    proj.atualizar()
    velho = proj.verificar_aisc("1a", motor="interno")
    assert 0 in chamadas, "a 2ª verificação não foi calculada"
    assert novo and novo.keys() == velho.keys()
    assert {f: repr(r) for f, r in novo.items()} == {f: repr(r) for f, r in velho.items()}


def _combo(segs):
    cd = object.__new__(Combo)
    xs, m3, m2, ini = [], [], [], []
    for x, a, b in segs:
        ini.append(len(xs))
        xs += list(x)
        m3 += list(a)
        m2 += list(b)
    cd.xs, cd.M3, cd.M2 = np.array(xs), np.array(m3), np.array(m2)
    cd.ini = np.array(ini)
    cd.fim = np.r_[cd.ini[1:], len(xs)].astype(int)
    cd._ext = None
    return cd


def test_extremos_da_combinacao_iguais():
    segs = [s for s in _segmentos(3000, 11) if (np.diff(s[0]) >= 0).all()]
    cd = _combo(segs)
    assert cd.extremos() is not None
    usados = 0
    for k, (xs, m3, m2) in enumerate(segs):
        for cm, com_cb in ((0.85, True), (0.6, False)):
            t = A.cm_cb_segmento((cd, k), cm, com_cb)
            if t is None:
                assert np.isnan(np.r_[m3, m2]).any()
                continue
            usados += 1
            assert list(map(_hex, t)) == list(map(_hex, A.cm_cb_listas(xs, m3, m2, cm, com_cb))), k
    assert usados > 4000
    fora = _combo([(np.array([0.0, 2.0, 1.0]), np.ones(3), np.ones(3))] + segs[:5])
    assert fora.extremos() is None and A.cm_cb_segmento((fora, 1), 0.85, True) is None


def test_extremos_de_outro_m3_calculados_de_novo():
    """A sobrecarga alternada copia a Combo e troca o M3 (copy.copy): os extremos guardados não servem à cópia."""
    import copy
    segs = [s for s in _segmentos(50, 5) if (np.diff(s[0]) >= 0).all() and not np.isnan(s[1]).any()]
    cd = _combo(segs)
    assert cd.extremos() is not None
    novo = copy.copy(cd)
    novo.M3 = cd.M3 * -3.0 + 1.0
    for k, (xs, m3, m2) in enumerate(segs):
        ref = A.cm_cb_listas(xs, m3 * -3.0 + 1.0, m2, 0.85, True)
        assert list(map(_hex, A.cm_cb_segmento((novo, k), 0.85, True))) == list(map(_hex, ref))
