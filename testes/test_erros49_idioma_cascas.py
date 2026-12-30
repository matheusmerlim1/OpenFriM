"""Erros r49 (10): textos do modelo em cascas em inglês/espanhol — "Excluir casca" saía "Delete casca"/"Eliminar
casca"; a dica de Barras e o aviso da troca para Cascas ficavam em português; a linha "3 item(ns): barras com … Modelo
de análise: …" do Configurar cascas saía meio traduzida ("members com as paredes…"): o "3 " do começo era tomado
por numeração de título ("5 Análise") antes do modelo da frase inteira."""
import pytest

from nucleo import idioma as I
from nucleo import casca_config as CC


@pytest.fixture(params=["en", "es"])
def lingua(request):
    I.definir(request.param)
    yield request.param
    I.definir("pt")


def test_textos_cascas_traduzidos(lingua):
    from interface.janela.casca_ribbon import DICAS
    for s in (DICAS["barras"], DICAS["cascas"], "Excluir casca",
              f"Modelo de análise: {CC.MODELOS['cascas']} — as barras viram cascas pelas superfícies médias do "
              "perfil; motor: solver interno"):
        r = I.t(s)
        assert r != s and "casca " not in r + " " and " com " not in r and "viram" not in r, r


def test_numero_no_comeco_usa_o_modelo_da_frase(lingua):
    s = f"3 item(ns): barras com as paredes da seção e áreas de casca. Modelo de análise: {CC.MODELOS['cascas']}."
    r = I.t(s)
    assert r.startswith("3 ") and " com " not in r and "paredes da" not in r, r
    assert I.t("5 Análise").startswith("5 ") and I.t("5 Análise") != "5 Análise"   # numeração de título continua
    assert I.t("1.2. Combinações") != "1.2. Combinações"
