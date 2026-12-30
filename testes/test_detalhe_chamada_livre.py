"""Rodada 8b (29/dez, coordenador, nos recortes ampliados): a chamada chega na peça pelo lado livre, sem cruzar outra
peça nem passar por dentro dela (CT D/G "Item 1", CT K "Item 35"); a seta fica a 3 mm de nó, canto, arco de ângulo e
outra seta (CT A "Item 1", CT H "Item 4", basket E "Item 7"); texto de cota/ângulo fora das linhas e do círculo do
detalhe (basket E "156", CT I "38", CT F "48,7°"). Cada correção com o seu teste, em vistas sintéticas."""
import types

import numpy as np

from nucleo.detalhe import arco_livre as AL, chamada_livre as CL, chamada_livrar as CLV, conferir_chamadas as CCH
from nucleo.detalhe import detalhe_rota as DR


def _tubo(x0, y0, x1, y1, r):
    """Arestas (2 linhas) de um tubo de eixo (x0, y0)→(x1, y1) e raio r."""
    d = np.array([x1 - x0, y1 - y0], float)
    n = np.array([-d[1], d[0]]) / np.hypot(*d) * r
    a, b = np.array([x0, y0], float), np.array([x1, y1], float)
    return [[a + n, b + n], [a - n, b - n]]


def _vista(circulo=None):
    """T: montante vertical "m" (Ø 4, x = 0) e tubo horizontal "h" (Ø 3) chegando nele pela esquerda (escala 1)."""
    eixos = [[[0, -20], [0, 20]], [[-20, 0], [0, 0]]]
    cont = _tubo(0, -20, 0, 20, 2.0) + [[[-20, 1.5], [-2, 1.5]], [[-20, -1.5], [-2, -1.5]]]
    geo = types.SimpleNamespace(barras=["m", "h"], eixos=np.asarray(eixos, float), contorno=np.asarray(cont, float),
                                dono=np.array([0, 0, 1, 1]), blocos=None, caixa=(-20, -20, 20, 20))
    return types.SimpleNamespace(geo=geo, cx=0.0, cy=0.0, escala=1.0, meia=(25.0, 25.0), circulo=circulo,
                                 cotas=[], titulo="DETALHE X", id="lig:1", linhas_ang=[], evitar_pontas=[])


def _des(v):
    fo = types.SimpleNamespace(numero=1, vistas=[v])
    return types.SimpleNamespace(folhas=[fo])


def test_nos_e_cantos_do_t():
    v = _vista()
    assert any(np.allclose(n, (0.0, 0.0)) for n in CL.nos(v))
    K = CL.cantos(v)
    assert any(np.allclose(k, (-2.0, 1.5)) for k in K) and any(np.allclose(k, (-2.0, -1.5)) for k in K)


def test_seta_no_canto_vai_para_o_meio_da_peca():
    v = _vista(circulo=22.0)
    c = {"tipo": "drot", "barra": "h", "texto": "Item 1", "ponta": (-2.5, 1.5), "pos": (-30.0, 6.0)}
    H = CL.perigos(v, c)
    assert CL.perto(c["ponta"], H)                                      # o "Item 1" do CT A, no encontro
    v.cotas = [c]
    assert CCH.seta_perto(_des(v))
    CLV.livrar(v, [c], [])
    assert not CL.perto(c["ponta"], CL.perigos(v, c))
    assert abs(c["ponta"][1]) == 1.5 and c["ponta"][0] < -5.0           # na aresta, longe do montante
    assert CCH.seta_perto(_des(v)) == []


def test_chamada_que_atravessa_o_montante_e_a_conferencia():
    v = _vista(circulo=22.0)
    c = {"tipo": "drot", "barra": "h", "texto": "Item 1", "ponta": (-10.0, 1.5), "pos": (30.0, 3.0)}
    assert CL.cruza_pecas(v, c, c["ponta"], c["pos"]) >= 2              # as 2 arestas do montante
    v.cotas = [c]
    assert CCH.chamada_cruza_peca(_des(v)) == []                        # pela direita não há rota livre
    c["pos"] = (-30.0, 20.0)
    c["ponta"] = (-10.0, -1.5)                                          # coluna da esquerda: atravessa o próprio tubo
    assert CL.cruza_pecas(v, c, c["ponta"], c["pos"]) == 0
    c["ponta"] = (-10.0, 1.5)
    m = {"tipo": "drot", "barra": "m", "texto": "Item 2", "ponta": (2.0, -8.0), "pos": (-30.0, 12.0)}
    v.cotas = [c, m]
    assert any("Item 2" in x for x in CCH.chamada_cruza_peca(_des(v)))   # cruza o tubo "h" com rota livre
    CLV.livrar(v, [c, m], [])
    assert CL.cruza_pecas(v, m, m["ponta"], m["pos"]) == 0             # a seta do "Item 2" vai para a aresta livre
    assert m["ponta"][0] < 0


