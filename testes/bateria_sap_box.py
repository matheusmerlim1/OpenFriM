"""Bateria de RAZÕES OpenFriM × SAP2000 do tubo retangular/quadrado (Box/Tube, canto vivo) pela AISC 360-16
(N, mm; combinação C1; valores do SAP2000 26 gravados em bateria_sap_box.json — o SAP2000 não é preciso para rodar):

- quadrado_compacto: pilar em balanço de tubo 150 × 150 × 6,3 com compressão e forças laterais nos dois eixos;
- alma_esbelta: viga biapoiada 500 × 150 × 3 (mesa e alma esbeltas) com carga distribuída e compressão, e viga
  400 × 150 × 3 (alma não compacta) com a mesma carga;
- compressao_esbelta: pilares birrotulados 200 × 200 × 3 e 250 × 150 × 3 só com compressão (área efetiva E7);
- biaxial_compressao: pilar em balanço 150 × 100 × 4 com compressão alta e flexão nos dois eixos (H1-1a);
- cortante_alto: balanço curto 200 × 100 × 2,5 com força alta nos dois eixos (Cv2 inelástico);
- tracao_flexao: balanço horizontal 200 × 100 × 4 com tração e flexão;
- torcao: balanço 200 × 200 × 5 (mesa não compacta) com flexão e torção acima de 20 % de Tc (H3-6);
- pilares_curtos: 10 pilares birrotulados só com compressão (tubos de parede fina, 200 a 6 000 mm: E7 com Fcr ≈ Fy
  até a flambagem global);
- torcao_varias: torção com flexão biaxial, com compressão alta, com tração e com parede esbelta (H3-5);
- vigas_longas: vigas biapoiadas de 12 a 15 m (sem flambagem lateral com torção no SAP2000);
- mistos: mesa com λ entre 1,40 e 1,49·√(E/Fy) (F7-2, não Seff), paredes de espessuras diferentes (tf ≠ tw) e
  tubo do catálogo com raio (o SAP2000 dimensiona com as propriedades de canto vivo).
(*) No SAP2000 o pilar curto de "mistos" tinha a torção livre nas duas pontas (sem carga de torção: o SAP2000
resolve); o solver do programa acusa matriz singular nesse modelo, então o topo prende a rotação em torno do eixo —
os esforços (só compressão) e as razões ficam os mesmos.
"""
from __future__ import annotations

import numpy as np

from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from nucleo.sap.props_sap import props_sap
from testes.bateria_sap_modelos import FIXO, ROTULA, _base, _combo, _dist
from testes.bateria_sap_modelos_r25 import tubo_ret


def _balanco(m, sec: str, x: float, comp: float, vertical: bool, carga, p: Padrao):
    """Barra em balanço com base fixa em (x, 0, 0) e a carga nodal [Fx Fy Fz Mx My Mz] na ponta."""
    a = NB.adicionar_no(m, x, 0, 0)
    b = NB.adicionar_no(m, x, 0, comp) if vertical else NB.adicionar_no(m, x + comp, 0, 0)
    NB.adicionar_barra(m, a, b, sec)
    m.restricoes[a] = FIXO
    p.nos.append((b, np.array(carga, float)))


def _modelo(secoes: dict, montar) -> object:
    m = _base(0.0)
    for nome, dims in secoes.items():
        m.secoes[nome] = tubo_ret(nome, *dims)
    p = Padrao("P", 0.0)
    montar(m, p)
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def quadrado_compacto():
    return _modelo({"Q": (150.0, 150.0, 6.3)}, lambda m, p: _balanco(
        m, "Q", 0, 3000.0, True, [5000.0, 3000.0, -80000.0, 0, 0, 0], p))


def _viga(m, p, sec, y, L, q, P):
    a, b = NB.adicionar_no(m, 0, y, 0), NB.adicionar_no(m, L, y, 0)
    f = NB.adicionar_barra(m, a, b, sec)
    m.restricoes[a] = (True, True, True, True, False, False)
    m.restricoes[b] = (False, True, True, False, False, False)
    p.barras.append(_dist(f, q, L=L))
    p.nos.append((b, np.array([P, 0, 0, 0, 0, 0])))


def alma_esbelta():
    def montar(m, p):
        _viga(m, p, "E5", 0, 6000.0, 10.0, -20000.0)
        _viga(m, p, "E4", 2000, 6000.0, 10.0, -20000.0)
    return _modelo({"E5": (500.0, 150.0, 3.0), "E4": (400.0, 150.0, 3.0)}, montar)


def compressao_esbelta():
    def montar(m, p):
        for k, (sec, x) in enumerate((("S1", 0.0), ("S2", 2000.0))):
            a, b = NB.adicionar_no(m, x, 0, 0), NB.adicionar_no(m, x, 0, 3000.0)
            NB.adicionar_barra(m, a, b, sec)
            m.restricoes[a] = ROTULA
            m.restricoes[b] = (True, True, False, True, False, False)
            p.nos.append((b, np.array([0, 0, -100000.0, 0, 0, 0])))
    return _modelo({"S1": (200.0, 200.0, 3.0), "S2": (250.0, 150.0, 3.0)}, montar)


def biaxial_compressao():
    return _modelo({"B": (150.0, 100.0, 4.0)}, lambda m, p: _balanco(
        m, "B", 0, 4000.0, True, [2000.0, 1000.0, -120000.0, 0, 0, 0], p))


def cortante_alto():
    return _modelo({"V": (200.0, 100.0, 2.5)}, lambda m, p: _balanco(
        m, "V", 0, 400.0, False, [0, 25000.0, -60000.0, 0, 0, 0], p))


