"""Tempo r44: interface.icones.icone desenha cada (nome, tamanho) 1× por sessão — cada janela pedia ~220 ícones
(~19 ms de QPainter por janela, ~11 % do tempo de criar a janela; a suíte cria milhares). O ícone sai igual ao
desenhado na hora e cada chamada devolve um QIcon próprio."""
import pytest
from PySide6 import QtWidgets
from PySide6.QtGui import QColor, QIcon, QPixmap

from interface import icones as IC


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


NOMES = ("esboco", "res_desloc", "res_esforco", "painel_direito", "verificar_modelo", "nome_que_nao_existe")


@pytest.mark.parametrize("tam", [16, 32])
def test_icone_igual_ao_desenhado(app, tam):  # noqa: ARG001
    for n in NOMES:
        a, b = IC.icone(n, tam), IC.icone(n, tam)
        assert a is not b and (n, tam) in IC._FEITOS
        ref = IC._desenhar(n, tam).toImage()
        assert a.pixmap(tam, tam).toImage() == ref and b.pixmap(tam, tam).toImage() == ref


def test_alterar_um_nao_muda_o_outro(app):  # noqa: ARG001
    a = IC.icone("esboco", 32)
    px = QPixmap(32, 32)
    px.fill(QColor("red"))
    a.addPixmap(px, QIcon.Disabled)
    b = IC.icone("esboco", 32)
    assert b.pixmap(32, 32, QIcon.Disabled).toImage() != px.toImage()


def test_janela_usa_o_desenho_guardado(app, monkeypatch):  # noqa: ARG001
    """A 2ª janela não desenha nenhum ícone de novo."""
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j.modificado = False
    j.close()
    feitos = []
    orig = IC._desenhar
    monkeypatch.setattr(IC, "_desenhar", lambda n, t: feitos.append(n) or orig(n, t))
    j2 = Janela(fora_da_tela=True)
    j2.modificado = False
    j2.close()
    assert feitos == []
