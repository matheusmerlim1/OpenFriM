"""Conclusão da memória: "Fatores de resistência" (nucleo/memoria_calculo/resumo._fatores) descartava o fator de
mesmo valor — γ = 1,10 da NBR 14762 vale para tração (escoamento, 9.6), flexão (9.8.2) e cortante (9.8.3) e só o 1º
uso saía; o pedaço depois do último " — " também cortava "Tração" de "Tração — escoamento da seção bruta" (25/dez).
Agora cada valor sai uma vez com todos os usos; γa1 da NBR 8800 e γ da 14762 de mesmo valor ficam separados."""
from nucleo import idioma as I
from nucleo.memoria_calculo import criterios as CR
from nucleo.memoria_calculo.resumo import _fatores


def test_mesmo_valor_lista_todos_os_usos():
    txt = _fatores("NBR 14762:2010", "")
    assert "γ = 1,10 (tração — escoamento da seção bruta, 9.6; flexão, 9.8.2; cortante, 9.8.3)" in txt
    assert "γ = 1,35 (tração — ruptura da seção líquida, 9.6)" in txt and "γ = 1,20 (compressão, 9.7)" in txt
    assert txt.count("γa1 = 1,10") == 1 and txt.count("γ = 1,10") == 1
    for _, v, i in CR.FATORES_14762:                 # nenhum uso some
        assert f", {i}" in txt and v in txt


def test_aisc_e_8800_como_antes():
    assert _fatores("AISC 360-16", "ASD").count(" = 1,67 (") == 4
    assert _fatores("NBR 8800:2008", "").startswith("γa1 = 1,10 (escoamento")
    assert _fatores("Outra", "") == "—"


def test_usos_traduzidos():
    try:
        I.definir("en")
        txt = _fatores("NBR 14762:2010", "")
    finally:
        I.definir("pt")
    assert "bending, 9.8.2" in txt and "shear, 9.8.3" in txt and "flexão" not in txt
