"""Tubo retangular (Box/Tube, nucleo.normas.aisc_tubo_ret) no lote numpy da norma (rodada 27 de tempo, 24/dez): a
linha da AISC 360 ganha Vc2, Vc3 e Tc e razoes_lote faz a H3-6 com os esforços cortantes e a torção da estação.
O resultado de cada barra tem de ser o MESMO (bit a bit) da verificar_barra com todas as estações, em perfis I, U,
tubo e tubo retangular misturados, com torção significativa, NaN, empates, AISC 360 ASD/LRFD e DNV-OS-C101."""
import math
import time

import numpy as np
import pytest

from nucleo.edicao.secoes import _box
from nucleo.normas import NORMAS
from nucleo.normas import aisc360_16 as A
from nucleo.normas import lote as LT
from testes.test_tempo_norma_lote import _iguais, _modelo

BOX = {"B1": (100, 100, 5, 5), "B2": (200, 100, 4, 4), "B3": (300, 150, 3, 3), "B4": (150, 250, 6, 2.5)}


def _com_box(nb, ncomb, seed, so_box=False, torcao=4.0):
    sap, combos = _modelo(nb, ncomb, seed)
    for k, (d, bf, tf, tw) in BOX.items():
        sap.secoes[k] = _box(k, "A36", d, bf, tf, tw)
    rng = np.random.default_rng(seed + 100)
    for f, b in sap.barras.items():
        if so_box or rng.random() < 0.5:
            b["secao"] = list(BOX)[f % len(BOX)]
    for _, _, c in combos:
        c["T"] = c["T"] * torcao
        c["T"][::17] = np.nan if seed % 2 else 0.0
    return sap, combos


def _sem_lote(sap, combos, norma, metodo):
    """verificar_modelo com a norma inteira em toda barra (lote desligado): a referência."""
    guardado = NORMAS[norma].get("lote")
    NORMAS[norma]["lote"] = (None, None)
    try:
        return LT.verificar_modelo(sap, [LT.Combo(n, e, c) for n, e, c in combos], norma, metodo, {})
    finally:
        NORMAS[norma]["lote"] = guardado


CASOS = [(n, m) for n in ("AISC 360-16", "AISC 360-22", "DNV-OS-C101 (LRFD)") for m in NORMAS[n]["metodos"]]


@pytest.mark.parametrize("norma,metodo", CASOS)
@pytest.mark.parametrize("seed,ncomb", [(1, 5), (2, 4), (3, 1)])
def test_box_no_lote_igual_a_verificar_barra(norma, metodo, seed, ncomb):
    sap, combos = _com_box(160, ncomb, seed)
    a = _sem_lote(sap, combos, norma, metodo)
    b = LT.verificar_modelo(sap, [LT.Combo(n, e, c) for n, e, c in combos], norma, metodo, {})
    assert a.keys() == b.keys() and a
    for f in a:
        assert _iguais(a[f], b[f]), (f, a[f], b[f])
    eqs = {r["eq"] for f, r in a.items() if sap.barras[f]["secao"] in BOX}
    if ncomb > 1:
        assert "H3-6" in eqs and eqs - {"H3-6"}, eqs        # o caso com e sem torção significativa


def test_box_tem_linha_do_lote():
    """O tubo retangular não vai mais pela norma inteira: a linha traz Vc2, Vc3, Tc finitos; as outras formas, ∞."""
    sap, _ = _com_box(4, 1, 1)
    from nucleo.normas.aisc360_16 import Secao
    from nucleo.sap.props_sap import de_projeto
    box = A.preparar_lote(Secao.do_sap(de_projeto(sap.secoes["B1"], "B1")), 2e5, 0.3, 250.0, 3000.0, "ASD")
    assert box is not None and box[1] is None and len(box[0]) == 15 and all(map(math.isfinite, box[0][12:]))
    tubo = A.preparar_lote(Secao.do_sap(de_projeto(sap.secoes["Pipe50XXS"], "P")), 2e5, 0.3, 250.0, 3000.0, "ASD")
    assert tubo[0][12:] == A.SEM_TORCAO


@pytest.mark.filterwarnings("ignore::RuntimeWarning")
def test_box_divisor_nulo_vai_pela_norma_inteira():
    """Mcy = 0 (Z22 nulo da biblioteca): sem linha no lote, a barra vai pela norma inteira — o mesmo resultado."""
    sap, combos = _com_box(20, 3, 4, so_box=True)
    sap.secoes["B1"] = dict(sap.secoes["B1"], Z22=0.0, S22Left=0.0, S22Right=0.0, FromFile=True)
    a = _sem_lote(sap, combos, "AISC 360-16", "ASD")
    b = LT.verificar_modelo(sap, [LT.Combo(n, e, c) for n, e, c in combos], "AISC 360-16", "ASD", {})
    assert a.keys() == b.keys() and all(_iguais(a[f], b[f]) for f in a)


def test_tempo_box_lote_mais_rapido():
    """Limite folgado: com o lote, 3 000 tubos retangulares × 24 combinações bem mais rápido que a norma inteira."""
    sap, combos = _com_box(3000, 24, 7, so_box=True)
    ta = tn = 1e9
    for _ in range(2):
        t = time.perf_counter()
        a = _sem_lote(sap, combos, "AISC 360-16", "LRFD")
        ta = min(ta, time.perf_counter() - t)
        t = time.perf_counter()
        b = LT.verificar_modelo(sap, [LT.Combo(n, e, c) for n, e, c in combos], "AISC 360-16", "LRFD", {})
        tn = min(tn, time.perf_counter() - t)
    assert all(_iguais(a[f], b[f]) for f in a)
    assert tn < 0.6 * ta, (tn, ta)
