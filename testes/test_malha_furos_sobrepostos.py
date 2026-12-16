"""Erro de 16/dez (registro c61e52e757): furos que se sobrepõem (dois cliques perto no Furo) davam "malha da chapa
não fechou nas bordas" no Chanfro — o cruzamento perto da ponta de um lado curto do furo era descartado num segmento
e não no outro, e os furos não se ligavam no grafo."""
import math

import numpy as np
import pytest

from nucleo import chapas as CH
from nucleo import modelador as MD
from nucleo.chapa_recursos import _arestas, _circulo
from nucleo.malha_poligono import _partir, malha_2d
from nucleo.regioes_esboco import _area, regioes
from nucleo import esboco as S
from nucleo.esboco_modelo import esbocos as ES

XY = "Plano XY (Z = 0)"


def _ret(m, x0, y0, x1, y1):
    """Esboço novo no plano XY com um retângulo; devolve o nome."""
    e = S.esboco_do_modelo(m)
    n = ES.novo(e, XY)
    P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for k in range(4):
        S.adicionar_linha(m, np.array([*P[k], 0.0]), np.array([*P[(k + 1) % 4], 0.0]), XY)
    ES.marcar(e, n, XY)
    return n


def _uniao_dois_circulos(r, d):
    """Área da união de dois círculos de raio r com centros a d."""
    lente = 2 * r * r * math.acos(d / (2 * r)) - d / 2 * math.sqrt(4 * r * r - d * d)
    return 2 * math.pi * r * r - lente


def test_dois_furos_sobrepostos_viram_um_furo_so():
    A = {"anel": np.array([[0, 0], [4000, 0], [4000, 2000], [0, 2000]], float), "furos": []}
    c1 = {"anel": _circulo(np.array([2258.8, 504.8]), 22.0), "furos": []}
    c2 = {"anel": _circulo(np.array([2247.7, 499.3]), 22.0), "furos": []}
    rs = regioes(_arestas(A) + _arestas(c1) + _arestas(c2))
    placa = max(rs, key=lambda r: r["bruta"])
    assert len(placa["furos"]) == 1                                  # contorno da união, não dois círculos
    dist = float(np.hypot(11.1, 5.5))
    assert abs(_area(placa["furos"][0])) == pytest.approx(_uniao_dois_circulos(11.0, dist), rel=0.02)


def test_cruzamento_perto_da_ponta_e_o_mesmo_ponto_nos_dois_segmentos():
    s1 = (np.array([0.0, 0.0]), np.array([1.4, 0.0]))
    s2 = (np.array([1.2, -1.0]), np.array([1.2, 1.0]))               # cruza a 0,2 mm da ponta de s1
    sub = _partir([s1, s2], [], math.inf, 0.5)
    de_s1 = [p for a, b in sub if abs(a[1]) < 1e-9 and abs(b[1]) < 1e-9 for p in (a, b)]
    de_s2 = [p for a, b in sub if not (abs(a[1]) < 1e-9 and abs(b[1]) < 1e-9) for p in (a, b)]
    assert any(any(np.array_equal(p, q) for q in de_s1) for p in de_s2)   # vértice comum: o grafo se liga


@pytest.mark.parametrize("dxy", [(0.0, 0.0), (3.0, 1.0), (11.1, 5.5), (15.0, -8.0)])
def test_chapa_com_corte_e_furos_sobrepostos_malha(dxy):
    m = MD.novo_modelo()
    c = CH.nova(m.esboco, _ret(m, 0, 0, 4000, 2000), 9.5, "A36")
    c["cortes"] = [_ret(m, 1000, 800, 2500, 1600)]
    x, y = 3170.0, 1300.0
    c["furos_assist"] = [[x, y, 0.0, 22.0], [x + dxy[0], y + dxy[1], 0.0, 22.0], [x + 2.0, y - 1.0, 0.0, 22.0]]
    P, faces = CH.malha_solido(m, c)                                 # antes: ValueError ao clicar no Chanfro
    assert len(P) and len(faces)
    rs = CH.regioes_da(m, c)[1]
    XY, quads, _ = malha_2d(rs[0]["anel"], rs[0]["furos"], tamanho=4000 / 1.5)
    assert len(quads)
