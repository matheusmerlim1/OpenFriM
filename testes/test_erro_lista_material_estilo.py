"""Erros-22: test_lista_material_ui::test_especificacao_comprida_nao_rola_de_lado falhava às vezes em lote.

Dependência: outro teste chama interface.app.aplicar_estilo, que troca o estilo do QApplication (windows11, o da tela
do usuário) e isso fica para os testes seguintes. No windows11 as células têm mais respiro: na tela fora da tela
(800 px, a janela não pode crescer) a lista de corte ficava 13 px larga demais mesmo com Especificação/Título nos
mínimos de 140/100 px — rolagem de lado. Agora há uma 2ª passada com mínimos menores (80/60 px; as duas quebram a
linha). O teste fixa o estilo da tela do usuário e devolve o de antes."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

import testes.test_lista_material_ui as _lm  # noqa: E402

j = _lm.j                      # a mesma janela com o pórtico


@pytest.fixture()
def estilo_usuario():
    from PySide6.QtWidgets import QStyleFactory
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    antes, fonte = app.style().name(), app.font()
    from interface.app import aplicar_estilo
    aplicar_estilo(app)
    yield app.style().name()
    app.setFont(fonte)
    if antes.lower() in [k.lower() for k in QStyleFactory.keys()]:
        app.setStyle(antes)


@pytest.mark.parametrize("n_chumb", [1, 3])
def test_lista_de_corte_cabe_no_estilo_da_tela(j, estilo_usuario, n_chumb):
    from interface.lista_material_ui import JanelaLista
    from nucleo import chumbadores as CH
    m = j.proj.sap
    m.chumbadores = {j0: CH.normalizar({}) for j0 in list(m.juntas)[:n_chumb]}
    d = JanelaLista(j, m)
    for t in d.tabelas:
        assert t.horizontalHeader().length() + 2 * t.frameWidth() + t.verticalScrollBar().sizeHint().width() + 4 \
            <= d.width() - 30, estilo_usuario
    d.close()
