"""UX A13 (25/dez): menus na convenção do Windows/SOLIDWORKS — Arquivo, Editar, Vista, Estudo, Imagens e Ajuda no fim
(antes: Arquivo, Imagens, Ajuda, Estudo, Editar, Vista) e Desfazer/Refazer no topo do Editar (antes vinham depois de
Meus perfis e Importar biblioteca)."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")


@pytest.fixture()
def j():
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    yield j
    j.modificado = False
    j.close()


def test_ordem_dos_menus(j):
    nomes = [a.text().replace("&", "") for a in j.menuBar().actions()]
    assert nomes == ["Arquivo", "Editar", "Vista", "Estudo", "Imagens", "Ajuda"]


def test_desfazer_refazer_no_topo_do_editar(j):
    editar = next(a.menu() for a in j.menuBar().actions() if a.text() == "E&ditar")
    itens = [a.text() for a in editar.actions() if not a.isSeparator()]
    assert itens[:2] == ["Desfazer", "Refazer"]
    assert {"Meus perfis (catálogo)…", "Importar biblioteca de perfis do SOLIDWORKS"} <= set(itens[2:])
