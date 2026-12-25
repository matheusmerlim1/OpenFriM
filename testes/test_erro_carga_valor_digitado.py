"""Erro de 25/dez (usuários simulados): na distribuída, o número digitado no campo "Valor (início)" e confirmado com
o ✓ (QToolButton, o clique não tira o foco do campo) não entrava — o campo tem setKeyboardTracking(False) e só
confirmava no editingFinished, DEPOIS de o painel aplicar e fechar: a carga saía com o valor anterior (1,0 kN/m) e o
sinal atrasado dava KeyError None em carga_clique_campos.habilitar. Agora o ✓/Recarregar (e o Ctrl+B) confirmam o
campo sendo digitado antes de aplicar, e o painel fechado ignora sinais atrasados."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QToolButton

from testes.test_carga_clique_ui import _clicar, _meio, _modelo
from testes.test_interface_solidworks import app, j  # noqa: F401


def _botao(painel, dica):
    return next(b for b in painel.findChildren(QToolButton) if b.toolTip().startswith(dica))


def _digitar(w, txt):
    w.setFocus()
    w.lineEdit().selectAll()
    QTest.keyClicks(w.lineEdit(), txt)                       # sem Tab nem Enter: o campo continua em edição


@pytest.mark.parametrize("dica", ["OK", "Recarregar"])
def test_valor_digitado_entra_com_o_clique(j, tmp_path, dica):  # noqa: F811
    m, n, fs = _modelo(j, tmp_path)
    j.abrir_carga_clique("dist")
    _clicar(j, *_meio(j, m, fs[1]))
    assert j.cc_sel == [fs[1]]
    j.pcc.definir("padrao", "LIVE")
    _digitar(j.pcc.campos["valor"], "5")
    QTest.mouseClick(_botao(j.pcc, dica), Qt.LeftButton)
    (c,) = m.padroes["LIVE"].barras
    assert {round(t[2], 6) for t in c.trechos} == {5.0}       # N/mm = kN/m
    j.pcc.mudou.emit()                                       # sinal atrasado com o painel fechado: sem erro
