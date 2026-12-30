"""Erros r50 (3): Configurar cascas… em inglês/espanhol — "(padrão)" saía "(pattern)"/"(patrón)" (padrão de carga) nas
caixas de material/formulação; o título "Parâmetros da seleção (vazio / padrão = …)" e "Razão (0 fundo – 1 topo)"
saíam meio em português; a dica de Criar casca, "Face de cima (topo)", "Face de baixo (fundo)" e "Razão
especificada" também."""
import pytest

from nucleo import casca_config as CC
from nucleo import idioma as I

TEXTOS = ["(padrão)", "Razão (0 fundo – 1 topo)", "Parâmetros da seleção (vazio / padrão = não muda o automático)",
          "Chapa / Área (aba 2): casca nova pelo esboço ou pelas barras do contorno", *CC.REFERENCIAS.values()]
PORTUGUES = ("padrão", "fundo", "topo", "seleção", "muda", "pelo", "pelas", "cima", "baixo", "aba ")


@pytest.fixture(params=["en", "es"])
def lingua(request):
    I.definir(request.param)
    yield request.param
    I.definir("pt")


def test_textos_do_dialogo_traduzidos(lingua):
    for s in TEXTOS:
        r = I.t(s)
        assert not any(p in r for p in PORTUGUES), (s, r)
    assert I.t("(padrão)") in ("(default)", "(por defecto)")
