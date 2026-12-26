"""Erros 17 (4): área efetiva da NBR 14762 (9.2.2) e Qa da NBR 8800 (F.3) contavam UMA parede de cada tipo — a lista
de paredes (nucleo/normas/composto_elastico.paredes) tem uma mesa da U, uma meia-mesa do I e uma parede de cada lado
do caixão. Na compressão a perda de largura de todas entra: na U de mesas esbeltas a área efetiva ficava maior que a
real (contra a segurança). Agora cada parede leva n (2 mesas da U/T, 4 meias-mesas do I, 2 + 2 paredes do caixão) e a
compressão (e o Qa do caixão) contam todas; a flexão (Wef = W·Aef/A) uma de cada (I: duas meias-mesas, erros-18).
Paredes não esbeltas (galpão: U 4 x 1/8 e U 3 x 1/8, λp ≤ 0,6 com σ = χ·fy) não mudam. Conta à mão independente."""
import math

import pytest

from nucleo.normas import composto_elastico as CE, nbr14762
from nucleo.normas.aisc360_16 import Secao
from nucleo.trelica_perfis import secao_parametrica

E, FY = 200000.0, 250.0


def _bef(b, t, k, sig):
    lp = b / t / (0.95 * math.sqrt(k * E / sig))
    return b * (1 - 0.22 / lp) / lp if lp > 0.673 else b


def test_u_mesas_esbeltas_na_compressao():
    s = secao_parametrica('U 6"x3"x1/16"', "A36")
    sec = Secao.do_sap(s)
    est = {"C": [{"x": x, "P": -10e3, "M2": 0.0, "M3": 0.0} for x in (0.0, 750.0, 1500.0)]}
    d = nbr14762.verificar_barra(sec, E, 0.3, FY, 1500, est).detalhes["compressao"]
    sig = d["chi"] * FY
    bf, dd, t, A = s["t2"], s["t3"], s["tf"], s["Area"]
    Aef = A - 2 * (bf - _bef(bf, t, 0.43, sig)) * t - (dd - 2 * t - _bef(dd - 2 * t, t, 4.0, sig)) * t
    assert Aef < A - (bf - _bef(bf, t, 0.43, sig)) * t        # a 2ª mesa conta
    assert d["Aef"] == pytest.approx(Aef, rel=1e-4)            # (paredes com b e t arredondados a 0,001 mm)
    assert -nbr14762.verificar_barra(sec, E, 0.3, FY, 1500, est).detalhes["Pc"] == pytest.approx(
        d["chi"] * Aef * FY / 1.20, rel=1e-4)


def test_galpao_u_sem_parede_esbelta_nao_muda():
    for nome in ('U 3"x1.1/2"x1/8"', 'U 4"x1.1/2"x1/8"'):
        s = secao_parametrica(nome, "A36")
        sec = Secao.do_sap(s)
        par = nbr14762.secao_frio(sec).composto["paredes"]
        assert CE.area_efetiva_14762(par, s["Area"], E, FY * 0.9, todas=True) == s["Area"]


def test_qa_do_caixao_com_as_quatro_paredes():
    par = CE.paredes([{"Shape": "Box", "t3": 300.0, "t2": 300.0, "tf": 3.0, "tw": 3.0}])
    assert [p.get("n") for p in par] == [2, 2]
    A = 4 * 297.0 * 3.0
    r = math.sqrt(E / FY)
    b, t = 300.0 - 9.0, 3.0
    bef = min(1.92 * t * r * (1 - 0.38 / (b / t) * r), b)
    Q, _ = CE.fator_q_8800(par, A, E, FY)
    assert Q == pytest.approx((A - 4 * (b - bef) * t) / A, rel=1e-12)


def test_flexao_continua_com_uma_parede_de_cada():
    par = CE.paredes([{"Shape": "Channel", "t3": 152.4, "t2": 76.2, "tf": 1.5875, "tw": 1.5875}])
    A = 2 * 76.2 * 1.5875 + (152.4 - 2 * 1.5875) * 1.5875
    uma = CE.area_efetiva_14762(par, A, E, FY)
    todas = CE.area_efetiva_14762(par, A, E, FY, todas=True)
    perda_mesa = (76.2 - _bef(76.2, 1.5875, 0.43, FY)) * 1.5875
    assert uma - todas == pytest.approx(perda_mesa, rel=1e-3)
