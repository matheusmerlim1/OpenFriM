"""Tema claro / escuro (09/dez: "ajuste o programa para poder mudar o tema para claro e escuro")."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from interface import tema as T  # noqa: E402


def test_tema_invalido_cai_no_claro():
    assert T.valido("escuro") == "escuro"
    assert T.valido(None) == T.valido("roxo") == "claro"
    assert T.cores("escuro")["texto"] != T.cores("claro")["texto"]


@pytest.fixture()
def j():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    yield j
    j.definir_tema("claro")
    j.modificado = False
    j.close()


def _fundo(pl):
    return tuple(round(c, 3) for c in pl.renderer.GetBackground())


def test_alternar_tema_muda_vista_janela_e_fica_salvo(j):
    from PySide6.QtWidgets import QApplication
    claro = _fundo(j.vista)
    assert claro == (1.0, 1.0, 1.0)
    j.ac_escuro.trigger()                                    # Vista › Tema escuro
    assert j.tema == "escuro" and j.ac_escuro.isChecked()
    assert _fundo(j.vista) != claro and j.vista.renderer.GetGradientBackground()
    assert j.cfg.value("tema") == "escuro"
    assert T.escuro_na_tela(QApplication.instance())
    assert j._cores()["texto"] == T.cores("escuro")["texto"]
    assert j.hud._cor() != (0.22, 0.25, 0.28)                  # ícones da barra de vista claros no escuro
    from interface.app import Janela                         # próxima vez abre no escuro
    j2 = Janela(fora_da_tela=True)
    try:
        assert j2.tema == "escuro" and j2.ac_escuro.isChecked()
    finally:
        j2.close()
    j.ac_escuro.trigger()
    assert j.tema == "claro" and _fundo(j.vista) == claro
    assert not T.escuro_na_tela(QApplication.instance())


def test_figura_exportada_sai_sempre_no_claro(j, tmp_path):
    from nucleo.projeto import Projeto
    from nucleo import modelador as M
    pj = Projeto.novo()
    m = pj.sap
    M.adicionar_no(m, 0, 0, 0)
    j._carregar(pj)
    j.definir_tema("escuro")
    usados = []
    orig = j._rotulos
    j._rotulos = lambda pl, pts, textos, cor=None, fundo=None, tam=None: (usados.append(j._cores()["nome"]),
                                                                          orig(pl, pts, textos, cor, fundo, tam))
    arq = j.salvar_figura(str(tmp_path / "f.png"))
    assert arq and os.path.exists(arq)
    assert j._tema_render is None and j._cores()["nome"] == "Escuro"
    assert all(n == "Claro" for n in usados)
