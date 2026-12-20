"""Propriedades que o SAP2000 26 recalcula pelas dimensões (regressão 20/dez, galpão): área de cortante do tubo
(I·2t/Q, não A/2), AS3 do U = 2·bf·tf (no I continua 5/3·bf·tf) e tubo redondo exato (o do SOLIDWORKS vinha do
polígono, 0,3–0,6 % menor). Valores lidos do SAP2000 26 (PropFrame.GetSectProps)."""
import math

import pytest

from nucleo.edicao.secoes import as3_sap, normalizar_como_sap, secao_parametrica, tubo_exato


@pytest.mark.parametrize("D, t, AS", [(33.4, 4.76, 218.048), (48.26, 4.76, 327.835), (101.6, 2.0, 312.987),
                                      (60.3, 15.0, 1142.625)])
def test_area_de_cortante_do_tubo_igual_ao_sap(D, t, AS):
    assert tubo_exato(D, t)["AS"] == pytest.approx(AS, rel=1e-4)


def test_barra_macica_075A():
    e = tubo_exato(100.0, 50.0)
    assert e["AS"] == pytest.approx(0.75 * e["A"])


def test_as3_u_e_i():
    assert as3_sap("C", 75.0, 9.0) == pytest.approx(1350.0)           # SAP2000: Channel 152×75×9×6,5
    assert as3_sap("I", 75.0, 9.0) == pytest.approx(1125.0)
    s = secao_parametrica("U", "C", "A36", 76.2, 38.1, 3.175, 3.175)
    assert s["AS3"] == pytest.approx(241.935) and s["AS2"] == pytest.approx(241.935)


def test_leitura_troca_poligono_pelo_circulo_e_mantem_biblioteca():
    e = tubo_exato(101.6, 2.0)
    s = {"Shape": "Pipe", "t3": 101.6, "tw": 2.0, "Area": e["A"] * 0.9971, "I33": e["I"] * 0.9943,
         "I22": e["I"] * 0.9943, "AS2": e["A"] / 2, "AS3": e["A"] / 2}
    normalizar_como_sap(s)
    assert s["Area"] == pytest.approx(e["A"]) and s["I33"] == pytest.approx(e["I"]) and s["AS2"] == pytest.approx(e["AS"])
    lib = {"Shape": "Channel", "t2": 75.0, "tf": 9.0, "AS3": 1000.0, "FromFile": "Yes"}
    assert normalizar_como_sap(dict(lib))["AS3"] == 1000.0           # perfil da biblioteca: o SAP usa o do arquivo
    proprio = {"Shape": "Pipe", "t3": 100.0, "tw": 5.0, "Area": 1000.0, "I33": 1.0, "I22": 1.0}
    assert normalizar_como_sap(proprio)["Area"] == 1000.0            # longe do círculo (> 1 %): é do usuário
    assert math.isclose(proprio["AS2"], tubo_exato(100.0, 5.0)["AS"])
