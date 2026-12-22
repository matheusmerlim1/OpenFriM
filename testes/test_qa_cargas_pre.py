"""Regressões de QA das cargas pré-estabelecidas (22/dez)."""
import pytest

from interface import cargas_pre_anim as A
from testes.test_cargas_pre_ui import _J, _definir, _modelo


@pytest.fixture()
def app():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


class _Esb:
    def __init__(self):
        self.historico = ["marco do usuário"]

    def marco(self):
        self.historico.append("marco das cargas")


class _JMarco(_J):
    def __init__(self, m):
        super().__init__(m)
        self.esb = _Esb()

    def marco(self):
        self.esb.marco()


def test_numero_invalido_nao_apaga_o_desfazer_do_usuario(app):
    """Bug: texto inválido em 'números' dava ValueError ANTES do marco, e o tratamento do erro tirava o último
    item do histórico — o Ctrl+Z da última ação do usuário sumia."""
    from interface.cargas_pre_ui import DialogoCargasPre
    A.INSTANTANEO = True
    try:
        m, _n, fs = _modelo()
        jj = _JMarco(m)
        d = DialogoCargasPre(jj)
        d.selecionar("cn-n0279-plataforma")
        _definir(d.cb_escolher, "numeros")
        d.erro_hook = lambda t: None
        d.ed_ids.setText("abc")
        assert not d.aplicar()
        assert jj.esb.historico == ["marco do usuário"]
        d.ed_ids.setText("999")                                    # barra que não existe: erro depois do marco
        assert not d.aplicar()
        assert jj.esb.historico == ["marco do usuário"]
    finally:
        A.INSTANTANEO = False

