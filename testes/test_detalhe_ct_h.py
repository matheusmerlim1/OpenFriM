"""Rodada 9b (30/dez — coordenador, recortes ampliados do CT H): "os tubos 4 e 7 se sobrepõem no mesmo setor, o arco
α atravessa as chamadas e a chamada da solda '3' sobe por dentro do nó". O texto do ângulo vai para FORA do setor
quando no meio dele cai numa peça (nucleo/detalhe/angulo_lugar), a seta da solda não sai rente a uma aresta da junta
(detalhe_lugar._rentes) e, se uma chamada só passa cruzando a seta da solda, o símbolo anda ao longo da seta
(chamada_livrar._solda_mais_longe). Cada parte com o seu teste."""
import math
import types

import numpy as np

from nucleo.detalhe import angulo_lugar as AG, chamada_livrar as CLV, cotas_usuario as CU, detalhe_lugar as DL


def _tubo(ang_graus, r=1.6, L=22.0):
    d = np.array([math.cos(math.radians(ang_graus)), math.sin(math.radians(ang_graus))])
    n = np.array([-d[1], d[0]]) * r
    return [[n, d * L + n], [-n, d * L - n]]


def test_texto_do_angulo_fora_do_setor_ocupado():
    """Ângulo de 34° entre a horizontal e uma diagonal, com outro tubo (a 17°, no meio do setor) — o texto do meio
    cairia no tubo: vai para fora do setor e o arco se estende até ele."""
    S = np.asarray(_tubo(17.0, L=30.0), float).reshape(-1, 2, 2)     # até o círculo
    o = (0.0, 0.0)
    c = {"tipo": "dang", "texto": "α", "lado": 7.0,
         "pts": [o, (9.0, 0.0), (9.0 * math.cos(math.radians(34)), 9.0 * math.sin(math.radians(34)))]}
    AG.angulos([c], S, [], rmax=30.0)
    assert c.get("txt_fora")
    ps = CU.prims(dict(c, tipo="uang"))
    t = next(p for p in ps if p[0] == "t")
    ang = math.degrees(math.atan2(t[2] + 1.2, t[1]))
    assert not (0.0 <= ang <= 34.0)                                 # fora do setor
    r = DL.caixa_texto(t[1], t[2], "α")
    assert not DL.ret_segs(r, S)                                     # e fora do tubo
    sem = dict(c)
    sem.pop("txt_fora")
    arcos = [p for p in ps if p[0] == "l"]
    assert len(arcos) > len([p for p in CU.prims(dict(sem, tipo="uang")) if p[0] == "l"])   # o arco estendido


def test_texto_no_meio_quando_o_setor_esta_livre():
    c = {"tipo": "dang", "texto": "34°", "lado": 7.0, "pts": [(0.0, 0.0), (9.0, 0.0), (7.46, 5.03)]}
    AG.angulos([c], np.zeros((0, 2, 2)), [], rmax=30.0)
    assert not c.get("txt_fora")


def test_arestas_que_saem_da_junta():
    S = np.asarray([[[0.0, 0.0], [0.0, -10.0]], [[5.0, 5.0], [0.0, 0.0]], [[3.0, 3.0], [9.0, 3.0]]], float)
    R = DL._rentes((0.0, 0.0), S)
    assert len(R) == 2                                               # a terceira não passa na junta
    u = np.array([math.cos(math.radians(-76)), math.sin(math.radians(-76))])
    assert (R @ u > DL.COS_RENTE).any()                              # a 14° da aresta vertical: rente
    u = np.array([math.cos(math.radians(-45)), math.sin(math.radians(-45))])
    assert not (R @ u > DL.COS_RENTE).any()


def test_simbolo_da_solda_troca_de_caixa():
    s = {"tipo": "dsolda", "ponta": (0.0, 0.0), "pos": (5.0, -5.0)}
    velha = DL.caixa_solda(5.0, -5.0, 1.0)
    ocup = [velha, DL.caixa_texto(40.0, 40.0, "x")]
    CLV._trocar_caixa(ocup, s, (8.0, -8.0))
    assert s["pos"] == (8.0, -8.0) and len(ocup) == 2
    assert not any(abs(r.x - velha.x) + abs(r.y - velha.y) < 0.05 for r in ocup)


def _vista():
    """Montante vertical "m" (x de −1 a 1) e um tubo "d" saindo dele para a direita e para baixo."""
    cont = [[(-1, -20), (-1, 20)], [(1, -20), (1, 20)], [(1, 2), (15, -12)], [(1, 6), (17, -10)]]
    eixos = [[(0, -20), (0, 20)], [(0, 4), (16, -11)]]
    geo = types.SimpleNamespace(barras=["m", "d"], dono=np.array([0, 0, 1, 1]), contorno=np.asarray(cont, float),
                                eixos=np.asarray(eixos, float), eixos_vis=None, blocos=None)
    return types.SimpleNamespace(geo=geo, cx=0.0, cy=0.0, escala=1.0, meia=(25.0, 25.0), circulo=25.0)


def test_cache_devolve_o_lugar_do_simbolo():
    v = _vista()
    c = {"tipo": "drot", "texto": "Item 29", "barra": "m", "ponta": (1.0, -5.0), "pos": (30.0, -6.0)}
    s = {"tipo": "dsolda", "ponta": (1.0, 2.0), "pos": (6.0, -8.0)}
    CLV._CACHE.clear()
    CLV.livrar(v, [c], [s], [])
    p1, q1 = c["ponta"], s["pos"]
    c2 = {"tipo": "drot", "texto": "Item 29", "barra": "m", "ponta": (1.0, -5.0), "pos": (30.0, -6.0)}
    s2 = {"tipo": "dsolda", "ponta": (1.0, 2.0), "pos": (6.0, -8.0)}
    CLV.livrar(v, [c2], [s2], [])                                    # o mesmo detalhe de novo: do cache
    assert c2["ponta"] == p1 and tuple(s2["pos"]) == tuple(q1)
