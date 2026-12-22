"""Coleta de comandos para atalhos ignora o que não é QAction (22/dez: o PySide devolveu um QLocalSocket no lugar
de uma ação de janela já fechada e a abertura da janela caía com AttributeError)."""
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication

from interface import atalhos


class _Menu:
    def __init__(self, itens):
        self.itens = itens

    def actions(self):
        return self.itens


def test_do_menu_ignora_objeto_que_nao_e_acao():
    QApplication.instance() or QApplication([])
    a = QAction("Abrir")
    out = []
    atalhos._do_menu(_Menu([object(), a]), "Arquivo", out, set())
    assert [(c, n) for c, n, _ in out] == [("Arquivo", "Abrir")]
