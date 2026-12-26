"""Erros-18 (26/dez): flexão do perfil composto pela NBR 14762 (9.8.2, Wef = W·Aef/A) com uma parte I — no lado
comprimido há DUAS meias-mesas (eixo forte: as duas da mesa comprimida; eixo fraco: uma de cada mesa) e a área
efetiva da flexão (composto_elastico.area_efetiva_14762 sem "todas") contava uma só, como na U (uma mesa). Com mesa
esbelta o MRd ficava acima do da norma (contra a segurança): I 400 × 250 × 5 × 4 −8,4 %, 200 × 200 × 3 × 3 −11 %
(fy = 250 MPa). U (uma mesa comprimida), cantoneira, tubos e paredes não esbeltas não mudam — o galpão (U 4 x 1/8,
U 3 x 1/8 e tubos) fica igual. Conta à mão independente."""
import math
from dataclasses import replace

import pytest

from nucleo.edicao.secoes import secao_parametrica
from nucleo.normas import composto, composto_elastico as CE
from nucleo.normas.aisc360_16 import Secao

E, G, FY = 200000.0, 200000.0 / 2.6, 250.0


def _bef(b, t, k, sig):
    lp = b / t / (0.95 * math.sqrt(k * E / sig))
    return b * (1 - 0.22 / lp) / lp if lp > 0.673 else b


def _composto_i(d, bf, tf, tw):
    s = secao_parametrica("I", "I", "A36", d, bf, tf, tw)
    s["SectionName"] = "I"
    sec = Secao.do_sap(s)
    cd = {"paredes": CE.paredes([s]), "formado_frio": True, "fechada": False, "celulas": 0, "x0": 0.0, "y0": 0.0,
          "wagner3": 0.0, "wagner2": 0.0}
    return replace(sec, composto=cd)


@pytest.mark.parametrize("dims,antes", [((400, 250, 5, 4), 0.0842), ((200, 200, 3, 3), 0.1114)])
def test_mrd_do_i_com_as_duas_meias_mesas_comprimidas(dims, antes):
    d, bf, tf, tw = dims
    sec = _composto_i(*dims)
    h = d - 2 * tf
    perda_mesa = (bf / 2 - _bef(bf / 2, tf, 0.43, FY)) * tf
    perda_alma = (h - _bef(h, tw, 4.0, FY)) * tw
    Aef = sec.A - 2 * perda_mesa - perda_alma
    for eixo, W in (("3", sec.Sx), ("2", sec.Sy)):
        M, det = composto.flexao(sec, E, G, FY, 10.0, 1.0, eixo, True)       # L curto: sem FLT (χFLT = 1)
        assert det["Wef"] == pytest.approx(W * Aef / sec.A, rel=1e-4), eixo
        assert M == pytest.approx(W * Aef / sec.A * FY / 1.10, rel=1e-4), eixo
        uma = W * (sec.A - perda_mesa - perda_alma) / sec.A * FY / 1.10   # o de antes (uma meia-mesa)
        assert 1 - M / uma == pytest.approx(antes, abs=2e-3)


def test_u_tubo_e_compressao_nao_mudam():
    par = CE.paredes([{"Shape": "Channel", "t3": 152.4, "t2": 76.2, "tf": 1.5875, "tw": 1.5875}])
    assert [CE.n_parede(p, False) for p in par] == [1, 1] and [CE.n_parede(p, True) for p in par] == [2, 1]
    par = CE.paredes([{"Shape": "I/Wide Flange", "t3": 200.0, "t2": 200.0, "tf": 3.0, "tw": 3.0}])
    assert [CE.n_parede(p, False) for p in par] == [2, 1] and [CE.n_parede(p, True) for p in par] == [4, 1]
    par = CE.paredes([{"Shape": "Pipe", "t3": 114.3, "tw": 6.0}, {"Shape": "Box", "t3": 100.0, "t2": 100.0,
                                                                  "tf": 3.0, "tw": 3.0}])
    assert [CE.n_parede(p, False) for p in par] == [1, 1, 1]
