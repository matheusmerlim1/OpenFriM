"""Erros r49 (2): Barras ↔ Cascas com desfazer/refazer. Antes, depois de uma edição e da troca para Cascas, o Ctrl+Z
voltava o modelo para Barras mas o combo "Modelo de análise" continuava em Cascas e a lista Análise só com as de
casca (sem a inelástica) — o que o usuário via não era o que rodava. Agora a troca entra no desfazer e o combo
acompanha o modelo."""
import os
import shutil

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import casca_config as CC  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402

MODELO = os.path.join(os.path.dirname(__file__), "usuarios", "modelos", "portico.$2k")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _analises(j):
    return [j.cb_analise.itemData(i) for i in range(j.cb_analise.count())]


def test_desfazer_e_refazer_a_troca_barras_cascas(app, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")
    from interface.app import Janela
    arq = tmp_path / "m.$2k"
    shutil.copy(MODELO, arq)
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    barras = _analises(j)
    j.marco()                                       # uma alteração antes da troca
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    assert CC.modelo(j.proj.sap) == "cascas"
    cascas = _analises(j)
    assert set(cascas) <= set(CC.ANALISES_CASCA)
    j.desfazer()
    assert CC.modelo(j.proj.sap) == "barras"
    assert j.cb_modelo.currentData() == "barras"
    assert _analises(j) == barras
    assert not j.ac_cfg_casca.isEnabled()
    j.refazer()
    assert CC.modelo(j.proj.sap) == "cascas"
    assert j.cb_modelo.currentData() == "cascas"
    assert _analises(j) == cascas
    j.desfazer()
    j.desfazer()                                    # e a alteração de antes também volta, sem mexer no combo
    assert j.cb_modelo.currentData() == CC.modelo(j.proj.sap) == "barras"
    j.modificado = False
    j.close()
