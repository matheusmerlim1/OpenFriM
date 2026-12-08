"""Normas de verificação: NBR 8800:2008, AISC ASD 1989, API RP 2A-WSD e a escolha da norma no modelo."""
import math

import pytest

from nucleo import modelador as M
from nucleo.normas import NORMAS, asd89, nbr8800
from nucleo.normas import aisc360_16 as A
from nucleo.normas.aisc360_16 import Secao

E, NU, FY = 200000.0, 0.3, 345.0
G = E / (2 * (1 + NU))


def _sec(perfil):
    return Secao.do_sap(M.secao_catalogo(perfil, "A36"))


def _est(P=0.0, M3=0.0, M2=0.0, L=3000.0, n=5):
    return {"C": [{"x": L * k / (n - 1), "P": P, "V2": 0, "V3": 0, "T": 0, "M2": M2, "M3": M3} for k in range(n)]}


@pytest.mark.parametrize("L", [500.0, 3000.0, 6000.0, 12000.0])
def test_nbr_compressao_igual_a_aisc_sem_flambagem_local(L):
    """5.3.3 (χ = 0,658^λ0², 0,877/λ0²) e Anexo E coincidem com E3/E4 da AISC 360 quando Q = 1 (alma e mesa
    compactas: W200X46.1, h/tw = 25 < 1,49·√(E/fy) = 35,9)."""
    s = _sec("W200X46.1")
    Nrd, d = nbr8800.compressao(s, E, G, FY, L, 1.10)
    Pn, _ = A.compressao(s, E, G, FY, L)
    assert d["Q"] == pytest.approx(1.0)
    assert Nrd * 1.10 == pytest.approx(Pn, rel=1e-6)


def test_nbr_viga_curta_plastifica_e_viga_longa_flt_elastica():
    s = _sec("W250X32.7")
    Mrd, d = nbr8800.flexao_x(s, E, G, FY, 300.0, 1.0, 1.10)          # Lb < λp·ry
    assert Mrd == pytest.approx(min(s.Zx * FY, 1.5 * s.Sx * FY) / 1.10, rel=1e-9)
    Lb = 15000.0                                                         # Lb ≫ λr·ry → Mcr da nota 1
    Mrd, d = nbr8800.flexao_x(s, E, G, FY, Lb, 1.0, 1.10)
    classico = math.pi / Lb * math.sqrt(E * s.Iy * G * s.J + (math.pi * E / Lb) ** 2 * s.Iy * s.Cw)
    assert d["eq"] == "G.2.1 FLT" and Mrd * 1.10 == pytest.approx(classico, rel=0.01)


def test_nbr_interacao_5_5_1_2():
    s = _sec("W250X32.7")
    L = 3000.0
    Nc, _ = nbr8800.compressao(s, E, G, FY, L, 1.10)
    Mx, _ = nbr8800.flexao_x(s, E, G, FY, L, 1.0, 1.10)
    r = nbr8800.verificar_barra(s, E, NU, FY, L, _est(P=-0.5 * Nc, M3=0.3 * Mx, L=L))
    assert r.tipo == "5.5.1.2 a)" and r.razao == pytest.approx(0.5 + 8 / 9 * 0.3, rel=1e-6)
    r = nbr8800.verificar_barra(s, E, NU, FY, L, _est(P=-0.1 * Nc, M3=0.3 * Mx, L=L))
    assert r.tipo == "5.5.1.2 b)" and r.razao == pytest.approx(0.05 + 0.3, rel=1e-6)
    r = nbr8800.verificar_barra(s, E, NU, FY, L, _est(P=-0.1 * Nc, M3=0.3 * Mx, L=L), "Excepcionais (γa1 = 1,00)")
    assert r.razao == pytest.approx((0.05 + 0.3) / 1.10, rel=1e-6)


def test_nbr_tubo_q_e_flexao_g27():
    s = _sec("Pipe100STD")
    dt = s.d / s.tw
    assert dt <= 0.11 * E / FY
    assert nbr8800.fator_q(s, E, FY, 1.0)[0] == 1.0
    Mrd, d = nbr8800.flexao_x(s, E, G, FY, 3000, 1.0, 1.10)
    assert d["eq"] == "G.2.7 b)" and Mrd == pytest.approx(min(s.Zx * FY, 1.5 * s.Sx * FY) / 1.10)


