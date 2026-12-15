"""Caixa Modificar da cota (esboço): pega o teclado ao aparecer, como no SOLIDWORKS."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6 import QtWidgets  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_caixa_modificar_ja_recebe_o_que_se_digita(app):
    """15/dez: clicar na cota e digitar não mudava nada — era preciso clicar no campo. A caixa pega o teclado ao
    aparecer, com o valor selecionado: os números digitados substituem o valor."""
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QWidget
    from interface.esboco_dialogos import DialogoModificar
    outra = QWidget()                                       # a vista 3D, que tinha o foco
    outra.show()
    outra.activateWindow()
    outra.setFocus()
    d = DialogoModificar(outra, "Comprimento", 2300.0)
    from PySide6.QtCore import QTimer
    QTimer.singleShot(20, lambda: (outra.activateWindow(), outra.setFocus()))   # soltar o botão: a vista retoma o foco
    d.show()
    for _ in range(5):
        QTest.qWait(80)
    alvo = QApplication.focusWidget()
    assert alvo in (d.sp, d.sp.lineEdit())
    QTest.keyClicks(alvo, "450")
    QTest.keyClick(alvo, "\r")
    assert d.valor() == 450.0
    d.close()
    outra.close()
