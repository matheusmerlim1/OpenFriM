"""Desenho das cotas como no SOLIDWORKS (nucleo.cota_geo): linhas de chamada, linha de cota com setas, texto no meio
girado com a linha, posição escolhida pelo clique, tipo da cota pelo lugar do clique, texto em pt-BR."""
import numpy as np
import pytest

from nucleo import cota_geo as CG
from nucleo import esboco as S
from nucleo import esboco_geo as G
from nucleo import esboco_rel as R
from nucleo import modelador as M

XZ = S.plano_base("XZ")
PX = 10.0          # 1 px = 10 mm


def _linha(m, a, b):
    o = G.linha(m, XZ, a, b)
    return f"L{o['id']}"


def test_texto_valor_em_pt_br():
    assert CG.texto_valor({"tipo": "comprimento", "valor": 17.526}) == "17,526"
    assert CG.texto_valor({"tipo": "comprimento", "valor": 127.0}) == "127"
    assert CG.texto_valor({"tipo": "distancia", "valor": 48.26}) == "48,26"
    assert CG.texto_valor({"tipo": "raio", "valor": 250.0}) == "R250"
    assert CG.texto_valor({"tipo": "diametro", "valor": 12.5}) == "Ø12,5"
    assert CG.texto_valor({"tipo": "angulo", "valor": 30.0}) == "30°"


def test_comprimento_de_linha_vertical_fica_a_esquerda_com_texto_em_pe():
    m = M.novo_modelo()
    ref = _linha(m, (0, 0), (0, 1270))
    R.adicionar_cota(m, "comprimento", [ref], 1270)
    g = CG.geometria(m, m.esboco["cotas"][0], XZ, PX)
    assert g["texto"] == "1270" and g["ang"] == pytest.approx(90)               # lê de baixo para cima
    assert g["pos"][0] == pytest.approx(-CG.AFASTA * PX) and g["pos"][1] == pytest.approx(635)
    assert len(g["setas"]) == 2
    (p1, d1), (p2, d2) = g["setas"]
    assert np.allclose(p1, (-CG.AFASTA * PX, 0)) and np.allclose(d1, (0, -1))   # setas apontam para fora
    assert np.allclose(p2, (-CG.AFASTA * PX, 1270)) and np.allclose(d2, (0, 1))
    chamadas = [sg for sg in g["segs"] if abs(sg[0][1] - sg[1][1]) < 1e-9]       # horizontais = linhas de chamada
    assert len(chamadas) == 2
    for a, b in chamadas:
        assert a[0] == pytest.approx(-CG.FOLGA * PX) and b[0] == pytest.approx(-(CG.AFASTA + CG.PASSA) * PX)
    # a linha de cota abre em volta do texto (2 trechos, sem passar por cima do número)
    cota = [sg for sg in g["segs"] if abs(sg[0][0] - sg[1][0]) < 1e-9]
    assert len(cota) == 2 and all(max(a[1], b[1]) < 635 or min(a[1], b[1]) > 635 for a, b in cota)


def test_comprimento_de_linha_horizontal_fica_acima():
    m = M.novo_modelo()
    ref = _linha(m, (0, 0), (2000, 0))
    R.adicionar_cota(m, "comprimento", [ref], 2000)
    g = CG.geometria(m, m.esboco["cotas"][0], XZ, PX)
    assert g["ang"] == pytest.approx(0) and g["pos"][1] > 0


def test_posicao_escolhida_pelo_clique_e_arrasto_do_texto():
    m = M.novo_modelo()
    ref = _linha(m, (0, 0), (2000, 0))
    R.adicionar_cota(m, "comprimento", [ref], 2000, pos=XZ.para_3d((500, -800)))
    c = m.esboco["cotas"][0]
    g = CG.geometria(m, c, XZ, PX)
    assert np.allclose(g["pos"], (500, -800))                                   # abaixo, texto onde soltou
    R.adicionar_cota(m, "comprimento", [ref], 2500)                              # mudar o valor mantém a posição
    assert np.allclose(m.esboco["cotas"][0]["pos"], XZ.para_3d((500, -800)))


