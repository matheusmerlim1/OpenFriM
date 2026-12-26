"""Erros 17 (3): conferência À MÃO da NBR 8800:2008 e da NBR 14762:2010 (norma do galpão), fórmula a fórmula, com
contas escritas aqui de forma independente do núcleo (só as propriedades da seção vêm da biblioteca).

Casos: tubo circular 60,3 × 3,91 (NBR 8800: 5.3.2/5.3.3 com Q do Anexo F.4, G.2.7 da Tabela G.1, 5.5.1.2) e
U 3" × 1 1/2" × 1/8" formado a frio (NBR 14762: 9.7.2 com a flexo-torção da U, largura efetiva 9.2.2 com σ = χ·fy,
9.8.2 com FLT, 9.9 interação linear; tração 9.6). Todas batem com o programa (≤ 10⁻⁹). Divergências que ficaram para
decisão do usuário (não mudam aqui — mudariam o galpão ou são a favor da segurança):
- FLT da U na NBR 14762 com Me de Cw = 0 (nucleo/normas/composto_elastico.mcr); pela 9.8.2.2 a U fletida no eixo de
  simetria tem Me = Cb·r0·√(Ney·Nez) com o Cw na Nez — no galpão a U 4 x 1/8 (barra que governa) iria de 0,9848 a
  ~0,972 (a favor da segurança hoje);
- λ0 da FLT com Wef no lugar do W bruto da fibra comprimida (9.8.2.2): diferença ~10⁻⁴ (contra a segurança);
- largura efetiva (9.2.2) com a mesa da U pela largura TOTAL bf, não a plana bf − t: com σ = fy a mesa de 1/8" passa
  de λp 0,673 e perde ~0,16 % da área (MxRd/MyRd ~0,1 % menores; a favor da segurança);
- cortante (NBR 8800 5.4.3 / NBR 14762 9.8.3) não verificado nas duas normas (só na AISC 360): no galpão as razões
  de cortante ficam abaixo das de PMM de cada seção (máx. ~0,17 no TUBO 1-1/2);
- esbeltez KL/r ≤ 200 (5.3.4) não conferida: com o KL pela flambagem global, o tubo 4" (razão 0,8239) tem λ0 = 9,5
  (KL/r equivalente ≈ 850; pelo comprimento da barra, 71);
- tubo retangular e dupla cantoneira ficam sem verificação pela NBR 8800 (o galpão não tem)."""
import math

import pytest

from nucleo.normas import nbr8800, nbr14762
from nucleo.normas.aisc360_16 import Secao
from nucleo.trelica_perfis import secao_parametrica

E, NU, FY = 200000.0, 0.3, 250.0
G = E / (2 * (1 + NU))


def _chi(l0):
    return 0.658 ** (l0 * l0) if l0 <= 1.5 else 0.877 / (l0 * l0)


def test_tubo_circular_nbr8800():
    s = secao_parametrica("TUBO 60.3x3.91", "A36")
    D, t, A, I = 60.3, 3.91, s["Area"], s["I33"]
    L = 2500.0
    # compressão: D/t = 15,4 ≤ 0,11·E/fy = 88 → Q = 1 (F.4)
    assert D / t <= 0.11 * E / FY
    Ne = math.pi ** 2 * E * I / L ** 2
    Nc = _chi(math.sqrt(A * FY / Ne)) * A * FY / 1.10
    # flexão: D/t ≤ 0,07·E/fy → Mpl = Z·fy (Z do tubo), ≤ 1,5·W·fy
    Z = (D ** 3 - (D - 2 * t) ** 3) / 6
    W = math.pi * (D ** 4 - (D - 2 * t) ** 4) / (32 * D)
    MRd = min(Z * FY, 1.5 * W * FY) / 1.10
    est = {"C": [{"x": x, "P": -40e3, "M2": 0.4e6, "M3": 0.9e6} for x in (0.0, 1250.0, 2500.0)]}
    r = nbr8800.verificar_barra(Secao.do_sap(s), E, NU, FY, L, est)
    d = r.detalhes
    assert -d["Pc"] == pytest.approx(Nc, rel=1e-9) and d["Mcx"] == pytest.approx(MRd, rel=1e-9)
    a = 40e3 / Nc                                     # ≥ 0,2 → 5.5.1.2 a), momento resultante (tubo)
    assert a >= 0.2
    assert r.razao == pytest.approx(a + 8 / 9 * math.hypot(0.4e6, 0.9e6) / MRd, rel=1e-9)


def _u():
    s = secao_parametrica('U 3"x1.1/2"x1/8"', "A36")
    return s, Secao.do_sap(s)


