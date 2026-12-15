"""Tema claro / escuro (09/dez: "ajuste o programa para poder mudar o tema para claro e escuro")."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from interface import tema as T  # noqa: E402


def test_tema_invalido_cai_no_claro():
    assert T.valido("escuro") == "escuro"
    assert T.valido(None) == T.valido("roxo") == "claro"
    assert T.cores("escuro")["texto"] != T.cores("claro")["texto"]


@pytest.fixture()
def j():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    yield j
    j.definir_tema("claro")
    j.modificado = False
    j.close()


def _fundo(pl):
    return tuple(round(c, 3) for c in pl.renderer.GetBackground())


def test_alternar_tema_muda_vista_janela_e_fica_salvo(j):
    from PySide6.QtWidgets import QApplication
    claro = _fundo(j.vista)
    assert claro == (1.0, 1.0, 1.0)
    j.ac_escuro.trigger()                                    # Vista › Tema escuro
    assert j.tema == "escuro" and j.ac_escuro.isChecked()
    assert _fundo(j.vista) != claro and j.vista.renderer.GetGradientBackground()
    assert j.cfg.value("tema") == "escuro"
    assert T.escuro_na_tela(QApplication.instance())
    assert j._cores()["texto"] == T.cores("escuro")["texto"]
    assert j.hud._cor() != (0.22, 0.25, 0.28)                  # ícones da barra de vista claros no escuro
    from interface.app import Janela                         # próxima vez abre no escuro
    j2 = Janela(fora_da_tela=True)
    try:
        assert j2.tema == "escuro" and j2.ac_escuro.isChecked()
    finally:
        j2.close()
    j.ac_escuro.trigger()
    assert j.tema == "claro" and _fundo(j.vista) == claro
    assert not T.escuro_na_tela(QApplication.instance())


def test_figura_exportada_sai_sempre_no_claro(j, tmp_path):
    from nucleo.projeto import Projeto
    from nucleo import modelador as M
    pj = Projeto.novo()
    m = pj.sap
    M.adicionar_no(m, 0, 0, 0)
    j._carregar(pj)
    j.definir_tema("escuro")
    usados = []
    orig = j._rotulos
    j._rotulos = lambda pl, pts, textos, cor=None, fundo=None, tam=None: (usados.append(j._cores()["nome"]),
                                                                          orig(pl, pts, textos, cor, fundo, tam))
    arq = j.salvar_figura(str(tmp_path / "f.png"))
    assert arq and os.path.exists(arq)
    assert j._tema_render is None and j._cores()["nome"] == "Escuro"
    assert all(n == "Claro" for n in usados)


def test_tema_caesar_cores_do_caesar_ii(j):
    """14/dez: "adicione nas configurações para o programa ... ficar igual esse programa [CAESAR II]"."""
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance()
    j.definir_tema("caesar")
    assert j.cfg.value("tema") == "caesar" and not j.ac_escuro.isChecked()
    assert _fundo(j.vista) == (1.0, 1.0, 1.0) and not j.vista.renderer.GetGradientBackground()
    assert "#8dc63f" in j.statusBar().styleSheet()             # barra de status verde
    assert app.styleSheet() == ""                              # nada fixado na aplicação (gruda nos widgets ocultos)
    assert j._cores()["barra"] == "#7b9cc2"                    # barras azul-aço, como os tubos
    assert not T.escuro_na_tela(app)
    from nucleo import cores_modelo as CM
    from nucleo import modelador as M
    m = M.novo_modelo()
    m.secoes["W"] = dict(M.secao_catalogo("W310X38.7", "A36"), SectionName="W")
    M.adicionar_barra(m, M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 1000, 0, 0), "W")
    assert list(CM.mapa(m, "perfil", j._cores()["barra_perfil"]).values()) == ["#8eaacb"]
    assert list(CM.mapa(m, "perfil").values()) == [CM.cor_padrao(0)]
    j.definir_tema("claro")                                    # CAESAR → claro → escuro: o escuro pega inteiro
    j.definir_tema("escuro")
    assert "#8dc63f" not in j.statusBar().styleSheet() and T.escuro_na_tela(app)
    assert j.statusBar().palette().window().color().lightness() < 128


def test_painel_criado_no_escuro_fica_legivel_no_claro():
    """15/dez: propriedades do gráfico criadas no escuro e mostradas depois no claro tinham texto branco."""
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    from PySide6.QtCore import Qt
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.grafico_prop import PainelGrafico
    try:
        T.aplicar_qt(app, "escuro")
        pg = PainelGrafico()
        T.aplicar_qt(app, "claro")
        soltos = [w for w in pg.findChildren(QtWidgets.QWidget) if not w.testAttribute(Qt.WidgetAttribute.WA_SetPalette)]
        assert {w.palette().windowText().color().lightness() < 128 for w in soltos} == {True}
        T.aplicar_qt(app, "escuro")
        assert {w.palette().windowText().color().lightness() > 128 for w in soltos} == {True}
    finally:
        T.aplicar_qt(app, "claro")
