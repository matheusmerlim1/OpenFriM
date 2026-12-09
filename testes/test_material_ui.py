"""Diálogo Material (como o do SOLIDWORKS)."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from nucleo import materiais as MT  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _bibs():
    sem = MT.Material("Sem dados", "Outros", "SOLIDWORKS — teste", 1e5, 0.3, None, None, None)
    return {MT.PROPRIA: list(MT.PROPRIOS), "SOLIDWORKS — teste": [sem]}


def test_abre_no_material_atual_e_mostra_propriedades(app):
    from interface.material_ui import DialogoMaterial
    d = DialogoMaterial(None, "A572Gr50", bibliotecas=_bibs())
    assert d._mat(d.arvore.currentItem()).nome == "ASTM A572 Gr 50"
    assert "345" in d.campos["Fy"].text() and "450" in d.campos["Fu"].text() and d.campos["modelo"].text() == "A572Gr50"
    d._ok()
    assert d.escolhido.nome_modelo == "A572Gr50"


def test_busca_e_material_sem_dados_nao_pode_ser_escolhido(app):
    from PySide6.QtWidgets import QDialogButtonBox
    from interface.material_ui import DialogoMaterial
    d = DialogoMaterial(None, None, bibliotecas=_bibs())
    d.busca.setText("s355")
    vis = [d._mat(it).nome for it in d._itens if not it.isHidden()]
    assert vis == ["EN 10025-2 S355"]
    d.busca.setText("")
    it = next(i for i in d._itens if d._mat(i).nome == "Sem dados")
    d.arvore.setCurrentItem(it)
    assert not d.bb.button(QDialogButtonBox.Ok).isEnabled() and "não serve" in d.lb_aviso.text()
    d._ok()
    assert d.escolhido is None
