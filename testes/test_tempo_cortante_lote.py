"""Cortante das barras de concreto em lote (rodada 5 de tempo, 23/dez — nucleo.concreto.cortante_lote): todas as
combinações da barra de uma vez e norma.cortante por (espaçamento, sinal de N). Conferido contra o laço de antes
(verificacao._cortante, combinação a combinação): razões iguais bit a bit e a mesma governante (empates, V = 0,
espaçamento das pontas, seção circular, NBR 6118 e ACI 318). Prédio de concreto de 2 076 barras e 17 combinações:
verificação ~7,9 → ~5 s."""
import time

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.concreto import armadura as AR
from nucleo.concreto import materiais as MA
from nucleo.concreto import secoes as SC
from nucleo.concreto import verificacao as VE
from nucleo.concreto.cortante_lote import cortantes
from nucleo.concreto.normas import NORMAS


def _ctx(forma, elemento, nm, s_ext=0.0):
    m = M.novo_modelo()
    mat = MA.garantir_concreto(m, 30)
    dims = (500, 500) if forma == "Circle" else (300, 500)
    SC.criar(m, "S", forma, *dims, mat, AR.padrao(elemento))
    if s_ext:
        m.secoes["S"]["Concreto"].setdefault("estribo", {}).update(s_ext=s_ext, L_ext=600.0)
    return VE.curvas(m.secoes["S"], m, nm)["ctx"]


def _pre(r, n_combos, L):
    out = []
    for c in range(n_combos):
        k = int(r.integers(1, 12))
        xs = np.sort(r.uniform(0, L, k))
        V2, V3 = r.normal(0, 8e4, k).round(-3), r.normal(0, 5e4, k).round(-3)
        V2[r.uniform(size=k) < 0.2] = 0.0
        if k > 2:
            V2[1] = V2[2] = abs(V2[0])                       # empates
        N = r.normal(0, 3e5, k)
        N[r.uniform(size=k) < 0.2] = 0.0
        out.append((None, xs, N, None, None, V2, V3, None, ""))
    return out


@pytest.mark.parametrize("forma,elemento,s_ext", [("Rectangular", "pilar", 0.0), ("Rectangular", "viga", 75.0),
                                                   ("Circle", "pilar", 100.0)])
@pytest.mark.parametrize("norma", sorted(NORMAS))
def test_igual_ao_laco(forma, elemento, s_ext, norma):
    nm = NORMAS[norma]
    ctx = _ctx(forma, elemento, nm, s_ext)
    r = np.random.default_rng(hash((forma, elemento, norma)) % 2 ** 32)
    for _ in range(15):
        L = float(r.uniform(1000, 6000))
        pre = _pre(r, int(r.integers(1, 8)), L)
        novo = cortantes(ctx, nm, pre, L)
        for p, (rn, inn) in zip(pre, novo):
            rv, iv = VE._cortante(ctx, nm, p[5], p[6], p[2], p[1], L)
            assert np.array_equal(rv, rn)
            assert iv == inn


def test_tempo_folgado():
    nm = NORMAS[sorted(NORMAS)[0]]
    ctx = _ctx("Rectangular", "pilar", nm, 75.0)
    r = np.random.default_rng(5)
    pres = [_pre(r, 17, 3000.0) for _ in range(300)]
    t0 = time.perf_counter()
    for pre in pres:
        cortantes(ctx, nm, pre, 3000.0)
    assert time.perf_counter() - t0 < 30.0             # medido: ~0,2 s (o laço: ~2 s)


def _razao_antiga(curvas, N, Ms):
    from nucleo.concreto.interacao import momento_resistente
    N = np.asarray(N, float)
    Ms = [np.asarray(m, float) for m in Ms]

    def g(lam):
        tot = np.zeros_like(N)
        for (cp, cn), Mi in zip(curvas, Ms):
            Mr = np.where(Mi >= 0, momento_resistente(cp, lam * N), momento_resistente(cn, lam * N))
            dem = lam * np.abs(Mi)
            fora = (lam * N < cp["Nmin"] - 1e-9) | (lam * N > cp["Nmax"] + 1e-9)
            with np.errstate(divide="ignore", invalid="ignore"):
                q = np.where(dem <= 0, 0.0, np.where(Mr > 0, dem / Mr, np.inf))
            tot = tot + np.where(fora, np.inf, q)
        return tot
    lo, hi = np.full(N.shape, 1e-6), np.full(N.shape, 1e6)
    for _ in range(70):
        mid = np.sqrt(lo * hi)
        ok = g(mid) <= 1.0
        lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
    nulo = (N == 0) & np.all([Mi == 0 for Mi in Ms], axis=0) if Ms else (N == 0)
    return np.where(nulo, 0.0, 1.0 / lo)


@pytest.mark.parametrize("norma", sorted(NORMAS))
def test_razao_radial_so_na_curva_do_lado_igual_a_antiga(norma):
    """23/dez: cada estação só na curva N–M do lado do seu momento (eram as duas e np.where) — bit a bit."""
    from nucleo.concreto import interacao as I
    nm = NORMAS[norma]
    m = M.novo_modelo()
    mat = MA.garantir_concreto(m, 30)
    SC.criar(m, "S", "Rectangular", 300, 500, mat, AR.padrao("viga"))
    cv = VE.curvas(m.secoes["S"], m, nm)
    r = np.random.default_rng(11)
    N = np.r_[r.normal(0, 8e5, 400), 0.0, 0.0]
    M3, M2 = np.r_[r.normal(0, 8e7, 400), 0.0, -0.0], np.r_[r.normal(0, 3e7, 400), 0.0, 0.0]
    M3[:20] = 0.0
    curvas = [cv["3"], cv["2"]]
    assert np.array_equal(I.razao_radial(curvas, N, [M3, M2]), _razao_antiga(curvas, N, [M3, M2]))