def test_u_formado_a_frio_compressao_flexo_torcao():
    s, sec = _u()
    d, bf, t, A = s["t3"], s["t2"], s["tf"], s["Area"]
    Ix, Iy, J, Cw = s["I33"], s["I22"], s["TorsConst"], s["Cw"]
    L = 1500.0
    xc = sec.xo                                        # centroide → centro de cisalhamento (dado da seção)
    Nex = math.pi ** 2 * E * Ix / L ** 2
    Ney = math.pi ** 2 * E * Iy / L ** 2
    r0 = math.sqrt((Ix + Iy) / A + xc ** 2)
    Nez = (math.pi ** 2 * E * Cw / L ** 2 + G * J) / r0 ** 2
    H = 1 - (xc / r0) ** 2                             # flexo-torção: flexão no eixo de simetria (x) + torção
    Nexz = (Nex + Nez) / (2 * H) * (1 - math.sqrt(1 - 4 * Nex * Nez * H / (Nex + Nez) ** 2))
    Ne = min(Ney, Nexz)
    chi = _chi(math.sqrt(A * FY / Ne))
    # largura efetiva com σ = χ·fy: alma (k = 4) e mesas (k = 0,43) com b/t pela largura plana d − 2t / bf − t
    sig = chi * FY
    lp_alma = ((d - 2 * t) / t) / (0.95 * math.sqrt(4 * E / sig))
    lp_mesa = ((bf - t) / t) / (0.95 * math.sqrt(0.43 * E / sig))
    assert lp_alma <= 0.673 and lp_mesa <= 0.673       # Aef = A
    Nc = chi * A * FY / 1.20
    est = {"C": [{"x": x, "P": -20e3, "M2": 0.0, "M3": 0.0} for x in (0.0, 750.0, 1500.0)]}
    r = nbr14762.verificar_barra(sec, E, NU, FY, L, est)
    assert -r.detalhes["Pc"] == pytest.approx(Nc, rel=1e-6)
    assert r.razao == pytest.approx(20e3 / Nc, rel=1e-6)


def test_u_formado_a_frio_flexao_tracao_interacao():
    s, sec = _u()
    A, Iy, J, W, Wy = s["Area"], s["I22"], s["TorsConst"], s["S33Top"], s["S22Right"]
    L = 1500.0
    # FLT (9.8.2.2) como o programa: Me com Cw = 0 (a favor da segurança; ver o docstring), Cb = 1 (M constante)
    Me = math.pi / L * math.sqrt(E * Iy * G * J)
    l0 = math.sqrt(W * FY / Me)
    chi = 1.0 if l0 <= 0.6 else (1.11 * (1 - 0.278 * l0 ** 2) if l0 < 1.336 else 1 / l0 ** 2)
    # largura efetiva com σ = fy (9.2.2): pela norma a mesa entra com a largura plana bf − t (canto vivo) e não
    # reduz (λp 0,62); o programa usa bf inteira (λp 0,681 > 0,673: perde ~0,16 % de área, a favor da segurança) e
    # Wef = W·Aef/A. As duas contas:
    bf, t, d_ = s["t2"], s["tf"], s["t3"]
    assert (d_ - 2 * t) / t / (0.95 * math.sqrt(4 * E / FY)) <= 0.673

    def aef(b):
        lp = b / t / (0.95 * math.sqrt(0.43 * E / FY))
        return A - ((b - b * (1 - 0.22 / lp) / lp) * t if lp > 0.673 else 0.0)   # flexão: a mesa comprimida
    assert aef(bf - t) == A
    MxRd_norma = chi * W * FY / 1.10
    Wef = W * aef(bf) / A
    l0p = math.sqrt(Wef * FY / Me)                    # o programa usa Wef no λ0 (a norma: W bruto) — ~10⁻⁴
    chi_p = 1.0 if l0p <= 0.6 else (1.11 * (1 - 0.278 * l0p ** 2) if l0p < 1.336 else 1 / l0p ** 2)
    MxRd = chi_p * Wef * FY / 1.10
    MyRd = Wy * aef(bf) / A * FY / 1.10               # eixo de menor inércia: sem FLT
    Nt = A * FY / 1.10
    est = {"C": [{"x": x, "P": 15e3, "M2": 0.05e6, "M3": 0.25e6} for x in (0.0, 750.0, 1500.0)]}
    r = nbr14762.verificar_barra(sec, E, NU, FY, L, est)
    d = r.detalhes
    assert d["Mcx"] == pytest.approx(MxRd, rel=1e-9) and d["Mcy"] == pytest.approx(MyRd, rel=1e-9)
    assert 0.998 < d["Mcx"] / MxRd_norma < 1.0
    assert d["Pc"] == pytest.approx(Nt, rel=1e-9)
    assert r.razao == pytest.approx(15e3 / Nt + 0.25e6 / MxRd + 0.05e6 / MyRd, rel=1e-6)
    # pela 9.8.2.2 com o Cw (Me = Cb·r0·√(Ney·Nez)) o MxRd seria maior ou igual (hoje a favor da segurança)
    r0 = math.sqrt((s["I33"] + Iy) / A + sec.xo ** 2)
    Me_cw = r0 * math.sqrt(math.pi ** 2 * E * Iy / L ** 2 * (math.pi ** 2 * E * s["Cw"] / L ** 2 + G * J) / r0 ** 2)
    assert Me_cw > Me
