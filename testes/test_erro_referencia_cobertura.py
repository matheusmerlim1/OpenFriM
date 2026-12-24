"""Regressão (24/dez): o texto de cobertura da Referência (nucleo/referencia.COBERTURA) dizia que o programa não
verificava cortante nem outras formas além de I, U e tubo circular — hoje verifica cortante (AISC 360 Cap. G),
cantoneira, dupla cantoneira, tubo retangular e perfil composto. O texto tem de acompanhar o código."""
from nucleo import idioma as I
from nucleo.normas import NORMAS
from nucleo.normas.lote import FORMAS_SO_AISC
from nucleo.referencia import COBERTURA


def test_cobertura_acompanha_o_que_e_verificado():
    assert "Não verifica cortante" not in COBERTURA and "comprimento da barra entre nós" not in COBERTURA
    for termo in ("cortante", "Box/Tube", "cantoneira", "dupla cantoneira", "composto", "destravados automáticos"):
        assert termo in COBERTURA, termo
    assert "Box/Tube" in FORMAS_SO_AISC["AISC 360"] and "Box/Tube" in FORMAS_SO_AISC["DNV-OS-C"]
    assert "G" in NORMAS["AISC 360-16"]["nota"].split("(")[0]


def test_cobertura_traduzida():
    try:
        for cod, inicio in (("en", "The program checks"), ("es", "El programa verifica")):
            I.definir(cod)
            assert I.t(COBERTURA).startswith(inicio)
            assert I.t(NORMAS["AISC 360-16"]["nota"]) != NORMAS["AISC 360-16"]["nota"]
    finally:
        I.definir("pt")