def test_asd89_fa_e2_e_fb_f1():
    Cc = math.sqrt(2 * math.pi**2 * E / FY)
    assert asd89.fa_aisc(E, FY, 1e-6)[0] == pytest.approx(0.6 * FY, rel=1e-6)          # Kl/r → 0: Fy/(5/3)
    a, _ = asd89.fa_aisc(E, FY, Cc - 1e-6)
    b, eq = asd89.fa_aisc(E, FY, Cc + 1e-6)
    assert eq == "E2-2" and a == pytest.approx(b, rel=1e-4)                             # contínua em Cc
    s = _sec("W250X32.7")
    Fb, eq = asd89.fb_x_asd(s, E, FY, 500.0, 1.0)
    assert (Fb, eq) == (pytest.approx(0.66 * FY), "F1-1")
    Fb, eq = asd89.fb_x_asd(s, E, FY, 9000.0, 1.0)
    assert Fb < 0.6 * FY and eq in ("F1-6/F1-7", "F1-8")


def test_asd89_tracao_e_acrescimo_um_terco():
    s = _sec("W250X32.7")
    P = 0.5 * 0.6 * FY * s.A
    r = asd89.verificar_barra(s, E, NU, FY, 3000, _est(P=P))
    assert r.tipo == "H2-1" and r.razao == pytest.approx(0.5)
    r = asd89.verificar_barra(s, E, NU, FY, 3000, _est(P=P), combos_13={"C"})
    assert r.razao == pytest.approx(0.5 * 3 / 4) and r.detalhes["acrescimo_1_3"]


def test_api_tubo_fb_pela_razao_dt_e_interacao():
    s = _sec("Pipe100STD")
    fy = 240.0
    assert s.d / s.tw <= 10340 / fy
    fy_ef, Fb, eq = asd89.tubo_api(s, E, fy)
    assert (fy_ef, eq) == (fy, "6.6") and Fb == pytest.approx(0.75 * fy)
    grande = Secao("D/t 80", "Pipe", d=1600, tw=20, A=math.pi * 1580 * 20, Ix=1, Iy=1, Sx=1, Zx=1)
    fy_ef, _, eq = asd89.tubo_api(grande, E, 345.0)
    assert fy_ef < 345.0 and eq == "6.8"            # D/t > 60: Fxc < Fy (6.5); D/t > 20 680/Fy → (6.8)
    L = 3000.0
    Fa, _ = asd89.fa_aisc(E, fy, L / s.rx)
    r = asd89.verificar_barra(s, E, NU, fy, L, _est(P=-0.1 * Fa * s.A, M3=0.2 * Fb * s.Sx, L=L), api=True)
    assert r.tipo == "6.22" and r.razao == pytest.approx(0.3, rel=1e-6)


def test_norma_gravada_no_s2k_e_usada_na_verificacao(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.projeto import Projeto
    m = M.novo_modelo()
    m.secoes["W250X32.7"] = M.secao_catalogo("W250X32.7", "A36")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 6000, 0, 0)
    M.adicionar_barra(m, a, b, "W250X32.7")
    M.definir_apoio(m, a, M.APOIOS["Rótula (fixo)"])
    M.definir_apoio(m, b, M.APOIOS["Garfo (U1 U2 U3 R1)"])
    M.carga_distribuida(m, "DEAD", 1, "Gravity", 5.0)
    m.combos["C1"] = {"casos": [("DEAD", 1.4)], "aco": "Strength"}
    razoes = {}
    for n in NORMAS:
        m.verificacao = {"Norma": n, "Combos13": "", "Cm": "0.85"}
        arq = M.escrever_s2k(m, tmp_path / f"{n.replace(':', '')}.$2k")
        assert ler_sap(arq).verificacao["Norma"] == n
        p = Projeto.abrir(arq, tmp_path / n.replace(":", ""))
        r = p.verificar_aisc("1a", motor="interno")[1]
        assert r["norma"] == n
        razoes[n] = r["razao"]
    assert razoes["AISC 360-16"] == pytest.approx(razoes["AISC 360-22"])
    assert all(0.05 < v < 2 for v in razoes.values()), razoes


def test_nbr_alma_esbelta_reduz_q():
    """W250X32.7: h/tw = 39,3 > 1,49·√(E/fy) → Qa < 1 (F.3) em barra curta (σ = χ·fy alto)."""
    s = _sec("W250X32.7")
    _, d = nbr8800.compressao(s, E, G, FY, 500.0, 1.10)
    assert d["Q"] < 1.0
