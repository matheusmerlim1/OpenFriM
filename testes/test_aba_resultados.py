"""Onde trocar o resultado (09/dez: "deixe mais claro como alterar o resultado da análise para mostrar as forças,
tensões e deslocamentos. não ficou claro onde muda"): aba 5 Resultados + pasta Resultados na árvore."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def j(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from testes.test_resultados_tensao import _balanco
    pj, rod = _balanco(tmp_path)
    j = Janela(fora_da_tela=True)
    j._carregar(pj)
    j.cb_combo.setCurrentText("C1")
    j._rodou(rod)
    yield j
    j.modificado = False
    j.close()


def _pasta(j):
    from PySide6.QtCore import Qt
    for k in range(j.arvore.topLevelItemCount()):
        it = j.arvore.topLevelItem(k)
        if it.data(0, Qt.UserRole) == ("grupo_resultados",):
            return it
    return None


def _folhas(it):
    from PySide6.QtCore import Qt
    out = []
    for k in range(it.childCount()):
        c = it.child(k)
        if c.data(0, Qt.UserRole)[0] == "resultado":
            out.append((c, c.data(0, Qt.UserRole)[1]))
        out += _folhas(c)
    return out


def test_depois_de_rodar_abre_a_aba_resultados(j):
    assert j.cm.atual() == "5 Resultados"
    assert j.cb_vista.currentText() == "Deformada" and j.ac_res["desloc"].isChecked()


def test_botoes_trocam_o_resultado(j):
    j.ac_res["esforco"].trigger()
    assert j.cb_vista.currentText() == "Esforço M3"
    assert j.ac_res["esforco"].isChecked() and not j.ac_res["desloc"].isChecked()
    j.ac_res["tensao"].trigger()
    assert j.cb_vista.currentText() == "Tensão de von Mises" and j.ac_res["tensao"].isChecked()
    j.mostrar_resultado("Esforço P")                          # variante do menu da seta
    assert j.ac_res["esforco"].isChecked()
    j.ac_res["modelo"].trigger()
    assert j.cb_vista.currentText() == "Modelo (seções)"


def test_pasta_resultados_na_arvore(j):
    from PySide6.QtCore import Qt
    raiz = _pasta(j)
    assert raiz is not None and "C1" in raiz.text(0)
    vistas = dict((v, it) for it, v in _folhas(raiz))
    assert {"Deformada", "Esforço M3", "Esforço P", "Tensão de von Mises", "Tensão normal"} <= set(vistas)
    j.arvore.escolheu.emit(("resultado", "Tensão normal"))      # clique na árvore
    assert j.cb_vista.currentText() == "Tensão normal"
    it = dict((v, i) for i, v in _folhas(_pasta(j)))["Tensão normal"]
    assert it.font(0).bold()                                  # o mostrado fica em negrito


def test_combinacao_da_aba_5_e_a_mesma_da_aba_4(j):
    assert j.cb_combo_res.count() == j.cb_combo.count()
    k = j.cb_combo.findText("C1")
    j.cb_combo_res.setCurrentIndex(k)
    assert j.cb_combo.currentIndex() == k


def test_sem_analise_avisa(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from testes.test_resultados_tensao import _balanco
    pj, _ = _balanco(tmp_path)
    pj.rodadas.clear()
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(pj)
        assert _pasta(j) is None                               # sem análise, sem pasta
        j.mostrar_resultado("Esforço M3")
        assert "rode a análise" in j.txt_log.toPlainText().lower()
    finally:
        j.modificado = False
        j.close()
