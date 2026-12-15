"""Botão Animar da aba Resultados (15/dez): a deformada vai e volta, como no SOLIDWORKS Simulation."""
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
    w = Janela(fora_da_tela=True)
    w._carregar(pj)
    w.cb_combo.setCurrentText("C1")
    w._rod = rod
    yield w
    w.modificado = False
    w.close()


def test_animar_sem_analise_avisa_e_nao_liga(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.projeto import Projeto
    w = Janela(fora_da_tela=True)
    w._carregar(Projeto.novo(tmp_path))
    msgs = []
    w.log = msgs.append
    w.ac_animar.setChecked(True)
    assert not w.ac_animar.isChecked() and "rode a análise" in msgs[-1]
    w.modificado = False
    w.close()


def test_animar_vai_e_volta_e_para(j):
    j._rodou(j._rod)
    j.mostrar_resultado("Razão (norma)")
    assert j.fator_animado(50.0) == 50.0                           # sem animação: a escala da vista
    j.ac_animar.setChecked(True)                                   # botão da faixa
    assert j._anim_timer.isActive() and j.cb_vista.currentText() == "Deformada"
    fr = []
    for _ in range(2 * j.QUADROS):
        j.passo_animacao()
        fr.append(j.fator_animado(1.0))
    assert max(fr) == pytest.approx(1.0) and min(fr) == pytest.approx(0.0, abs=1e-12)
    meio = fr.index(max(fr))
    assert all(a <= b for a, b in zip(fr[:meio], fr[1:meio + 1]))   # sobe até a deformada e depois desce
    j.ac_animar.setChecked(False)
    assert not j._anim_timer.isActive() and j.fator_animado(50.0) == 50.0