def tracao_flexao():
    return _modelo({"T": (200.0, 100.0, 4.0)}, lambda m, p: _balanco(
        m, "T", 0, 2000.0, False, [150000.0, 1000.0, -5000.0, 0, 0, 0], p))


def torcao():
    return _modelo({"R": (200.0, 200.0, 5.0)}, lambda m, p: _balanco(
        m, "R", 0, 2000.0, False, [0, 0, -15000.0, 15.0e6, 0, 0], p))


def tubo2(nome: str, d: float, b: float, tf: float, tw: float) -> dict:
    """Box/Tube de canto vivo com mesas (tf) e almas (tw) de espessuras diferentes."""
    s = dict(SectionName=nome, Material="A36", Shape="Box/Tube", t3=d, t2=b, tf=tf, tw=tw, Cw=0.0)
    p = props_sap(s)
    bi, di = b - 2 * tw, d - 2 * tf
    s.update(p, S33=p["I33"] / (d / 2), S22=p["I22"] / (b / 2), Z33=(b * d * d - bi * di * di) / 4,
             Z22=(d * b * b - di * bi * bi) / 4)
    return s


# tubo 140 × 80 × 5,4 com cantos arredondados (propriedades pelo contorno, como as de um catálogo com raio)
RHS_COM_RAIO = dict(Material="A36", Shape="Box/Tube", t3=140.0, t2=80.0, tf=5.4, tw=5.4, Area=2209.2139780853086,
                    I33=5619658.670157285, I22=2330382.8296873504, S33Top=80280.83814510408,
                    S33Bot=80280.83814510408, S22Left=58259.57074218376, S22Right=58259.57074218376,
                    Z33=99771.64967911194, Z22=67385.63033655261, Cw=0.0, TorsConst=5205109.257994645,
                    AS2=1512.0, AS3=864.0)


def _pilar(m, p, sec, x, L, P):
    a, b = NB.adicionar_no(m, x, 0, 0), NB.adicionar_no(m, x, 0, L)
    NB.adicionar_barra(m, a, b, sec)
    m.restricoes[a] = ROTULA
    m.restricoes[b] = (True, True, False, True, False, False)
    p.nos.append((b, np.array([0, 0, P, 0, 0, 0])))


PILARES = [((200, 200, 3), 200), ((200, 200, 3), 1000), ((200, 200, 3), 3000), ((200, 200, 3), 6000),
           ((250, 150, 3), 200), ((300, 300, 5), 200), ((150, 150, 3), 200), ((500, 150, 3), 200),
           ((150, 150, 3), 2500), ((300, 300, 5), 4000)]


def pilares_curtos():
    def montar(m, p):
        for k, (_, L) in enumerate(PILARES):
            _pilar(m, p, f"C{k}", k * 1000.0, float(L), -50000.0)
    return _modelo({f"C{k}": tuple(map(float, d)) for k, (d, _) in enumerate(PILARES)}, montar)


def torcao_varias():
    def montar(m, p):
        _balanco(m, "A", 0, 1500.0, False, [0, 4000.0, -8000.0, 6.0e6, 0, 0], p)
        _balanco(m, "B", 3000.0, 2000.0, True, [1000.0, 0, -250000.0, 0, 0, 9.0e6], p)
        _balanco(m, "B", 6000.0, 2000.0, True, [1000.0, 0, 200000.0, 0, 0, 9.0e6], p)
        _balanco(m, "D", 9000.0, 1000.0, False, [0, 0, -1000.0, 4.0e6, 0, 0], p)
    return _modelo({"A": (200.0, 100.0, 4.0), "B": (150.0, 150.0, 5.0), "D": (300.0, 100.0, 2.5)}, montar)


def vigas_longas():
    def montar(m, p):
        for k, L in enumerate((12000.0, 12000.0, 15000.0)):
            _viga(m, p, f"L{k}", k * 2000.0, L, 2.0, 0.0)
    return _modelo({"L0": (300.0, 100.0, 6.3), "L1": (400.0, 100.0, 3.0), "L2": (500.0, 100.0, 4.0)}, montar)


def mistos():
    def montar(m, p):
        m.secoes["K2"], m.secoes["K4"] = tubo2("K2", 300.0, 150.0, 6.0, 3.0), tubo2("K4", 300.0, 150.0, 3.0, 6.0)
        cat = "RHS_140_x_80_x_5,4"
        m.secoes[cat] = dict(RHS_COM_RAIO, SectionName=cat)
        _pilar(m, p, "K0", 0.0, 200.0, -50000.0)
        m.restricoes[max(m.juntas)] = (True, True, False, True, False, True)   # torção presa no topo (*)
        _viga(m, p, "K0", 2000.0, 3000.0, 2.0, 0.0)
        _viga(m, p, "K2", 4000.0, 4000.0, 10.0, -20000.0)
        p.barras.append(_dist(max(m.barras), 1.0, L=4000.0, dirv=np.array([0, 1.0, 0])))
        _balanco(m, cat, 5000.0, 2000.0, False, [-20000.0, 1000.0, -3000.0, 1.5e6, 0, 0], p)
        _balanco(m, "K4", 9000.0, 3000.0, True, [3000.0, 2000.0, -100000.0, 0, 0, 2.0e6], p)
    return _modelo({"K0": (150.0, 150.0, 3.5)}, montar)


CASOS = {"quadrado_compacto": quadrado_compacto, "alma_esbelta": alma_esbelta,
         "compressao_esbelta": compressao_esbelta, "biaxial_compressao": biaxial_compressao,
         "cortante_alto": cortante_alto, "tracao_flexao": tracao_flexao, "torcao": torcao,
         "pilares_curtos": pilares_curtos, "torcao_varias": torcao_varias, "vigas_longas": vigas_longas,
         "mistos": mistos}
