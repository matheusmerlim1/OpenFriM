"""UX A05 (25/dez): a doca da esquerda ficava com o título "Árvore do modelo" com qualquer painel aberto (Membro
estrutural, Cargas, Norma…). Agora o título é o do painel aberto e volta a "Árvore do modelo" ao fechar."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo.projeto import Projeto  # noqa: E402


@pytest.fixture()
def j(tmp_path):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    j.show()
    yield j
    j.modificado = False
    j.close()


def _titulo(j):
    QtWidgets.QApplication.processEvents()
    return j._docks["Estudo"].windowTitle()


def test_titulo_acompanha_o_painel(j):
    assert _titulo(j) == "Árvore do modelo"
    j.esb.abrir_membro()
    assert _titulo(j).startswith("Membro estrutural")
    j.esb.fechar_membro()
    assert _titulo(j) == "Árvore do modelo"
    j.abrir_carga_clique("no")
    assert _titulo(j) == "Cargas"
    j.cc_fechar()
    j.editor.editar("Norma")
    assert _titulo(j) == "Norma"


def test_mesmo_painel_com_outro_cabecalho(j):
    j.abrir_pm("link")
    t1 = _titulo(j)
    assert t1.startswith("Link")
    j.pm.lb_titulo.setText("Material")                   # o mesmo painel (PainelPM) reaproveitado
    j.pm.lb_titulo.repaint()
    assert _titulo(j) == "Material"
    j.fechar_pm()
    assert _titulo(j) == "Árvore do modelo"
