"""Erros r49 (6): vista "Razão (norma)" com o modelo em CASCAS saía "(vista indisponível: Invalid array shape … 'cor'
cannot have shape (0, 3))" — a malha de cálculo em cascas não tem elemento de barra. Agora a razão de cada barra
vai nos eixos das barras do modelo (linhas, diagrama; "Resultados: perfis" fica nas linhas)."""
import os
import shutil

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo.projeto import Projeto  # noqa: E402

MODELO = os.path.join(os.path.dirname(__file__), "usuarios", "modelos", "portico.$2k")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_razao_em_cascas(app, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")
    from interface.app import Janela
    arq = tmp_path / "m.$2k"
    shutil.copy(MODELO, arq)
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    j._verificou(j.proj.verificar_aisc("1a", True, "interno"))
    j.cb_vista.setCurrentText("Razão (norma)")
    for perfis, diag, val in ((False, False, False), (True, False, True), (False, True, True)):
        j.ac_perfis_res.setChecked(perfis)
        j.ac_diagrama.setChecked(diag)
        j.ck_valores.setChecked(val)
        j.desenhar()
        assert "indispon" not in j._cab_atual, j._cab_atual
        assert j._cab_atual.startswith("Razão")
    j.modificado = False
    j.close()
