"""Botão Materiais (15/dez): painel à esquerda para escolher o material e clicar nos perfis que o recebem."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from nucleo import modelador as M  # noqa: E402


def _duas_barras():
    m = M.novo_modelo()
    sec = "W200X26.6"
    m.secoes[sec] = M.secao_catalogo(sec, "A36")
    a, b, c = (M.adicionar_no(m, *p) for p in ((0, 0, 0), (2000, 0, 0), (4000, 0, 0)))
    return m, M.adicionar_barra(m, a, b, sec), M.adicionar_barra(m, b, c, sec)


def test_aplicar_material_nucleo_cria_secao_perfil_material():
    m, f1, f2 = _duas_barras()
    novas = M.aplicar_material(m, [f1], "A572Gr50")
    assert novas[f1] == "W200X26.6-A572Gr50" and m.secoes[novas[f1]]["Material"] == "A572Gr50"
    assert m.barras[f2]["secao"] == "W200X26.6"


@pytest.fixture()
def j(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.projeto import Projeto
    w = Janela(fora_da_tela=True)
    w._carregar(Projeto.novo(tmp_path))
    yield w
    w.modificado = False
    w.close()


def test_botao_materiais_abre_painel_e_aplica_nas_barras_clicadas(j):
    from nucleo import materiais as MT
    m, f1, f2 = _duas_barras()
    j.proj.sap.__dict__.update(m.__dict__)
    j._modelo_mudou()
    bt = next(a for a in j.findChildren(type(j.ac_perfis)) if a.text().replace("\n", " ") == "Materiais")
    bt.trigger()                                                       # botão da faixa → PropertyManager Material
    assert j.pm_ativo and j.pm.modo == "material" and j.pm.alvo == "barras"
    assert not j.pm.g_mat.isHidden() and j.pm.g_pad.isHidden()
    assert j.pm.cb_mat.currentData() == "A36"
    mt = MT.Material("Aço teste", "Aço carbono", "teste", 205000.0, 0.3, 7.85e-5, 345.0, 450.0)
    assert j.pm.material_da_biblioteca(lambda *a: mt) is mt and j.pm.cb_mat.currentData() == mt.nome_modelo
    j.pm.definir_selecao([f2])                                         # clicou só no 2º perfil
    assert "1 barra(s)" in j.pm.lb_mat.text() and "A36" in j.pm.lb_mat.text()
    assert j._pm_ok() and not j.pm_ativo
    sap = j.proj.sap
    assert sap.secoes[sap.barras[f2]["secao"]]["Material"] == mt.nome_modelo
    assert sap.secoes[sap.barras[f1]["secao"]]["Material"] == "A36"
    j.abrir_pm("material")
    from PySide6.QtWidgets import QMessageBox
    import unittest.mock as um
    with um.patch.object(QMessageBox, "warning") as w:
        assert not j._pm_ok()                                          # nada clicado: avisa e não fecha
        assert "Nada selecionado" in w.call_args[0][2]
