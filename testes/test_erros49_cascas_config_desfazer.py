"""Erros r49 (3): Configurar cascas… — ✓ Aplicar, Excluir casca e Regerar automático entram no desfazer. Antes não
havia marco: o Ctrl+Z seguinte voltava a edição anterior do modelo E apagava os ajustes das cascas juntos; e o
painel aberto continuava mostrando os ajustes já desfeitos."""
import os
import shutil

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import casca_conversao as CV  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402

MODELO = os.path.join(os.path.dirname(__file__), "usuarios", "modelos", "portico.$2k")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _janela(tmp_path):
    from interface.app import Janela
    arq = tmp_path / "m.$2k"
    shutil.copy(MODELO, arq)
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    return j


def test_aplicar_e_excluir_desfazem_um_de_cada_vez(app, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")
    from interface.janela.casca_ribbon import abrir_config
    j = _janela(tmp_path)
    n0 = len(j.esb.historico)
    d = abrir_config(j)
    d.arvore.selectAll()
    d.sp_t.setValue(5.0)
    assert d.aplicar() > 0
    assert CV.ajustes(j.proj.sap)
    assert len(j.esb.historico) == n0 + 1
    d.arvore.clearSelection()
    d.arvore.topLevelItem(0).child(0).setSelected(True)
    assert d.excluir() == 1
    assert any(x.get("excluir") for x in CV.ajustes(j.proj.sap).values())
    j.desfazer()                                     # só a exclusão volta
    assert CV.ajustes(j.proj.sap) and not any(x.get("excluir") for x in CV.ajustes(j.proj.sap).values())
    j.desfazer()                                     # agora os ajustes; o modelo continua em cascas
    assert not CV.ajustes(j.proj.sap)
    assert j.cb_modelo.currentData() == "cascas"
    assert "5 mm" not in " ".join(d.arvore.topLevelItem(0).child(0).text(k) for k in range(4))
    j.refazer()
    assert CV.ajustes(j.proj.sap)
    d.close()
    j.modificado = False
    j.close()


def test_regerar_desfaz(app, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")
    from interface.janela.casca_ribbon import abrir_config
    j = _janela(tmp_path)
    d = abrir_config(j)
    d.arvore.selectAll()
    d.sp_t.setValue(4.0)
    d.aplicar()
    d.regerar()
    assert not CV.ajustes(j.proj.sap)
    j.desfazer()
    assert CV.ajustes(j.proj.sap)
    d.close()
    j.modificado = False
    j.close()
