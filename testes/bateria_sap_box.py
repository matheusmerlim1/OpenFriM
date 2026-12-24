"""Bateria de RAZÕES OpenFriM × SAP2000 do tubo retangular/quadrado (Box/Tube, canto vivo) pela AISC 360-16
(N, mm; combinação C1; valores do SAP2000 26 gravados em bateria_sap_box.json — o SAP2000 não é preciso para rodar):

- quadrado_compacto: pilar em balanço de tubo 150 × 150 × 6,3 com compressão e forças laterais nos dois eixos;
- alma_esbelta: viga biapoiada 500 × 150 × 3 (mesa e alma esbeltas) com carga distribuída e compressão, e viga
  400 × 150 × 3 (alma não compacta) com a mesma carga;
- compressao_esbelta: pilares birrotulados 200 × 200 × 3 e 250 × 150 × 3 só com compressão (área efetiva E7);
- biaxial_compressao: pilar em balanço 150 × 100 × 4 com compressão alta e flexão nos dois eixos (H1-1a);
- cortante_alto: balanço curto 200 × 100 × 2,5 com força alta nos dois eixos (Cv2 inelástico);
- tracao_flexao: balanço horizontal 200 × 100 × 4 com tração e flexão;
- torcao: balanço 200 × 200 × 5 (mesa não compacta) com flexão e torção acima de 20 % de Tc (H3-6).
"""
from __future__ import annotations

import numpy as np

from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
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


CASOS = {"quadrado_compacto": quadrado_compacto, "alma_esbelta": alma_esbelta,
         "compressao_esbelta": compressao_esbelta, "biaxial_compressao": biaxial_compressao,
         "cortante_alto": cortante_alto, "tracao_flexao": tracao_flexao, "torcao": torcao}
