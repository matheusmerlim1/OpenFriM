"""AISC 360-16 da dupla cantoneira (nucleo.normas.aisc_dupla_cantoneira, 19/dez): antes a 2L ("Double Angle") era
analisada mas ficava sem razão. Compressão conferida à mão (E3/E4), tração D2, flexão F9 pelo sinal de M3, a 2L
entrando na verificação do modelo (lote) e o giro por barra da 2LU/2L (Girar perfil) — seção mantida, ângulo novo,
sólido 3D girado, .$2k."""
import math

import numpy as np
import pytest

from nucleo import giro_barra as GB
from nucleo import trelica_perfis as TP
from nucleo.normas import aisc360_16 as A
from nucleo.normas import aisc_dupla_cantoneira as D
from testes.test_trelica_perfis import _rodar

L2 = "2L 38.1x38.1x3.175"
E, NU, FY = 200000.0, 0.3, 250.0


def _sec(nome=L2):
    return A.Secao.do_sap(TP.secao_parametrica(nome, "A36"))


def _est(P=0.0, M3=0.0, M2=0.0, L=500.0):
    return {"C1": [{"x": x, "P": P, "V2": 0.0, "V3": 0.0, "T": 0.0, "M2": M2, "M3": M3} for x in (0.0, L / 2, L)]}


def test_propriedades_da_2L_a_mao():
    """2 L 38,1 × 3,175 costas com costas (g = 0), cantos vivos: A = 2·(2·38,1 − 3,175)·3,175; centroide a 10,698 mm
    da face das abas horizontais; Ix ≈ 64 737 mm⁴, Iy ≈ 117 809 mm⁴ (Steiner, à mão); J = 2 × o J da cantoneira
    como o SAP2000 (Roark, props_sap._cantoneira: 1 508,36 = GetSectProps do SAP2000 26 na 2L 1½"×⅛" + 8) e
    Cw = 2·t³/36·(b'³ + d'³), b' = d' = 36,5125 (erros-10)."""
    s = _sec()
    assert s.A == pytest.approx(463.70875)
    assert s.Ix == pytest.approx(64737, rel=1e-4) and s.Iy == pytest.approx(117809, rel=1e-4)
    assert s.J == pytest.approx(1508.36, rel=1e-5) and s.dis == 0.0
    assert s.Cw == pytest.approx(2 * 3.175 ** 3 / 36 * 2 * 36.5125 ** 3)
    g = D.geometria(s)
    assert g["yc"] == pytest.approx(10.698, abs=1e-3) and g["yo"] == pytest.approx(9.111, abs=1e-3)


def test_compressao_conferida_a_mao_flexo_torcao_governa():
    """L = 500 mm, K = 1. À mão (AISC 360-16 E4, como o SAP2000 — erros-10; antes a E4-2 da 360-10 com Fcry/Fcrz
    e sem Cw): rx = 11,816, ry = 15,939 mm; Fex = 1 102 MPa → Fcrx = 227,36; Fey = 2 006; ro² = 9,111² + (Ix + Iy)/A
    = 476,67; H = 0,82586; G = 76 923; Fez = (π²·E·Cw/L² + G·J)/(A·ro²) = 531,1 (E4-9); Fe = (Fey + Fez)/(2H)·
    [1 − √(1 − 4·Fey·Fez·H/(Fey + Fez)²)] = 501,9 (E4-6) → Fcr = 0,658^(Fy/Fe)·Fy = 202,96 MPa < 227,36 → governa;
    b/t = 12 < 0,45·√(E/Fy)·√(Fy/Fcr) (não esbelta) → Pn = 202,96 × 463,71 = 94,11 kN; ASD Pn/1,67 = 56,4 kN."""
    s = _sec()
    Pn, d = D.compressao(s, E, E / (2 * (1 + NU)), FY, 500.0)
    assert d["Fcrx"] == pytest.approx(227.36, rel=1e-3) and d["Fcry"] == pytest.approx(237.29, rel=1e-3)
    assert d["Fcrz"] == pytest.approx(531.1, rel=1e-3) and d["H"] == pytest.approx(0.82586, rel=1e-4)
    assert d["Fcr"] == pytest.approx(202.96, rel=1e-4) and "E4" in d["modo"] and d["Ae"] == pytest.approx(s.A)
    assert Pn == pytest.approx(94.11e3, rel=1e-3)
    assert "uma só" in d["nota"]                                     # sem espaçamento dos conectores: dito
    r = A.verificar_barra(s, E, NU, FY, 500.0, _est(P=-40e3), "ASD")
    assert r.detalhes["Pc"] == pytest.approx(-94.11e3 / 1.67, rel=1e-3)
    assert r.razao == pytest.approx(40e3 / (94.11e3 / 1.67), rel=1e-3) and r.tipo == "H1-1a"


def test_compressao_longa_governa_x_e_e6_com_conectores():
    s = _sec()
    _, d = D.compressao(s, E, E / 2.6, FY, 1000.0)
    assert "E3" in d["modo"] and d["Fcr"] == pytest.approx(171.01, rel=1e-3)   # Fex = 275,6 MPa → 0,658^(Fy/Fe)·Fy
    _, d6 = D.compressao(s, E, E / 2.6, FY, 1000.0, a_conector=1000.0)        # a/ri > 40 → (Lc/r)m maior
    assert d6["Fcry"] < d["Fcry"] and "E6" in d6["nota"]


