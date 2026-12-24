"""Bateria OpenFriM × SAP2000, casos novos da r25 (N, mm; combinação C1; valores do SAP2000 26 gravados em
bateria_sap_valores.json com as mesmas chaves):

- portico_flt: pórtico plano de alma cheia com viga W310X38.7 de 10 m sem travamento lateral (Lb = vão: flambagem
  lateral com torção governa a viga), pilares W250X32.7, vento no topo e força fora do plano;
- balanco_tubo_ret: balanço de tubo retangular 200 × 100 × 6,3 com flexão biaxial, compressão e torção na ponta;
- portico_tubo_ret: pórtico espacial de 4 pilares de tubo quadrado 150 × 150 × 6,3 e vigas de tubo retangular
  200 × 100 × 4,8, cargas distribuídas e laterais em X e Y;
- viga_biaxial_w: viga W250X32.7 biapoiada de 5 m com carga vertical, lateral (eixo fraco) e compressão;
- balanco_pipe: balanço de tubo Ø 168,3 × 7,1 com flexão nos dois eixos, compressão e torção na ponta.
Razões só dos perfis que o OpenFriM verifica (I, U, tubo circular, cantoneira): o tubo retangular (Box/Tube) não
tem verificação no programa (pendente) — nos dois casos dele compara-se a análise; as razões do SAP2000 deles ficam
gravadas no .json (balanco_tubo_ret 1,2553; portico_tubo_ret 0,10–0,34) para quando o Box/Tube for verificado."""
from __future__ import annotations

import numpy as np

from nucleo.conversor_sap import CargaPonto, Padrao
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.secoes import secao_parametrica
from nucleo.sap.props_sap import props_sap
from testes.bateria_sap_modelos import FIXO, _base, _combo, _dist, _sec


def tubo_ret(nome: str, d: float, b: float, t: float) -> dict:
    """Tubo retangular (Box/Tube, canto vivo) com as propriedades que o SAP2000 recalcula pelas dimensões."""
    s = dict(SectionName=nome, Material="A36", Shape="Box/Tube", t3=d, t2=b, tf=t, tw=t, Cw=0.0)
    p = props_sap(s)
    bi, di = b - 2 * t, d - 2 * t
    s.update(p, S33=p["I33"] / (d / 2), S22=p["I22"] / (b / 2), Z33=(b * d * d - bi * di * di) / 4,
             Z22=(d * b * b - di * bi * bi) / 4)
    return s


def portico_flt():
    m = _base()
    _sec(m, "P", "W250X32.7")
    _sec(m, "V", "W310X38.7")
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 10000, 0, 0)
    c, d = NB.adicionar_no(m, 0, 0, 4000), NB.adicionar_no(m, 10000, 0, 4000)
    NB.adicionar_barra(m, a, c, "P")
    NB.adicionar_barra(m, b, d, "P")
    v = NB.adicionar_barra(m, c, d, "V")
    m.restricoes[a] = FIXO
    m.restricoes[b] = FIXO
    p = Padrao("P", 0.0)
    p.barras.append(_dist(v, 8.0, L=10000.0))
    p.nos.append((c, np.array([6000.0, 0, 0, 0, 0, 0])))
    p.pontos.append(CargaPonto(v, np.array([0, 1.0, 0]), 5000.0, 1000.0))
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def balanco_tubo_ret():
    m = _base()
    m.secoes["R"] = tubo_ret("R", 200.0, 100.0, 6.3)
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 2500, 0, 0)
    NB.adicionar_barra(m, a, b, "R")
    m.restricoes[a] = FIXO
    p = Padrao("P", 0.0)
    p.nos.append((b, np.array([-30000.0, 4000.0, -10000.0, 1.5e6, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def portico_tubo_ret():
    m = _base()
    m.secoes["C"] = tubo_ret("C", 150.0, 150.0, 6.3)
    m.secoes["V"] = tubo_ret("V", 200.0, 100.0, 4.8)
    xy = [(0, 0), (4000, 0), (4000, 3000), (0, 3000)]
    base = [NB.adicionar_no(m, x, y, 0) for x, y in xy]
    topo = [NB.adicionar_no(m, x, y, 3500) for x, y in xy]
    for a, t in zip(base, topo):
        NB.adicionar_barra(m, a, t, "C")
        m.restricoes[a] = FIXO
    vs = [NB.adicionar_barra(m, topo[k], topo[(k + 1) % 4], "V") for k in range(4)]
    p = Padrao("P", 0.0)
    for k, f in enumerate(vs):
        p.barras.append(_dist(f, 5.0, L=4000.0 if k % 2 == 0 else 3000.0))
    p.nos.append((topo[0], np.array([5000.0, 3000.0, 0, 0, 0, 0])))
    p.nos.append((topo[2], np.array([0, 0, -15000.0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def viga_biaxial_w():
    m = _base()
    _sec(m, "V", "W250X32.7")
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 5000, 0, 0)
    f = NB.adicionar_barra(m, a, b, "V")
    m.restricoes[a] = (True, True, True, True, False, False)
    m.restricoes[b] = (False, True, True, False, False, False)
    p = Padrao("P", 0.0)
    p.barras.append(_dist(f, 6.0, L=5000.0))
    p.barras.append(_dist(f, 1.5, L=5000.0, dirv=np.array([0, 1.0, 0])))
    p.nos.append((b, np.array([-30000.0, 0, 0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def balanco_pipe():
    m = _base()
    m.secoes["T"] = secao_parametrica("T", "Pipe", "A36", 168.3, 0, 0, 7.1)
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 0, 0, 3000)
    NB.adicionar_barra(m, a, b, "T")
    m.restricoes[a] = FIXO
    p = Padrao("P", 0.0)
    p.nos.append((b, np.array([3000.0, -2000.0, -40000.0, 0, 0, 2.0e6])))
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


CASOS = {"portico_flt": portico_flt, "balanco_tubo_ret": balanco_tubo_ret, "portico_tubo_ret": portico_tubo_ret,
         "viga_biaxial_w": viga_biaxial_w, "balanco_pipe": balanco_pipe}
FLAMB = ("portico_flt", "portico_tubo_ret")
RAZOES = ("portico_flt", "viga_biaxial_w", "balanco_pipe")
