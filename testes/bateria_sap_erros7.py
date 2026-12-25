"""Bateria OpenFriM × SAP2000 da caça de erros 7 (25/dez; valores do SAP2000 26 em bateria_sap_erros7.json — o
SAP2000 não é preciso para rodar). Recursos que a bateria ainda não tinha:

- viga_trapezio: viga W200X26.6 de 6 m (uma barra) com carga trapezoidal parcial, carga pontual inclinada fora do
  plano e peso próprio;
- portico_u: pórtico espacial de perfil U (C150X12.2) com os pilares girados 30° e a viga com ponto de inserção 8
  (meio do topo), forças laterais nos dois eixos e vertical na viga;
- recalque_deformacao: pórtico engastado com recalque (−8 mm e rotação) num pé e deformação axial imposta na viga;
- modificadores_offset: pórtico com modificadores de propriedade (I33 da viga × 0,5, área do pilar × 2), afastamento
  das pontas da viga (joint offset) e liberação de momento numa ponta da viga."""
from __future__ import annotations

import numpy as np

from nucleo.conversor_sap import CargaBarra, CargaPonto, Padrao
from nucleo.edicao import nos_barras as NB
from testes.bateria_sap_modelos import FIXO, _base, _combo, _dist, _sec


def viga_trapezio():
    m = _base()
    _sec(m, "W", "W200X26.6")
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 6000, 0, 0)
    v = NB.adicionar_barra(m, a, b, "W")
    m.restricoes[a] = (True, True, True, True, False, False)
    m.restricoes[b] = (False, True, True, False, False, False)
    p = Padrao("P", 0.0)
    p.barras.append(CargaBarra(v, np.array([0, 0, -1.0]), [(1000.0, 4500.0, 2.0, 8.0)]))
    p.pontos.append(CargaPonto(v, np.array([0, 0.6, -0.8]), 5000.0, 6000.0))
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def _portico(m, sec_p: str, sec_v: str, H: float = 3000.0, L: float = 4000.0):
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, L, 0, 0)
    c, d = NB.adicionar_no(m, 0, 0, H), NB.adicionar_no(m, L, 0, H)
    p1, p2 = NB.adicionar_barra(m, a, c, sec_p), NB.adicionar_barra(m, b, d, sec_p)
    v = NB.adicionar_barra(m, c, d, sec_v)
    m.restricoes[a] = m.restricoes[b] = FIXO
    return (a, b, c, d), (p1, p2, v)


def portico_u():
    m = _base()
    _sec(m, "U", "C150X12.2")
    (a, b, c, d), (p1, p2, v) = _portico(m, "U", "U")
    m.barras[p1]["ang"] = m.barras[p2]["ang"] = 30.0
    m.barras[v]["cardinal"] = 8
    p = Padrao("P", 0.0)
    p.barras.append(_dist(v, 3.0, L=4000.0))
    p.nos += [(c, np.array([3000.0, 1500.0, 0, 0, 0, 0])), (d, np.array([0, 1000.0, -2000.0, 0, 0, 0]))]
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def recalque_deformacao():
    m = _base(0.0)
    _sec(m, "W", "W200X26.6")
    (a, b, c, d), (p1, p2, v) = _portico(m, "W", "W")
    p = Padrao("P", 0.0)
    p.recalques.append((b, np.array([0, 0, -8.0, 0, 0.002, 0])))
    p.deformacoes.append((v, 3e-4))
    p.nos.append((c, np.array([2000.0, 0, 0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def modificadores_offset():
    m = _base()
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X26.6")
    (a, b, c, d), (p1, p2, v) = _portico(m, "P", "V", L=5000.0)
    m.barras[v]["mod"] = {"I3Mod": 0.5}
    m.barras[p2]["mod"] = {"AMod": 2.0}
    m.barras[v]["jt_off"] = {"sis": "GLOBAL", "i": [100.0, 0.0, 0.0], "j": [-100.0, 0.0, 0.0]}
    m.barras[v]["rel_j"] = ("M3J",)
    p = Padrao("P", 0.0)
    p.barras.append(_dist(v, 8.0, L=5000.0))
    p.nos.append((c, np.array([5000.0, 0, 0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


CASOS = {"viga_trapezio": viga_trapezio, "portico_u": portico_u, "recalque_deformacao": recalque_deformacao,
         "modificadores_offset": modificadores_offset}
FLAMB = ("portico_u", "modificadores_offset")
RAZOES = ("viga_trapezio", "portico_u", "recalque_deformacao", "modificadores_offset")
