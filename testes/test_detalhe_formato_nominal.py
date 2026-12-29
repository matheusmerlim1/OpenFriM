"""Prancha geral escolhe sozinha o formato (A3 → A2 → A1) quando a escala ficaria menor que 1:100, e título nominal
dos perfis em polegadas ("Tubo Ø 1\\" x 3/16\\"") quando o nome da seção confere (nucleo/detalhe/geral, nominal) —
núcleo (interface: test_detalhe_formato_nominal_ui)."""
import pytest

from nucleo.detalhe import consolidada as CO, estado as E, folha as FO, geral as GE
from nucleo.detalhe.lista import lista_corte
from nucleo.detalhe.nominal import nominal, polegadas
from nucleo.edicao.secoes import secao_parametrica
from testes.detalhe_modelos import portico

pytestmark = pytest.mark.usefixtures("folhas_separadas")


def _geral(m, est=None):
    d = FO.gerar(m, est or E.novo(), pref={})
    return next(f for f in d.folhas if f.tipo == "geral")


def test_formato_automatico_da_prancha_geral():
    assert _geral(portico((3000.0, 2000.0), 2000.0, 2500.0)).formato == "A3"     # pequeno: cabe em A3 até 1:100
    g = portico(vaos_x=(12000.0, 12000.0), vao_y=9000.0, altura=9000.0)
    fo = _geral(g)
    est = E.novo()                                                     # formato escolhido pelo usuário: fica
    est["folhas"] = [{"id": "f3", "tipo": "geral", "formato": "A3"}]
    a3 = _geral(g, est)
    assert a3.formato == "A3" and max(v.escala for v in a3.vistas) > GE.ESC_MAX_AUTO
    assert fo.formato == "A1" and max(v.escala for v in fo.vistas) < max(v.escala for v in a3.vistas)  # nem A2 dá
    assert _geral(portico((8000.0, 8000.0), 6000.0, 6000.0)).formato in ("A2", "A1")
    est["folhas"] = [{"id": "f3", "tipo": "geral", "escala": 200}]     # escala da folha: fica no padrão
    assert _geral(g, est).formato == "A3"


def test_nominal():
    assert polegadas("1-1/2") == 1.5 and polegadas("3/16") == 0.1875 and polegadas("4") == 4
    assert nominal("Pipe", "TUBO 1-1/2 x 3/16", 38.1, 4.7625) == 'Ø 1.1/2" x 3/16"'
    assert nominal("Pipe", "TUBO 4 x 2mm", 101.6, 2.0) == 'Ø 4" x 2 mm'
    assert nominal("Pipe", "TUBO 6", 168.3, 4.7625) == 'Ø 6" x 3/16"'                 # NPS; parede da seção
    assert nominal("Channel", "U 4 x 1/8", 101.6, 3.175) == 'U 4" x 1/8"'
    assert nominal("Channel", "U 4 x 1/8", 150.0, 3.175) is None                        # nome não confere
    assert nominal("Pipe", "TUBO 1 x 3/16", 25.4, 2.0) is None                          # parede não confere
    assert nominal("I", "W150X22.5", 152.0, 5.8) is None and nominal("Pipe", "T60", 60.3, 3.0) is None


def test_titulos_nominais_nas_listas():
    m = portico()
    m.secoes["TUBO 2 x 1/8"] = secao_parametrica("TUBO 2 x 1/8", "Pipe", "A36", 50.8, tw=3.175)
    for b in m.barras.values():
        if b["secao"] == "T60":
            b["secao"] = "TUBO 2 x 1/8"
    m.secoes["TUBO 2 x 1/8"]["Perfil"] = "TUBO 2 x 1/8"
    tit = {it.titulo for it in lista_corte(m).itens}
    assert 'Tubo Ø 2" x 1/8"' in tit and "Pilar I200" in tit
    assert 'Tubo Ø 2" x 1/8"' in [q["espec"] for q in CO.itens(m, lista_corte(m))]
    assert any(q["perfil"] == 'Ø 2" x 1/8"' for q in GE.quantidades(m, lista_corte(m)))
