"""Tempo r44: cada janela fechada e apagada deixava 36 widgets de topo vivos (310 widgets ao todo): os formulários do
editor (_form e o da aba Áreas) e os 16 botões de relação do esboço eram criados sem pai — e os botões, presos pela
própria conexão clicked → lambda(self), nunca saíam. Na suíte (milhares de janelas) criar uma janela ia de ~145 ms a
~380 ms depois de 120 janelas. Agora são filhos escondidos e saem com a janela; continuam aparecendo quando usados."""
import pytest
from PySide6 import QtWidgets
from PySide6.QtCore import QCoreApplication, QEvent

from nucleo.projeto import Projeto


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _assentar():
    """r53: eventos adiados e apagamentos pendentes (deleteLater) processados e o coletor do Python rodado — a
    contagem de widgets não depende de quando o laço/coletor rodou antes (o teste falhava às vezes na suíte)."""
    import gc
    for _ in range(3):
        QCoreApplication.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        gc.collect()


def _uma(tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    j.desenhar()
    j.modificado = False
    j.close()
    j.deleteLater()
    for _ in range(2):
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    _assentar()


def test_janela_apagada_nao_deixa_widgets(app, tmp_path):
    _uma(tmp_path / "a")
    antes = len(QtWidgets.QApplication.allWidgets())
    topo = {id(w) for w in QtWidgets.QApplication.topLevelWidgets()}
    _uma(tmp_path / "b")
    novos = [type(w).__name__ for w in QtWidgets.QApplication.topLevelWidgets() if id(w) not in topo]
    depois = len(QtWidgets.QApplication.allWidgets())
    assert novos == [] and depois <= antes, (novos, antes, depois)


def test_formularios_e_botoes_filhos_escondidos(app, tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    try:
        ed = j.editor
        assert ed.forms and all(f.parent() is ed and f.isHidden() for k, f in ed.forms.items() if k != "Áreas")
        assert ed.forms["Áreas"].parent() is ed.aba_areas and ed.forms["Áreas"].isHidden()
        rel = j.esb.pe.rel
        assert all(b.parent() is rel and b.isHidden() for b in rel.bt_rel.values())
        rel.mostrar_possiveis(["horizontal", "vertical"], ["L1"])
        assert not rel.bt_rel["horizontal"].isHidden() and rel.bt_rel["paralela"].isHidden()
    finally:
        j.modificado = False
        j.close()
