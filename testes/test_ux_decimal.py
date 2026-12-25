"""UX A12 (25/dez): um separador decimal só na tela, o do idioma, e as casas das Opções do gráfico nas tabelas.
Antes: "razão 0.610" no painel Barra selecionada ao lado da tabela "-1,14113"; "fctm = 2.90 MPa" e "ν = 0 2" (o
separador de milhar trocado por espaço apagava a vírgula) no Material concreto; "z = 9.50 m, Vk = 34.85" no Vento;
a tabela de resultados com 6 algarismos ("0,193326") e "Casas decimais = 2" nas Opções."""
import os
import re
from dataclasses import replace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import idioma  # noqa: E402
from nucleo.grafico import OpcoesGrafico  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402
from testes.test_projeto import S2K  # noqa: E402

PONTO = re.compile(r"\d\.\d")                     # número com ponto decimal (em português não pode aparecer)


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def lingua():
    ant = idioma.atual()
    yield idioma.definir
    idioma.definir(ant)


@pytest.mark.parametrize("cod, sep", [("pt", ","), ("en", "."), ("es", ",")])
def test_num_e_sig_no_idioma(lingua, cod, sep):
    from interface.numero_tela import milhar, num, sig
    lingua(cod)
    assert num(0.61, 3) == f"0{sep}610" and sig(34.85) == f"34{sep}85" and num(7) == "7" and num("—") == "—"
    assert milhar(30672.4) == "30\u202f672"


@pytest.mark.parametrize("cod, sep", [("pt", ","), ("en", ".")])
def test_tabela_resultados_com_as_casas_da_opcao(app, lingua, cod, sep):
    from interface.tabela_resultados import TabelaResultados
    lingua(cod)
    t = TabelaResultados(["Barra", "P"])
    t.preencher([[1, 0.193326], [2, 1.2e-5], [3, 0.0]])
    d = t.itemDelegate()
    loc = t.locale()
    assert d.displayText(0.193326, loc) == f"0{sep}193326"          # sem opções: 6 algarismos, como antes
    t.opc = replace(OpcoesGrafico(), decimais=2)
    assert d.displayText(0.193326, loc) == f"0{sep}19"
    assert d.displayText(1.2e-5, loc) == f"1{sep}20e-05"           # pequeno não vira "0,00"
    assert d.displayText(0.0, loc) == d.displayText(-0.0, loc) == f"0{sep}00"   # zero com as casas da coluna
    assert d.displayText(3, loc) == "3"
    assert sorted(t.item(i, 1).data(0) for i in range(3)) == [0.0, 1.2e-5, 0.193326]   # a célula guarda o número


def test_resultados_painel_passa_as_opcoes(app, tmp_path):
    from interface.app import Janela
    arq = tmp_path / "portico.$2k"
    arq.write_text(S2K, encoding="utf-8")
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    j.cb_motor.setCurrentIndex(1)
    j.cb_combo.setCurrentText("C1")
    j.grafico = replace(j.grafico, decimais=2)
    j._rodou(j.proj.rodar("C1", "1a", "interno"))
    j._verificou(j.proj.verificar_aisc("1a", motor="interno"))
    j.res_painel.atualizar(j.proj, j.rodada(), opc=j.grafico, forcar=True)
    assert j.res_painel.t_barras.opc is j.grafico
    j.selecionar(1)
    sec = j.proj.sap.barras[1]["secao"]
    txt = j.lb_barra.text()
    assert f"— {sec}, L" in txt and j.aisc[1]["eq"] in txt            # nome da seção e da equação como estão
    assert re.search(r"razão \d+,\d{3}<", txt) and not PONTO.search(re.sub(r"<[^>]*>", "", txt).replace(sec, "")
                                                             .replace(j.aisc[1]["eq"], ""))     # "H1.3b" é nome
    cel = [j.tb_est.item(i, k).text() for i in range(j.tb_est.rowCount()) for k in range(1, 7)]
    assert cel and all(re.fullmatch(r"-?\d+,\d{2}|-?\d,\d{2}e[-+]\d+", c) for c in cel), cel[:8]
    j.modificado = False
    j.close()


def test_material_concreto(app):
    from interface.concreto_dialogos import DialogoMaterialConcreto
    from testes.modelos_grandes import portico
    d = DialogoMaterialConcreto(None, portico(1))
    t = d.lb.text()
    assert "ν = 0,2" in t and re.search(r"fctm = \d,\d\d MPa", t) and not PONTO.search(t)
    d.close()


def test_vento(app):
    from interface.vento_ui import DialogoVento
    from testes.modelos_grandes import portico
    d = DialogoVento(None, portico(1))
    t = d.lb_previa.text()
    assert re.search(r"z = \d+,\d\d m\): S2 = \d,\d{3}, Vk = \d+,\d\d m/s", t) and not PONTO.search(t)
    assert all(not PONTO.search(d.cb_plano.itemText(i)) for i in range(d.cb_plano.count()))
    d.close()
