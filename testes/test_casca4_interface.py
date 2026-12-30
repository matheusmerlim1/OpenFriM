"""Casca-4 (3): interface do modo Cascas — desfazer, salvar/reabrir, textos en/es e Ver malha em modelo grande.

- Configurar cascas (aplicar, excluir, regerar) e a troca do combo Modelo (Barras/Cascas) não guardavam marco de
  desfazer: Ctrl+Z depois deles voltava a operação ANTERIOR do modelo (ou nada) e a configuração da casca ficava.
  Agora cada uma guarda o modelo antes (j.marco) e o desfazer volta também o combo Modelo;
- salvar e reabrir mantém modelo Cascas e os ajustes por parede;
- o combo Modelo mostra "Cascas" — não tinha tradução (só "Cascas (shell)"): em inglês aparecia "Cascas"."""
import os

import pytest

from nucleo import casca_config as CC
from nucleo import casca_conversao as CV
from testes.test_casca_interface import _viga


@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6 import QtWidgets
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def j(app, tmp_path):
    from interface.app import Janela
    from nucleo.projeto import Projeto
    j = Janela(fora_da_tela=True)
    pj = Projeto.novo(tmp_path)
    _viga(pj.sap)
    j._carregar(pj)
    j.vista.ren_win.SetSize(1000, 700)
    yield j
    j.modificado = False
    j.close()


def _alma(d):
    barra = d.arvore.topLevelItem(0)
    return next(barra.child(i) for i in range(barra.childCount()) if barra.child(i).text(0) == "alma")


def test_desfazer_volta_modelo_e_configuracao_das_cascas(j):
    from interface.janela.casca_ribbon import abrir_config
    m0 = j.proj.sap
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    assert CC.em_cascas(j.proj.sap)
    d = abrir_config(j)
    _alma(d).setSelected(True)
    d.sp_t.setValue(8.0)
    assert d.aplicar() == 1
    f = min(j.proj.sap.barras)
    assert CV.ajustes(j.proj.sap)[f"{f}:alma"]["t"] == 8.0
    d.arvore.clearSelection()
    _alma(d).setSelected(True)
    assert d.excluir() == 1
    j.desfazer()                                               # volta a exclusão: a espessura fica
    a = CV.ajustes(j.proj.sap)[f"{f}:alma"]
    assert a["t"] == 8.0 and not a.get("excluir")
    d.regerar()
    assert CV.ajustes(j.proj.sap) == {}
    j.desfazer()                                               # volta o regerar
    assert CV.ajustes(j.proj.sap)[f"{f}:alma"]["t"] == 8.0
    j.desfazer()                                               # volta o aplicar
    assert f"{f}:alma" not in CV.ajustes(j.proj.sap)
    j.desfazer()                                               # volta a troca para Cascas
    assert not CC.em_cascas(j.proj.sap) and j.cb_modelo.currentData() == "barras"
    j.refazer()
    assert CC.em_cascas(j.proj.sap) and j.cb_modelo.currentData() == "cascas"
    assert j.proj.sap is m0                                    # o mesmo modelo (o desfazer troca o conteúdo)
    d.close()


def test_salvar_e_reabrir_em_cascas(j, tmp_path):
    from interface.janela.casca_ribbon import abrir_config
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    d = abrir_config(j)
    _alma(d).setSelected(True)
    d.sp_t.setValue(7.5)
    d.aplicar()
    d.close()
    f = min(j.proj.sap.barras)
    arq = tmp_path / "casca.$2k"
    j.proj.arquivo = arq
    assert j.salvar() is not None and arq.exists()
    j.modificado = False
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("barras"))
    j.modificado = False
    j.abrir(str(arq))
    assert CC.em_cascas(j.proj.sap) and j.cb_modelo.currentData() == "cascas"
    assert CV.ajustes(j.proj.sap)[f"{f}:alma"]["t"] == 7.5
    j.modificado = False


def test_textos_do_modo_cascas_traduzidos(j):
    from nucleo import idioma as I
    from interface.janela.casca_ribbon import abrir_config
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    d = abrir_config(j)
    textos = [d.lb_info.text(), j.cb_modelo.itemText(0), j.cb_modelo.itemText(1)]
    try:
        for cod in ("en", "es"):
            I.definir(cod)
            for t in textos:
                assert I.t(t) != t or (cod, t) == ("es", "Barras"), (cod, t)     # "Barras" é igual em espanhol
    finally:
        I.definir("pt")
    d.close()
