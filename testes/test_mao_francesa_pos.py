"""Posição dos pendurais/cabos por distância ou por coordenada (pedido de 18/dez: "ajustar a posição de cada
pendural, não dá pra colocar coordenadas") — núcleo: projeção no eixo do braço, leitura do texto com pontos
"(x, y, z)", compatibilidade com o texto antigo em mm, raio do clique × eixo."""
import math

import numpy as np
import pytest

from nucleo import mao_francesa as MF
from nucleo import mao_francesa_pos as MP

R0 = np.array([100.0, 200.0, 3000.0])
D45 = np.array([math.cos(math.radians(45)), math.sin(math.radians(45)), 0.0])


def test_projetar_e_ponto():
    p = MP.ponto(R0, D45, 1000.0)
    assert MP.projetar(R0, D45, p) == pytest.approx((1000.0, 0.0), abs=1e-9)
    fora = p + np.array([0.0, 0.0, 300.0])                      # 300 mm acima do eixo: mesma distância, desvio 300
    assert MP.projetar(R0, D45, fora) == pytest.approx((1000.0, 300.0))


def test_texto_antigo_continua_igual():
    """mf_pend_pos gravado antes (mm da torre, ; ou espaço, vírgula decimal) dá as mesmas posições."""
    from nucleo.andaime import lista_vaos
    for txt in ("600; 1200", "600 1200", "500;1000", "1250,5; 2000", ""):
        assert MP.posicoes(txt, R0, D45) == lista_vaos(txt)


@pytest.mark.parametrize("par", ["(1500, -200, 3000)", "(1500; -200; 3000)", "(1500 -200 3000)",
                                 "(1500,-200,3000)", "( 1500 , -200 , 3000 )"])
def test_ponto_entre_parenteses(par):
    xs = MP.resolver(f"600; {par}; 2400", np.zeros(3), np.array([1.0, 0, 0]))
    assert [x for x, _ in xs] == pytest.approx([600.0, 1500.0, 2400.0])
    assert xs[1][1] == pytest.approx(math.hypot(200, 3000))


def test_ponto_com_decimal():
    assert MP.posicoes("(1500,5, 0, 0)", np.zeros(3), np.array([1.0, 0, 0])) == pytest.approx([1500.5])


@pytest.mark.parametrize("txt, msg", [("(1, 2)", "3 coordenadas"), ("(1, 2, 3", "parêntese"), ("abc", "não é número"),
                                      ("-5", "inválida"), ("(-500, 0, 0)", "atrás da torre")])
def test_erros(txt, msg):
    with pytest.raises(ValueError, match=msg):
        MP.posicoes(txt, np.zeros(3), np.array([1.0, 0, 0]))


def test_avisos_so_longe_do_eixo():
    d = np.array([1.0, 0, 0])
    assert MP.avisos("(1000, 30, 0); 1500", np.zeros(3), d, 48.3) == []
    av = MP.avisos("(1000, 250, 0)", np.zeros(3), d, 48.3)
    assert len(av) == 1 and "250 mm do eixo" in av[0] and "1000 mm" in av[0]
    assert MP.avisos("(", np.zeros(3), d, 48.3) == []          # texto inválido: o erro vem da geometria


def test_texto_formato_gravado():
    assert MP.texto([600.0, 1250.54, 2000]) == "600; 1250.5; 2000"


def test_geometria_com_coordenadas_e_linha():
    """Ponto global na linha do braço (diagonal em planta, cota 3000) vira a mesma posição que a distância."""
    linha = {"a": (100.0, 200.0, 3000.0), "b": tuple(R0 + D45 * 3000.0)}
    p = MP.ponto(R0, D45, 1200.0)
    t = dict(MF.PADRAO, diametro=48.3, mf_pend_pos=f"({p[0]:.3f}, {p[1]:.3f}, {p[2]:.3f}); 2000")
    g = MF.geometria(t, linha)
    assert g["pend_x"] == pytest.approx([1200.0, 2000.0], abs=0.01)
    g2 = MF.geometria(dict(t, mf_pend_pos="1200; 2000"), linha)
    assert g["pend"] == pytest.approx(g2["pend"], abs=0.01)
    assert len(MF.segmentos(t, linha)) == len(MF.segmentos(dict(t, mf_pend_pos="1200; 2000"), linha))


def test_geometria_iguais_em_pend_x():
    g = MF.geometria(dict(MF.PADRAO, mf_comp=3000.0, mf_pendurais=2))
    assert g["pend_x"] == pytest.approx([1000.0, 2000.0])


def test_cabos_aceitam_coordenada():
    t = dict(MF.PADRAO, mf_comp=4000.0, mf_suporte="cabos", mf_cabo_pos="(1500, 0, 0); 3000", mf_anc_z=6000.0)
    assert MF.geometria(t)["cabos"] == pytest.approx([1500.0, 3000.0])


def test_raio_mais_proximo_do_eixo():
    d = np.array([1.0, 0.0, 0.0])
    a, b = np.array([700.0, -500.0, 1000.0]), np.array([700.0, 500.0, -1000.0])   # cruza o eixo em x = 700
    s, dist = MP.mais_proximo_no_eixo(a, b, np.zeros(3), d)
    assert s == pytest.approx(700.0) and dist == pytest.approx(0.0, abs=1e-9)
    s, dist = MP.mais_proximo_no_eixo(a + [0, 0, 80], b + [0, 0, 80], np.zeros(3), d)
    assert s == pytest.approx(700.0) and dist > 1.0
    s, dist = MP.mais_proximo_no_eixo([0, 100, 0], [10, 100, 0], np.zeros(3), d)     # paralelo
    assert dist == pytest.approx(100.0)
