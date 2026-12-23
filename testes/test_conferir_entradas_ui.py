"""Conferir entradas — interface (pedido de 17/dez): botão da aba 5 abre a lista (erros em vermelho, avisos em
laranja); clicar numa linha destaca os nós/barras na vista e centraliza neles; ao rodar a análise a conferência
corre sozinha e só avisa no log; textos sem corte."""
import numpy as np
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QApplication, QLabel

from interface.janela import conferir_entradas as JC
from nucleo import modelador as M
from nucleo.projeto import Projeto
from testes.test_interface_solidworks import app, j  # noqa: F401


def _modelo_com_problemas(j, tmp_path):
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    n = [M.adicionar_no(m, x, 0, z) for x, z in ((0, 0), (0, 3000), (4000, 3000), (4000, 0))]
    fs = [M.adicionar_barra(m, n[k], n[k + 1], "T48") for k in range(3)]
    for k in (0, 3):
        M.definir_apoio(m, n[k], (False, False, True, False, False, False))   # só roletes Z: mecanismo
    solto = M.adicionar_no(m, 9000, 0, 0)
    m.padroes["SC"] = M.Padrao("SC")
    M.carga_nodal(m, "SC", solto, (0, 0, -1000.0, 0, 0, 0))                  # carga no ar
    M.carga_distribuida(m, "SC", fs[1], "Gravity", 2.0)
    M.definir_combinacao(m, "C1", [("SC", 1.0)])
    j._carregar(Projeto(tmp_path / "c.$2k", tmp_path / "t", m))
    return m, n, fs, solto


def test_botao_lista_destaca_e_centraliza(j, tmp_path):  # noqa: F811
    m, n, fs, solto = _modelo_com_problemas(j, tmp_path)
    j._acoes_cm["Conferir entradas"].trigger()
    d = j.dlg_conferir
    assert d.isVisible() and d.tab.rowCount() == len(d.itens) >= 3
    assert d.tab.item(0, 0).text() == "Erro" and "erro(s)" in d.lb.text()
    lin = next(k for k, x in enumerate(d.itens) if "mecanismo" in x["texto"])
    assert "translação X" in d.itens[lin]["texto"]
    d.tab.setCurrentCell(lin, 2)
    assert j.destaque[0] == "conferir" and set(j.destaque[2]) == set(fs)
    k = next(k for k, x in enumerate(d.itens) if x["nos"] == [solto] and "no ar" in x["texto"])
    d.tab.setCurrentCell(k, 2)
    assert j.destaque == ("conferir", (solto,), ())
    assert np.allclose(j.vista.camera.focal_point, m.juntas[solto])         # a vista foi até o nó
    # corrigiu o modelo: "Conferir de novo" atualiza
    for kk in (0, 3):
        M.definir_apoio(m, n[kk], M.APOIOS["Engaste"])
    m.padroes["SC"].nos.clear()
    M.remover_no(m, solto, solto=True)
    d.bt_de_novo.click()
    assert d.itens == [] and "nada a apontar" in d.lb.text() and j.destaque is None
    assert JC.abrir_conferir(j) is d                                        # reaproveita a janela
    d.close()


def test_ao_rodar_so_avisa_no_log(j, tmp_path):  # noqa: F811
    _modelo_com_problemas(j, tmp_path)
    assert j._pode_rodar()                                                  # não impede a análise
    log = j.txt_log.toPlainText()
    assert "Conferir entradas:" in log and "a análise roda assim mesmo" in log and "mecanismo" in log


def test_textos_sem_corte(j, tmp_path):  # noqa: F811
    _modelo_com_problemas(j, tmp_path)
    d = JC.abrir_conferir(j)
    d.resize(700, 420)
    QApplication.processEvents()
    for w in d.findChildren(QLabel):
        if w.text() and w.isVisible():
            fm = QFontMetrics(w.font())
            assert fm.boundingRect(0, 0, w.width(), 10000, 0x1000, w.text()).height() <= w.height() + 2, w.text()
    fm = QFontMetrics(d.tab.font())
    for r in range(d.tab.rowCount()):                  # a linha cresce com o texto quebrado (medida do próprio Qt)
        assert d.tab.rowHeight(r) >= d.tab.sizeHintForRow(r), d.tab.item(r, 2).text()
    longa = max(range(d.tab.rowCount()), key=lambda r: len(d.tab.item(r, 2).text()))
    assert d.tab.rowHeight(longa) > 2 * fm.lineSpacing()                     # texto longo em várias linhas
    d.close()
