"""Comprimentos destravados automáticos = os do Steel Frame Design do SAP2000 26 (regressão 19–20/dez).

Regras conferidas no SAP2000 26 num galpão de treliças (2 310 barras, XLMajor/XLMinor todos iguais):
membro = barras alinhadas do mesmo perfil e mesmo sentido; trava o nó a barra que chega com componente na direção
de flambagem (ou o apoio); link não trava; sem nó travado de um lado → comprimento do próprio objeto (1,0).
"""
import pytest

from nucleo import modelador as M
from nucleo.normas.destravado import fatores


def _banzo(apoio_direita=True):
    """Banzo horizontal de 4 pedaços de 500 mm em X (z = 1000), apoiado nas pontas; montantes verticais nos nós
    internos (plano XZ). Sem apoio_direita, a ponta direita fica só com o que o teste ligar nela."""
    m = M.novo_modelo()
    m.secoes["U"] = M.secao_parametrica("U", "C", "A36", 76.2, 35.8, 3.18, 3.18)
    m.secoes["T"] = M.secao_parametrica("T", "Pipe", "A36", 48.3, tw=3.68)
    topo = [M.adicionar_no(m, 500 * k, 0, 1000) for k in range(5)]
    base = [M.adicionar_no(m, 500 * k, 0, 0) for k in range(5)]
    banzo = [M.adicionar_barra(m, topo[k], topo[k + 1], "U") for k in range(4)]
    for k in range(1, 4):
        M.adicionar_barra(m, base[k], topo[k], "T")
        M.definir_apoio(m, base[k], M.APOIOS["Rótula (fixo)"])
    M.definir_apoio(m, topo[0], M.APOIOS["Rótula (fixo)"])
    if apoio_direita:
        M.definir_apoio(m, topo[4], M.APOIOS["Rótula (fixo)"])
    return m, topo, banzo


def _plano(m, f):
    """Qual fator é o do deslocamento vertical (no plano XZ) e qual o horizontal (fora do plano) para a barra f."""
    _, e2, _ = m.eixos(f)
    return (0, 1) if abs(e2[2]) > 0.9 else (1, 0)      # kx = deslocamento ao longo de e2


def test_membro_continuo_trava_so_no_plano():
    m, _, banzo = _banzo()
    k = fatores(m)
    no_plano, fora = _plano(m, banzo[0])
    for f in banzo:
        assert k[f][no_plano] == pytest.approx(1.0)        # montantes travam o deslocamento vertical em cada nó
        assert k[f][fora] == pytest.approx(4.0)            # nada trava fora do plano: 2 000 mm ÷ 500 mm
        assert k[f][2] == k[f][1]                          # kz = ky (XLLTB = XLMinor)


def test_ponta_so_com_link_usa_o_comprimento_do_objeto():
    """Banzo cuja ponta não tem barra que trave (treliça apoiada na outra só por link): SAP2000 usa 1,0."""
    m, topo, banzo = _banzo(apoio_direita=False)
    outro = M.adicionar_no(m, 2000, 0, 1000)
    m.links = getattr(m, "links", {}) or {}
    m.links[1] = {"i": topo[4], "j": outro}
    k = fatores(m)
    _, fora = _plano(m, banzo[0])
    assert all(k[f][fora] == pytest.approx(1.0) for f in banzo)


def test_barras_em_sentidos_opostos_nao_formam_membro():
    """Duas vigas que saem do mesmo nó (as duas com i ali): o SAP2000 trata cada uma como membro."""
    m = M.novo_modelo()
    m.secoes["T"] = M.secao_parametrica("T", "Pipe", "A36", 101.6, tw=2.0)
    c = M.adicionar_no(m, 0, 0, 0)
    a, b = M.adicionar_no(m, 0, -1500, 0), M.adicionar_no(m, 0, 1500, 0)
    f1, f2 = M.adicionar_barra(m, c, a, "T"), M.adicionar_barra(m, c, b, "T")
    M.definir_apoio(m, a, M.APOIOS["Rótula (fixo)"])
    M.definir_apoio(m, b, M.APOIOS["Rótula (fixo)"])
    k = fatores(m)
    assert k[f1][:2] == pytest.approx((1.0, 1.0)) and k[f2][:2] == pytest.approx((1.0, 1.0))
    f3 = M.adicionar_barra(m, a, c, "T")                    # mesmo sentido: c é o j de f3 e o i de f2 → membro
    del m.barras[f1]
    k = fatores(m)
    assert k[f3][0] == pytest.approx(2.0) or k[f3][1] == pytest.approx(2.0)


def test_cortante_igual_ao_sap2000():
    """Cap. G como o SAP2000 26: U 3" × 1/8" → Vc = 21 730,7 N nos dois eixos (ASD); pedaço de 7 mm do banzo com
    V3 = 13 860 N → razão 0,638 (antes o programa dava só a PMM, 0,129)."""
    from nucleo.normas import cortante
    from nucleo.normas.aisc360_16 import Secao, _fator
    u = Secao("U", "Channel", d=76.2, bf=38.1, tf=3.175, tw=3.175, A=459.7)
    Vc = cortante.resistencias(u, 200000.0, 250.0, 7.0, _fator("ASD", None))
    assert Vc[0] == pytest.approx(21730.69, rel=1e-4) and Vc[1] == pytest.approx(21730.69, rel=1e-4)
    r, eq, _ = cortante.razao(Vc, 6.64, 13860.12)
    assert r == pytest.approx(0.637813, rel=1e-4) and "eixo 3" in eq


@pytest.mark.parametrize("comp, trava", [(0.30, False), (0.33, True)])
def test_barra_inclinada_so_trava_acima_de_raiz_de_0_1(comp, trava):
    """Mão-francesa com componente fora do plano 0,30 não trava o banzo no SAP2000 26; 0,33 trava (limiar √0,1 =
    0,316, medido variando a componente; 0,10 não trava — galpão de 20/dez)."""
    m, topo, banzo = _banzo()
    _, fora = _plano(m, banzo[0])
    p = m.juntas[topo[2]]
    h = 800.0                                            # mão-francesa do nó do meio para baixo, fora do plano XZ
    dy = comp * h / (1 - comp ** 2) ** 0.5
    base = M.adicionar_no(m, p[0], dy, p[2] - h)
    M.adicionar_barra(m, base, topo[2], "T")
    M.definir_apoio(m, base, M.APOIOS["Rótula (fixo)"])
    k = fatores(m)
    assert k[banzo[0]][fora] == pytest.approx(2.0 if trava else 4.0)


def test_aviso_quando_o_sap_usa_o_comprimento_do_objeto():
    """Banzo de 4 pedaços sem nó travado de um lado: a conta segue o SAP2000 (fator 1,0), mas as barras vão para o
    aviso (galpão 20/dez: treliças do meio 'passavam' com Lb de 243 mm sem travamento real)."""
    from nucleo.normas.destravado import AVISO, resumo_aviso
    m, topo, banzo = _banzo(apoio_direita=False)
    outro = M.adicionar_no(m, 2000, 0, 1000)
    m.links = getattr(m, "links", {}) or {}
    m.links[1] = {"i": topo[4], "j": outro}
    sem: set = set()
    fatores(m, sem)
    assert set(banzo) <= sem
    m2, _, banzo2 = _banzo()
    sem2: set = set()
    fatores(m2, sem2)
    assert not sem2 & set(banzo2)                       # travado nas duas pontas: sem aviso
    assert resumo_aviso({1: {"aviso": AVISO}, 2: {}}).startswith("Atenção: 1 barra(s)")
    assert resumo_aviso({2: {}}) == ""
