"""Queda (código 139) ao SAIR do lote 01 da suíte (24/dez), ~2 de cada 3 execuções, depois de todos os testes
passarem: o conftest só fechava as janelas que cada teste deixava; o apagamento delas ficava adiado e todas eram
destruídas de uma vez no sendPostedEvents do pytest_sessionfinish, já sem o objeto Python — access violation ao
destruir uma Janela. Agora o conftest apaga cada janela no fim do próprio teste (a de fixture de módulo, no fim da
fixture: testes/janela_modulo)."""
import pytest

QtWidgets = pytest.importorskip("PySide6.QtWidgets")
_estado: dict = {}


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_teste_deixa_a_janela_aberta(app, tmp_path):
    from interface.app import Janela
    from nucleo.projeto import Projeto
    w = Janela(fora_da_tela=True)
    w._carregar(Projeto.novo(tmp_path))
    _estado["apagada"] = False
    w.destroyed.connect(lambda *_: _estado.__setitem__("apagada", True))


def test_janela_do_teste_anterior_ja_foi_apagada(app):
    from interface.app import Janela
    assert _estado.get("apagada") is True
    assert not [w for w in app.topLevelWidgets() if isinstance(w, Janela)]