def test_distancia_horizontal_e_vertical_entre_pontos():
    m = M.novo_modelo()
    p1, p2 = G.ponto(m, XZ, (0, 0)), G.ponto(m, XZ, (1500, 1000))
    r = [f"P{p1['id']}", f"P{p2['id']}"]
    base = (XZ.origem, XZ.u, XZ.v)
    R.adicionar_cota(m, "distancia_h", r, 1500, base=base)
    g = CG.geometria(m, m.esboco["cotas"][0], XZ, PX)
    assert g["ang"] == pytest.approx(0) and g["pos"][1] == pytest.approx(1000 + CG.AFASTA * PX)  # acima do mais alto
    R.adicionar_cota(m, "distancia_v", r, 1000, base=base)
    g = CG.geometria(m, m.esboco["cotas"][1], XZ, PX)
    assert abs(g["ang"]) == pytest.approx(90)


def test_cota_curta_poe_as_setas_por_fora():
    m = M.novo_modelo()
    ref = _linha(m, (0, 0), (100, 0))                                           # 10 px na tela
    R.adicionar_cota(m, "comprimento", [ref], 100)
    g = CG.geometria(m, m.esboco["cotas"][0], XZ, PX)
    (a, da), (b, db) = g["setas"]
    assert da[0] > 0 and db[0] < 0                                              # apontam para dentro, vindo de fora


def test_raio_diametro_e_angulo():
    m = M.novo_modelo()
    o = G.circulo(m, XZ, (0, 0), (500, 0))
    R.adicionar_cota(m, "diametro", [f"A{o['id']}"], 1000)
    g = CG.geometria(m, m.esboco["cotas"][0], XZ, PX)
    assert g["texto"] == "Ø1000" and len(g["setas"]) == 2
    assert all(np.linalg.norm(p) == pytest.approx(500) for p, _ in g["setas"])  # setas na borda do círculo
    m2 = M.novo_modelo()
    l1, l2 = _linha(m2, (0, 0), (1000, 0)), _linha(m2, (0, 0), (0, 1000))
    R.adicionar_cota(m2, "angulo", [l1, l2], 90, base=(XZ.origem, XZ.u, XZ.v))
    g = CG.geometria(m2, m2.esboco["cotas"][0], XZ, PX)
    assert g["texto"] == "90°" and len(g["setas"]) == 2
    assert np.linalg.norm(g["pos"]) == pytest.approx((45 + 12) * PX)            # no meio do arco, por fora
    assert g["pos"][0] > 0 and g["pos"][1] > 0


def test_tipo_pela_posicao_do_clique():
    m = M.novo_modelo()
    p1, p2 = G.ponto(m, XZ, (0, 0)), G.ponto(m, XZ, (1500, 1000))
    r = [f"P{p1['id']}", f"P{p2['id']}"]
    poss = R.cotas_possiveis(m, r)
    assert CG.tipo_pela_posicao(m, r, XZ, (700, 2000), poss) == "distancia_h"     # acima
    assert CG.tipo_pela_posicao(m, r, XZ, (700, -900), poss) == "distancia_h"     # abaixo
    assert CG.tipo_pela_posicao(m, r, XZ, (2500, 500), poss) == "distancia_v"     # ao lado
    assert CG.tipo_pela_posicao(m, r, XZ, (-800, 1900), poss) == "distancia"      # diagonal
    with pytest.raises(ValueError):
        CG.tipo_pela_posicao(m, r, XZ, (0, 0), [])


def test_triangulo_da_seta():
    T = CG.triangulo_seta((0, 0), (1, 0), PX)
    assert np.allclose(T[0], (0, 0)) and np.allclose(T[1], (-CG.SETA * PX, CG.SETA_L * PX))


def test_posicao_da_cota_vai_e_volta_no_s2k():
    m = M.novo_modelo()
    ref = _linha(m, (0, 0), (2000, 0))
    R.adicionar_cota(m, "comprimento", [ref], 2000, pos=XZ.para_3d((300, 600)))
    T = dict(S.tabelas_s2k(m))
    e = S.ler_s2k(T)
    assert np.allclose(e["cotas"][0]["pos"], (300, 0, 600))
