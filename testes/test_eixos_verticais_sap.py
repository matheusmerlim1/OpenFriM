"""Eixos locais de barra vertical como o SAP2000 (22/dez, comparação SAP2000 × OpenFriM num modelo real: em 2
colunas V2/M2 daqui = V3/M3 do SAP2000). Regra do SAP2000 (CSI Analysis Reference, Frame "Default Orientation"):
barra vertical se sen(1, Z) < 10⁻³ → eixo 2 = +X; senão 2 = projeção de +Z; 3 = 1 × 2. As colunas tinham
sen = 1,06·10⁻³ (coordenadas do SOLIDWORKS): verticais aqui (tolerância antiga 1 − cos < 10⁻⁶, sen < 1,4·10⁻³) e não
no SAP2000. Análise (V2, V3, M2, M3), desenho do perfil e .$2k usam a mesma regra."""
import math

import numpy as np
import pytest

from nucleo import perfil_3d as P3
from nucleo.conversor_sap import ler_sap
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.edicao.secoes import secao_parametrica
from nucleo.projeto import Projeto
from nucleo.sap.constantes import eixo2_padrao
from nucleo.sap.modelo_sap import Padrao

S_FORA = 1.0646e-3                     # seno das colunas do modelo real: NÃO vertical no SAP2000
S_DENTRO = 0.6566e-3                   # vertical no SAP2000 (também no modelo real, e lá batia)


def _x1(s, sinal=1.0):
    return np.array([0.0, s, sinal * math.sqrt(1 - s * s)])


@pytest.mark.parametrize("sinal", [1.0, -1.0])
def test_eixo2_padrao_com_a_tolerancia_do_sap2000(sinal):
    assert np.allclose(eixo2_padrao(np.array([0, 0, sinal])), [1, 0, 0])
    assert np.allclose(eixo2_padrao(_x1(S_DENTRO, sinal)), [1, 0, 0])
    e2 = eixo2_padrao(_x1(S_FORA, sinal))             # inclinada para Y: 2 no plano vertical, "para cima"
    assert abs(e2[0]) < 1e-12 and abs(e2[1]) > 0.999 and e2[2] > 0
    assert abs(e2 @ _x1(S_FORA, sinal)) < 1e-12
    h = np.array([1.0, 2.0, 0.5]) / np.linalg.norm([1.0, 2.0, 0.5])
    assert eixo2_padrao(h)[2] > 0 and abs(eixo2_padrao(h) @ h) < 1e-12


def _modelo(colunas):
    """Balanços de 1 m, base engastada, 1 kN em +X no topo; colunas = [(seno da inclinação em Y, ângulo)]."""
    m = NB.novo_modelo()
    m.padroes.clear()
    m.secoes["I"] = secao_parametrica("I", "I", "A36", 200, 100, 8, 5)
    p = Padrao("P", 0.0)
    for k, (s, ang) in enumerate(colunas):
        i = NB.adicionar_no(m, 2000.0 * k, 0, 0)
        j = NB.adicionar_no(m, 2000.0 * k, 1000.0 * s, 1000.0 * math.sqrt(1 - s * s))
        f = NB.adicionar_barra(m, i, j, "I")
        m.barras[f]["ang"] = ang
        m.restricoes[i] = (True,) * 6
        p.nos.append((j, np.array([1000.0, 0, 0, 0, 0, 0])))
    m.padroes["P"] = p
    return m


def test_balanco_vertical_carga_em_x_da_v2_m3_como_o_sap2000(tmp_path):
    """Vertical, ângulo 0: 2 = +X → carga em X = V2 e M3 (eixo forte do I); ângulo 90: V3 e M2. A coluna com
    sen = 1,06·10⁻³ não é vertical no SAP2000: 2 ≈ −Y, 3 ≈ +X → a carga em X dá V3 e M2."""
    m = _modelo([(0.0, 0.0), (0.0, 90.0), (S_DENTRO, 0.0), (S_FORA, 0.0)])
    arq = tmp_path / "v.$2k"
    escrever_s2k(m, arq, limpo=True)
    pj = Projeto.abrir(arq, tmp_path / "t")
    rod = pj.rodar("P", "1a", motor="interno")
    base = {r["Frame"]: r for r in pj.esforcos(rod) if r["Station"] == 0}
    forte = {f: (abs(base[f]["V2"]), abs(base[f]["M3"])) for f in base}
    fraco = {f: (abs(base[f]["V3"]), abs(base[f]["M2"])) for f in base}
    for f in (1, 3):
        assert forte[f] == pytest.approx((1.0, 1.0), rel=1e-6) and fraco[f] == pytest.approx((0, 0), abs=1e-9)
    for f in (2, 4):
        assert fraco[f] == pytest.approx((1.0, 1.0), rel=1e-2) and max(forte[f]) < 2e-3
    desl = {int(r["Joint"]): r["U1"] for r in pj.deslocamentos_juntas(rod)}
    assert desl[4] > 5 * desl[2]                                 # ângulo 90: eixo fraco do I


@pytest.mark.parametrize("ang", [0.0, 90.0])
def test_desenho_do_perfil_vertical_segue_os_eixos_do_sap2000(ang):
    """A altura do I (t3) fica ao longo do eixo 2: barra vertical de ângulo 0 → em X (como o SAP2000 desenha);
    ângulo 90 → em Y; a coluna com sen = 1,06·10⁻³ (não vertical no SAP2000) → altura em Y com ângulo 0."""
    s = secao_parametrica("I", "I", "A36", 200, 100, 8, 5)
    for sen, em_x in ((0.0, ang == 0.0), (S_DENTRO, ang == 0.0), (S_FORA, ang != 0.0)):
        xj = 1000.0 * _x1(sen)
        pts = np.vstack(P3.aneis_3d(np.zeros(3), xj, s, 10, ang))
        dx, dy = np.ptp(pts[:, 0]), np.ptp(pts[:, 1])
        assert (dx, dy) == pytest.approx((200, 100) if em_x else (100, 200), abs=0.5)
        x1, e2, e3 = P3.eixos_barra(np.zeros(3), xj, ang)
        assert np.allclose(np.cross(x1, e2), e3)


def test_eixos_do_modelo_iguais_aos_do_desenho_e_voltam_do_s2k(tmp_path):
    m = _modelo([(0.0, 0.0), (0.0, 90.0), (S_FORA, 30.0), (0.0, 30.0)])
    arq = tmp_path / "r.$2k"
    escrever_s2k(m, arq)
    m2 = ler_sap(arq)
    for f, b in m.barras.items():
        xi, xj = m.juntas[b["i"]], m.juntas[b["j"]]
        ref = P3.eixos_barra(xi, xj, b.get("ang", 0.0))
        for a, c in zip(m.eixos(f), ref):
            assert np.allclose(a, c, atol=1e-12)
        assert m2.barras[f].get("ang", 0.0) == pytest.approx(b.get("ang", 0.0))
        for a, c in zip(m2.eixos(f), m.eixos(f)):
            assert np.allclose(a, c, atol=1e-9)
