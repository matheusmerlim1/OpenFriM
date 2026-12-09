"""Tela dividida como no SAP2000 (09/dez: "adicione igual o sap a opção de dividir a tela e criar duas vistas da
mesma imagem mas podendo alterar")."""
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
    j = Janela(fora_da_tela=True)
    j._carregar(pj)
    j.cb_combo.setCurrentText("C1")
    j._rodou(rod)
    yield j
    j.modificado = False
    j.close()


def _atores(pl):
    return set(pl.actors)


def test_dividir_e_voltar(j):
    from PySide6.QtCore import Qt
    assert j.vista2 is None and j.divisor.count() == 1
    j.ac_tela["h"].trigger()
    assert j.vista2 is not None and j.divisor.count() == 2
    assert j.divisor.orientation() == Qt.Horizontal and j.ac_tela["h"].isChecked()
    j.dividir_tela("v")                                     # troca a orientação sem criar outra vista
    assert j.divisor.orientation() == Qt.Vertical and j.divisor.count() == 2
    j.dividir_tela("1")
    assert j.vista2 is None and j.divisor.count() == 1 and j.ac_tela["1"].isChecked()
    with pytest.raises(ValueError):
        j.dividir_tela("x")


def test_segunda_vista_mostra_outra_coisa_com_camera_propria(j):
    j.cb_vista.setCurrentText("Deformada")
    j.dividir_tela("h")
    v = j.vista2
    assert [v.cb_vista.itemText(k) for k in range(v.cb_vista.count())] == \
           [j.cb_vista.itemText(k) for k in range(j.cb_vista.count())]
    v.cb_vista.setCurrentText("Esforço M3")
    assert "M3" in v.cabecalho
    assert j.cb_vista.currentText() == "Deformada"            # a principal não muda
    v.cb_vista.setCurrentText("Tensão de von Mises")
    assert "von Mises" in v.cabecalho or "Tensão" in v.cabecalho
    # câmeras independentes
    j.camera("iso")
    v.camera("xy")
    assert v.pl.camera.parallel_projection and not j.vista.camera.parallel_projection
    assert v.bt_cam["xy"].isChecked() and not v.bt_cam["iso"].isChecked()
    pos = v.pl.camera_position
    j.desenhar()                                             # redesenhar a principal não mexe na câmera da 2ª
    assert v.pl.camera_position == pos
    assert "M3" not in v.cabecalho                            # mas redesenha (agora von Mises)


def test_segunda_vista_acompanha_tema_e_modelo(j):
    j.dividir_tela("h")
    j.definir_tema("escuro")
    assert j.vista2.pl.renderer.GetGradientBackground()
    j.definir_tema("claro")
    assert not j.vista2.pl.renderer.GetGradientBackground()
    n = len(_atores(j.vista2.pl))
    assert n > 0


def test_combinacao_propria_sem_resultado(j):
    j.dividir_tela("v")
    v = j.vista2
    v.cb_vista.setCurrentText("Deformada")
    assert v.rodada() is not None
    j.proj.rodadas.clear()                                    # sem rodada: a 2ª vista não cai
    v.desenhar()