def test_passar_por_dentro_de_outra_peca_conta():
    v = _vista()
    c = {"tipo": "drot", "barra": "m", "texto": "Item 2", "ponta": (-2.0, 0.5), "pos": (-30.0, 0.5)}
    Q = CL.cascos(v, "m")
    assert CL.por_dentro(c["ponta"], c["pos"], Q) == 1                  # CT K: por dentro do U horizontal
    assert CL.por_dentro((-2.0, 5.0), (-30.0, 5.0), Q) == 0


def test_tubo_de_topo_dentro_do_montante_nao_tem_lado_livre():
    v = _vista()
    t = np.linspace(0.0, 2 * np.pi, 13)
    circ = np.stack([np.cos(t), np.sin(t)], 1) * 1.2 + [0.0, 5.0]
    v.geo.barras = ["m", "h", "t"]
    v.geo.eixos = np.concatenate([v.geo.eixos, [[[0.0, 5.0], [0.0, 5.0]]]])
    v.geo.contorno = np.concatenate([v.geo.contorno, np.stack([circ[:-1], circ[1:]], 1)])
    v.geo.dono = np.concatenate([v.geo.dono, np.full(12, 2)])
    assert CL.encerrada(v, "t") and not CL.encerrada(v, "h")            # CT G: "Item 1" de topo no montante
    K = CL.cantos(v)                                                    # e o eixo do montante cortando o círculo
    assert any(abs(k[0]) < 0.3 and abs(k[1] - 6.2) < 0.3 for k in K)


def test_perna_do_angulo_cruzando_a_aresta_e_um_canto():
    v = _vista()
    a = {"tipo": "dang", "texto": "α", "pts": [(0.0, 0.0), (-10.0, 0.0), (-6.0, -8.0)], "lado": 13.0}
    K = CL.cantos_pernas(v, [a])                                        # CT H: "Item 4" nesse cruzamento
    assert any(np.allclose(k, (-2.0, 0.0)) for k in K)                  # a perna horizontal na aresta do montante


def test_arco_muda_de_raio_quando_a_seta_encosta():
    v = _vista(circulo=40.0)
    a = {"tipo": "dang", "texto": "30°", "pts": [(0.0, 0.0), (0.0, -10.0), (-8.66, -5.0)], "lado": 10.0}
    AL.marcar(v, [a])
    o = AL._arco(v, a)
    p = tuple(o[len(o) // 3][0])                                        # basket E: a seta do "Item 7" no arco
    c = {"tipo": "drot", "barra": "h", "texto": "Item 7", "ponta": p, "pos": (-45.0, 20.0)}
    assert CL.perto(p, (np.zeros((0, 2)), AL._arco(v, a)))
    AL.afastar(v, [c], [], [a])
    assert a["lado"] != 10.0
    assert not CL.perto(p, (np.zeros((0, 2)), AL._arco(v, a)))
    assert len(v.linhas_ang) and len(v.evitar_pontas) == 2


def test_texto_da_cota_sai_de_cima_do_circulo():
    v = _vista(circulo=22.0)
    c = {"tipo": "h", "a": -2.0, "b": 2.0, "lado": 0.0, "base": -21.5, "texto": "156", "pa": -20.0, "pb": -20.0}
    L = CCH.linhas_vista(v)
    assert CCH.textos_sobre(v, c, L)                                    # basket E: "156" na linha do círculo
    v.cotas = [c]
    assert CCH.texto_sobre_linha(_des(v))
    DR.texto_fora_das_linhas(v, [c], [])
    assert not CCH.textos_sobre(v, c, L) and c["lado"] > 0.0
    assert CCH.texto_sobre_linha(_des(v)) == []


def test_texto_do_angulo_encostado_no_circulo_conta():
    v = _vista(circulo=22.0)
    a = {"tipo": "dang", "texto": "48,7°", "pts": [(0.0, 0.0), (0.0, -10.0), (-8.0, -6.0)], "lado": 17.0}
    v.cotas = [a]
    assert CCH.texto_sobre_linha(_des(v))                               # o texto passa da borda do círculo
    v.circulo = 40.0
    assert CCH.texto_sobre_linha(_des(v)) == []
    a["lado"] = 7.0                                                     # CT F: "48,7°" na aresta do montante
    assert CCH.texto_sobre_linha(_des(v))


def test_seta_na_aresta_de_outra_peca_e_ambigua():
    v = _vista(circulo=22.0)                                            # CT K: "Item 43" na aresta comum com o U
    v.geo.contorno = np.concatenate([v.geo.contorno, [[[-12.0, 1.5], [-8.0, 1.5]]]])
    v.geo.barras = ["m", "h", "u"]
    v.geo.eixos = np.concatenate([v.geo.eixos, [[[-10.0, 1.5], [-10.0, 1.5]]]])
    v.geo.dono = np.concatenate([v.geo.dono, [2]])
    c = {"tipo": "drot", "barra": "h", "texto": "Item 43", "ponta": (-10.0, 1.5), "pos": (-30.0, 8.0)}
    v.cotas = [c]
    assert CCH.seta_perto(_des(v))
    CLV.livrar(v, [c], [])
    assert CCH.seta_perto(_des(v)) == []
    assert abs(c["ponta"][0] + 10.0) >= 2.0 or c["ponta"][1] < 0
