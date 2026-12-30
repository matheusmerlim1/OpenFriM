"""Rodada 9b (30/dez — coordenador, recortes ampliados do basket E): a chamada do "Item 7" vinha da direita e
atravessava o tubo vertical (Item 5) — tem de chegar à diagonal pelo lado livre, numa coluna à esquerda; e a linha
fina contínua da diagonal até o centro do nó (a perna do ângulo sobre a linha de centro) tem de ser traço-ponto.
Cada parte com o seu teste, em vistas sintéticas."""
import types

import numpy as np

from nucleo.detalhe import arco_livre as AL, chamada_livre as CL, chamada_livrar as CLV, cotas_usuario as CU
from nucleo.detalhe import rotulos_esq as RE


def _geo():
    """Banzo horizontal (y de -10 a 0), tubo vertical (x de -3 a 3) subindo dele e uma diagonal à esquerda cuja
    aresta de baixo termina NA aresta de cima do banzo (a "rente" que a enganava)."""
    cont = [[(-22, 0), (22, 0)], [(-22, -10), (22, -10)],            # banzo (0)
            [(-3, 0), (-3, 22)], [(3, 0), (3, 22)],                    # tubo vertical (1)
            [(-21.6, 4.0), (-17.1, 0.0)], [(-19.4, 10.3), (-7.3, 0.0)]]  # diagonal (2)
    eixos = [[(-22, -5), (22, -5)], [(0, -5), (0, 22)], [(-20.7, 7.3), (0, -5)]]
    return types.SimpleNamespace(barras=[1, 2, 3], dono=np.array([0, 0, 1, 1, 2, 2]),
                                 contorno=np.asarray(cont, float), eixos=np.asarray(eixos, float), eixos_vis=None,
                                 blocos=None)


def test_diagonal_so_alcancavel_pela_esquerda():
    """O ponto da diagonal na aresta do banzo "passava" para a direita rente à aresta: agora não conta."""
    assert RE.precisa(_geo(), (0.0, 0.0), 22.0)


def test_perna_sobre_a_linha_de_centro_nao_se_desenha():
    geo = _geo()
    v = types.SimpleNamespace(geo=geo, cx=0.0, cy=0.0, escala=1.0)
    o = (0.0, -5.0)
    d = np.array([-20.7, 12.3]) / np.hypot(-20.7, 12.3)
    a = {"tipo": "dang", "texto": "50,3°", "lado": 13.0, "pts": [o, (0.0, 4.0), tuple(np.add(o, 9 * d))]}
    AL.eixo_nas_pernas(v, [a])
    assert a["eixo_ate"][0] > 14.5 and a["eixo_ate"][1] > 14.5     # as duas pernas correm sobre linhas de centro

    def pernas(c):
        return [p for p in CU.prims(dict(c, tipo="uang")) if p[0] == "l" and np.hypot(p[1] - o[0], p[2] - o[1]) < 1e-6]
    assert pernas(a) == []                                          # o traço-ponto do eixo fica à vista
    assert len(pernas(dict(a, eixo_ate=None))) == 2                 # sem linha de centro: a perna cheia
    assert len(pernas(dict(a, lado=24.0))) == 1                     # passa do fim do eixo da diagonal (25,5 > 24,1)
    vv = types.SimpleNamespace(geo=geo, cx=0.0, cy=0.0, escala=1.0, meia=(25.0, 25.0))
    assert len(CL.pernas(vv, [a])) == 2                             # para as conferências a perna continua lá


def test_escolher_acha_o_ponto_limpo_entre_os_pulados():
    """Basket E: o único ponto sem defeito era um dos 2 em cada 3 que a busca rápida pula."""
    X = object.__new__(CLV._Ctx)
    X.pts = {1: [((float(i), 0.0), 0.0) for i in range(12)]}
    X.custo = lambda c, p, q=None, teto=None: (0, 0, 0, 0, 0, 0) if p[0] == 10.0 else (0, 0, 0, 1, 0, 0)
    c = {"barra": 1, "pos": (30.0, 0.0), "ponta": (0.0, 0.0)}
    X.escolher(c)
    assert c["ponta"] == (10.0, 0.0)


def _vista_t(circulo=40.0):
    eixos = [[[0, -20], [0, 20]], [[-20, 0], [0, 0]]]
    cont = [[[2, -20], [2, 20]], [[-2, -20], [-2, 20]], [[-20, 1.5], [-2, 1.5]], [[-20, -1.5], [-2, -1.5]]]
    geo = types.SimpleNamespace(barras=["m", "h"], eixos=np.asarray(eixos, float), contorno=np.asarray(cont, float),
                                dono=np.array([0, 0, 1, 1]), blocos=None, eixos_vis=None, caixa=(-20, -20, 20, 20))
    return types.SimpleNamespace(geo=geo, cx=0.0, cy=0.0, escala=1.0, meia=(25.0, 25.0), circulo=circulo,
                                 cotas=[], titulo="DETALHE X", id="lig:1", linhas_ang=[], evitar_pontas=[])


def test_arco_sai_de_baixo_da_chamada():
    """A chamada (vinda da esquerda) cruzava o arco do ângulo: o arco vai para um raio em que ela não o cruza."""
    v = _vista_t()
    a = {"tipo": "dang", "texto": "30°", "pts": [(0.0, 0.0), (0.0, -10.0), (-8.66, -5.0)], "lado": 13.0}
    AL.marcar(v, [a])
    c = {"tipo": "drot", "barra": "h", "texto": "Item 7", "ponta": (-6.0, -1.5), "pos": (-45.0, -40.0)}
    A = AL._arco(v, a)
    import nucleo.detalhe.detalhe_lugar as DL
    assert DL.cruzamentos(c["ponta"], c["pos"], A).any()
    AL.afastar(v, [c], [], [a])
    assert not DL.cruzamentos(c["ponta"], c["pos"], AL._arco(v, a)).any()
    assert not CL.perto(c["ponta"], (np.zeros((0, 2)), AL._arco(v, a)))