def test_tracao_e_flexao_pelo_sinal_de_M3():
    s = _sec()
    r = A.verificar_barra(s, E, NU, FY, 500.0, _est(P=50e3), "LRFD")
    assert r.razao == pytest.approx(50e3 / (0.9 * FY * s.A)) and r.tipo == "H1-1a"   # D2: φ·Fy·Ag
    # abas horizontais em cima (+2, como o SAP2000): M3 < 0 comprime as pontas das abas verticais (face −2)
    rn = A.verificar_barra(s, E, NU, FY, 500.0, _est(M3=-1e5), "ASD")
    rp = A.verificar_barra(s, E, NU, FY, 500.0, _est(M3=1e5), "ASD")       # abas verticais tracionadas
    My = FY * s.Ix / (s.d - D.geometria(s)["yc"])
    B = -2.3 * s.d / 500.0 * math.sqrt(s.Iy / s.J)                          # F9-12
    Mcr = 1.95 * E / 500.0 * math.sqrt(s.Iy * s.J) * (B + math.sqrt(1 + B * B))
    Mn = (1.92 - 1.17 * math.sqrt(My / Mcr)) * My                          # F10-2 (F9.2(b)(2))
    assert rn.detalhes["flexao_x"]["eq"] == "F9-5/F10-2" and rn.detalhes["Mcx"] == pytest.approx(Mn / 1.67)
    assert rn.tipo == "H2-1" and rn.razao == pytest.approx(1e5 / (Mn / 1.67))
    assert rp.detalhes["flexao_x"]["eq"] == "F9-2" and rp.detalhes["Mcx"] == pytest.approx(1.6 * My / 1.67)
    assert rp.tipo == "H1-1b"
    assert A.preparar_lote(s, E, NU, FY, 500.0) is None                    # sem lote: vai pela norma inteira


def test_trelica_com_2L_tem_todas_as_barras_verificadas(tmp_path):
    m, t, p, u = _rodar(tmp_path, tubos=2, h0=300.0, p_banzo='U 3"x1.1/2"x1/8"', p_montante='2L 1.1/2"x1/8"',
                        p_diagonal='2L 1.1/2"x1/8"+6')
    res = p.verificar_aisc("1a", motor="interno")
    l2 = [f for f in m.barras if m.secoes[m.barras[f]["secao"]]["Shape"] == "Double Angle"]
    assert l2 and set(res) == set(m.barras)
    assert all(0 < res[f]["razao"] < 1 for f in l2)
    assert {res[f]["detalhes"]["compressao"]["modo"].split()[0] for f in l2} <= {"E3", "E4"}


@pytest.mark.parametrize("nome", ["2LU 38.1x38.1x3.175", "2L 38.1x38.1x3.175+8"])
def test_girar_perfil_da_2LU_e_2L(tmp_path, nome):
    """2 Perfil › Girar perfil numa barra 2LU/2L: a seção fica, o ângulo muda, o sólido 3D gira junto e o .$2k guarda."""
    from nucleo import modelador as M
    from nucleo.conversor_sap import ler_sap
    from nucleo.perfil_3d import solido
    m = M.novo_modelo()
    sec = TP.secao(m, nome)
    f = M.adicionar_barra(m, M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 1000), sec)
    rs0, _ = solido(m, f)
    GB.girar(m, [f], delta=90.0)
    assert m.barras[f]["secao"] == sec and m.barras[f]["ang"] == 90.0 and m.barras[f]["giro"] == 90.0
    rs1, _ = solido(m, f)
    assert len(rs1) == 2                                                    # as 2 cantoneiras
    c0, c1 = np.vstack(rs0), np.vstack(rs1)
    w0, w1 = np.ptp(c0[:, :2], axis=0), np.ptp(c1[:, :2], axis=0)
    assert w1 == pytest.approx(w0[::-1], abs=1e-6) and not np.allclose(w0, w0[::-1])   # caixa em planta girou 90°
    M.escrever_s2k(m, tmp_path / "g.$2k")
    m2 = ler_sap(tmp_path / "g.$2k")
    (b2,) = m2.barras.values()
    assert b2["ang"] == pytest.approx(90.0) and m2.secoes[b2["secao"]]["Shape"] == m.secoes[sec]["Shape"]
    assert math.isclose(m2.secoes[b2["secao"]]["Area"], m.secoes[sec]["Area"], rel_tol=1e-6)


@pytest.mark.parametrize("perfil", ['2L 1.1/2"x1/8"', '2LU 1.1/2"x1/8"'])
def test_giro_por_funcao_na_trelica_gira_os_montantes_2L_e_2LU(perfil):
    """Treliça (g_montante): os montantes de dupla cantoneira giram 90° a mais; as diagonais não mudam."""
    from testes.test_trelica_2lu import _nova
    angs = []
    for g in (0.0, 90.0):
        m, t = _nova(tubos=2, h0=300.0, p_banzo='U 3"x1.1/2"x1/8"', p_montante=perfil, p_diagonal=perfil,
                     g_montante=g)
        angs.append([m.barras[f].get("ang", 0.0) for f in t["barras"]])
    dif = {round((b - a) % 360, 6) for a, b in zip(*angs)}
    assert dif == {0.0, 90.0}
