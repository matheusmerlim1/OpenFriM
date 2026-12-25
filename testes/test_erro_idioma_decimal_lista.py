"""Separador decimal no en: número seguido de ", " ficava com vírgula — a linha das reações do diagnóstico saía
"(F1 -0,1, F2 -0,0, F3 63.5 kN)" (o motor não trocava o número quando vinha uma vírgula logo depois, para não
mexer em "1,2,3"); agora só "," seguida de caractere que não é espaço impede a troca (25/dez)."""
import pytest


@pytest.fixture
def en():
    from nucleo import idioma as I
    I.definir("en")
    yield I
    I.definir("pt")


@pytest.mark.parametrize("pt, esperado", [
    ("|R| = 63,5 kN (F1 -0,1, F2 -0,0, F3 63,5 kN)", "|R| = 63.5 kN (F1 -0.1, F2 -0.0, F3 63.5 kN)"),
    ("1,5, 2,5", "1.5, 2.5"), ("1,25", "1.25"),
    ("1,2,3", "1,2,3"), ("x1,5", "x1,5"), ("nós 1, 2, 3", "nós 1, 2, 3"), ("1,5.2", "1,5.2")])
def test_virgula_decimal(en, pt, esperado):
    assert en.numeros(pt) == esperado


def test_espanhol_fica_com_virgula():
    from nucleo import idioma as I
    try:
        I.definir("es")
        assert I.numeros("(F1 -0,1, F2 0,0)") == "(F1 -0,1, F2 0,0)"
    finally:
        I.definir("pt")
