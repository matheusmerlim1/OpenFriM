"""Erros r49 (4): Editar material…, Editar perfil… (botão direito na árvore), Novo padrão e Gravidade (peso próprio)
entram no desfazer. Antes mudavam o modelo sem marco: o Ctrl+Z não voltava o material/perfil — voltava a edição
ANTERIOR e levava esta junto."""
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


def test_editar_material_desfaz(j):
    from nucleo import materiais as MT
    m = j.proj.sap
    j.marco()                                          # edição anterior (fica no histórico)
    s355 = next(x for x in MT.PROPRIOS if x.nome_modelo == "S355")
    j.editar_material(None, escolher=lambda *a: s355)
    assert {b["secao"] for b in m.barras.values()} != {"W150X29.8"}
    j.desfazer()
    assert {b["secao"] for b in j.proj.sap.barras.values()} == {"W150X29.8"}
    assert len(j.esb.historico) == 1                    # a edição anterior continua para desfazer


def test_editar_perfil_desfaz(j):
    from nucleo import perfil_editavel as E
    j.editar_perfil(None, editar=lambda pai, sec, nome, mat, cat, gama: (
        f"{nome}-ED", E.secao(f"{nome}-ED", mat, "I", dict(d=250, bf=200, tf=12, tw=8, r=10))))
    assert {b["secao"] for b in j.proj.sap.barras.values()} == {"W150X29.8-ED"}
    j.desfazer()
    assert {b["secao"] for b in j.proj.sap.barras.values()} == {"W150X29.8"}
    j.refazer()
    assert {b["secao"] for b in j.proj.sap.barras.values()} == {"W150X29.8-ED"}


def test_novo_padrao_e_peso_proprio_desfazem(j, monkeypatch):
    from PySide6.QtWidgets import QInputDialog
    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("VENTO X", True)))
    monkeypatch.setattr(QInputDialog, "getDouble", staticmethod(lambda *a, **k: (2.0, True)))
    j._arvore_acao("novo_padrao", None)
    assert "VENTO_X" in j.proj.sap.padroes
    j._arvore_acao("peso_proprio", "DEAD")
    assert j.proj.sap.padroes["DEAD"].peso_proprio == 2.0
    j.desfazer()
    assert j.proj.sap.padroes["DEAD"].peso_proprio == 1.0 and "VENTO_X" in j.proj.sap.padroes
    j.desfazer()
    assert "VENTO_X" not in j.proj.sap.padroes
