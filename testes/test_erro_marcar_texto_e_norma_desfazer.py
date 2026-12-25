"""Erros menores de 25/dez (usuários simulados):
- "Base em concreto (chumbadores)" (e toda caixa "marcar" dos painéis PainelFerramenta) era uma caixa de 14 px sem
  texto, com o rótulo à parte: clicar no texto não marcava. Agora a caixa tem o texto próprio (linha inteira);
- o ✓ do painel Norma (campos valem na hora, inclusive Gerar combinações) não criava ponto de desfazer: o Ctrl+Z
  não voltava a norma/combinações de antes. Agora ✓/Recarregar com mudança guardam o estado de antes."""
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from testes.test_interface_solidworks import app, j  # noqa: F401


def test_base_em_concreto_marca_pelo_texto(j):  # noqa: F811
    j.novo()
    j.abrir_carga_clique("apoio")
    c = j.pcc.campos["chumbador"]
    assert c.text().startswith("Base em concreto") and not c.isChecked()
    c.resize(c.sizeHint())
    x = c.width() - c.fontMetrics().horizontalAdvance("chumbadores)") // 2      # no meio do texto, longe da caixa
    QTest.mouseClick(c, Qt.LeftButton, Qt.NoModifier, QPoint(x, c.height() // 2))
    assert c.isChecked() and j.pcc.valores()["chumbador"] == "sim"
    j.cc_fechar()


def test_ok_da_norma_cria_ponto_de_desfazer(j):  # noqa: F811
    j.novo()
    m = j.proj.sap
    ed = j.editor
    antes = m.verificacao.get("Norma")
    ed.editar("Norma")
    nomes = [ed.cb_norma.itemText(k) for k in range(ed.cb_norma.count())]
    outra = next(n for n in nomes if n != ed.cb_norma.currentText())
    k = ed.cb_norma.findText(outra)
    ed.cb_norma.setCurrentIndex(k)
    ed.cb_norma.activated.emit(k)
    assert m.verificacao["Norma"] == outra
    n = len(j.esb.historico)
    ed.paineis["Norma"].ok.emit()
    assert len(j.esb.historico) == n + 1
    j.desfazer()
    assert j.proj.sap.verificacao.get("Norma") == antes
    ed.editar("Norma")                                   # ✓ sem mudar nada: nenhum ponto novo
    n = len(j.esb.historico)
    ed.paineis["Norma"].ok.emit()
    assert len(j.esb.historico) == n
