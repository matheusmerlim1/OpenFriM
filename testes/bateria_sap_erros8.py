"""Bateria OpenFriM × SAP2000 da caça de erros 8 (25/dez; valores do SAP2000 26 em bateria_sap_erros8.json — o
SAP2000 não é preciso para rodar). Formas que a bateria ainda não tinha:

- portico_upe: pórtico espacial de U de abas paralelas fora da biblioteca do SAP2000 (UPE200: dimensões +
  modificadores no .$2k, JMod ≠ 1) com os pilares girados 30° e a viga no ponto de inserção 8;
- trelica_2l: treliça plana de dupla cantoneira (2L costas com costas, chapa de 8 mm) com peso próprio e cargas nos
  nós de cima;
- portico_tubo: pórtico espacial de tubo circular (Pipe 168,3 × 7,11) com forças laterais nos dois eixos e carga
  distribuída na viga."""
from __future__ import annotations

import numpy as np

from nucleo import trelica_perfis as TP
from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.secoes import secao_parametrica
from testes.bateria_sap_erros7 import _portico
from testes.bateria_sap_modelos import ROTULA, _base, _combo, _dist, _sec


def portico_upe():
    m = _base()
    _sec(m, "U", "UPE200")
    (a, b, c, d), (p1, p2, v) = _portico(m, "U", "U")
    m.barras[p1]["ang"] = m.barras[p2]["ang"] = 30.0
    m.barras[v]["cardinal"] = 8
    p = Padrao("P", 0.0)
    p.barras.append(_dist(v, 4.0, L=4000.0))
    p.nos += [(c, np.array([4000.0, 2000.0, 0, 0, 0, 0])), (d, np.array([0, 1500.0, -3000.0, 0, 0, 0]))]
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def trelica_2l():
    m = _base()
    for k, nome in (("BS", '2L 2"x3/16"+8'), ("AL", '2L 1.1/2"x1/8"+8')):
        m.secoes[k] = dict(TP.secao_parametrica(nome, "A36"), SectionName=k)
    inf = [NB.adicionar_no(m, k * 1000.0, 0, 0) for k in range(5)]
    sup = [NB.adicionar_no(m, k * 1000.0, 0, 700.0) for k in range(5)]
    for k in range(4):
        NB.adicionar_barra(m, inf[k], inf[k + 1], "BS")
        NB.adicionar_barra(m, sup[k], sup[k + 1], "BS")
        a, b = (inf[k], sup[k + 1]) if k < 2 else (inf[k + 1], sup[k])
        NB.adicionar_barra(m, a, b, "AL")
    for k in range(5):
        NB.adicionar_barra(m, inf[k], sup[k], "AL")
    m.restricoes[inf[0]] = ROTULA
    m.restricoes[inf[-1]] = (False, True, True, False, False, False)
    for n in sup + inf[1:-1]:
        m.restricoes[n] = (False, True, False, True, False, True)
    p = Padrao("P", 0.0)
    p.nos += [(n, np.array([0, 0, -8000.0, 0, 0, 0])) for n in sup]
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def portico_tubo():
    m = _base()
    m.secoes["T"] = secao_parametrica("T", "Pipe", "A36", 168.3, 0.0, 0.0, 7.11)
    (a, b, c, d), (p1, p2, v) = _portico(m, "T", "T", H=3500.0, L=5000.0)
    p = Padrao("P", 0.0)
    p.barras.append(_dist(v, 6.0, L=5000.0))
    p.nos += [(c, np.array([8000.0, 5000.0, 0, 0, 0, 0])), (d, np.array([0, 3000.0, 0, 0, 0, 2e6]))]
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


CASOS = {"portico_upe": portico_upe, "trelica_2l": trelica_2l, "portico_tubo": portico_tubo}
FLAMB = ("portico_upe", "trelica_2l", "portico_tubo")
RAZOES = ("portico_upe", "trelica_2l", "portico_tubo")
