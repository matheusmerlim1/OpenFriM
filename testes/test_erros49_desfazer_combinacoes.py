"""Erros r49 (5): combinações entram no desfazer — Nova combinação / editar (diálogo), Sugestão de combinações e
Gerar combinações da norma. Antes o Ctrl+Z não tirava a combinação criada (voltava a edição anterior do modelo e
levava a combinação junto); Cancelar no diálogo não deixa passo vazio nem apaga o refazer."""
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


@pytest.fixture
def j(app, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")
    from interface.app import Janela
    arq = tmp_path / "m.$2k"
    shutil.copy(MODELO, arq)
    jan = Janela(fora_da_tela=True)
    jan._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    yield jan
    jan.modificado = False
    jan.close()


def test_nova_e_editar_combinacao_desfazem(j):
    def nova(d):
        d.ed_nome.setText("ELU9")
        d.marcar({"DEAD": 1.4})
        d._ok()
        return True
    assert j.nova_combinacao(preencher=nova) == "ELU9"
    assert len(j.esb.historico) == 1
    assert j.nova_combinacao(preencher=lambda d: False) is None      # Cancelar: nenhum passo a mais
    assert len(j.esb.historico) == 1

    def editar(d):
        d.marcar({"DEAD": 2.0})
        d._ok()
        return True
    j.nova_combinacao("ELU9", preencher=editar)
    assert dict(j.proj.sap.combos["ELU9"]["casos"])["DEAD"] == 2.0
    j.desfazer()
    assert dict(j.proj.sap.combos["ELU9"]["casos"])["DEAD"] == 1.4
    j.desfazer()
    assert "ELU9" not in j.proj.sap.combos
    assert j.cb_combo.findText("ELU9") < 0
    j.refazer()
    assert "ELU9" in j.proj.sap.combos


def test_sugestao_e_gerar_da_norma_desfazem(j, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    def caixa(*a, **k):
        raise AssertionError(f"caixa inesperada: {a[1:3]}")
    monkeypatch.setattr(QMessageBox, "information", caixa)
    j.proj.sap.verificacao["Norma"] = "NBR 8800:2008"
    antes = set(j.proj.sap.combos)

    def um(d):
        d.marcar({d.geracao.combos[0].nome})
        return True
    nomes = j.sugestao_combinacoes(preencher=um)
    assert len(nomes) == 1
    j.desfazer()
    assert set(j.proj.sap.combos) == antes
    import copy
    combos0 = copy.deepcopy(j.proj.sap.combos)
    assert j.gerar_combinacoes_norma()
    assert j.proj.sap.combos != combos0
    j.desfazer()
    assert j.proj.sap.combos == combos0
