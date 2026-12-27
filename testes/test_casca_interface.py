"""Interface da análise em cascas (27/dez): combo Modelo de análise (aba 6) restringe Análise e Motor, grava no
projeto; Configurar cascas edita uma/várias/todas, exclui e regera; Ver malha desenha só na tela; Verificar modelo
leva a casca solta ao Configurar cascas."""
import pytest

from nucleo import casca_config as CC
from nucleo import casca_conversao as CV
from nucleo import modelador as MD
from nucleo.edicao.secoes import secao_para


@pytest.fixture(scope="module")
def app():
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6 import QtWidgets
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _viga(m):
    sec = secao_para(m, "W200X26.6", "A36")
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, 3000, 0, 0)
    f = MD.adicionar_barra(m, a, b, sec)
    MD.definir_apoio(m, a, (True, True, True, True, False, False))
    MD.definir_apoio(m, b, (False, True, True, True, False, False))
    MD.carga_distribuida(m, "DEAD", f, "Gravity", 5.0)
    return f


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


def test_combo_modelo_restringe_analise_e_motor(j):
    assert j.cb_modelo.currentData() == "barras" and not j.ac_cfg_casca.isEnabled()
    n_motores = j.cb_motor.count()
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    assert CC.em_cascas(j.proj.sap) and j.ac_cfg_casca.isEnabled()
    assert [j.cb_motor.itemData(i) for i in range(j.cb_motor.count())] == ["interno"]
    assert [j.cb_analise.itemData(i) for i in range(j.cb_analise.count())] == ["1a", "2a", "flamb"]
    assert j.cb_analise.itemData(0) and j.cb_analise.itemData(0, 3)          # dica (ToolTipRole = 3)
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("barras"))
    assert j.cb_motor.count() == n_motores and not CC.em_cascas(j.proj.sap)


def test_analisar_em_cascas_e_ver_malha_so_na_tela(j):
    from interface.janela import casca_vista as CVi
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    c = j.proj.combos[0]
    rod = j.proj.rodar(c, "1a", "interno")
    assert len(j.proj.malha_geo(c).cascas) > 50 and rod.final.desloc is not None
    j.ac_ver_malha.setChecked(True)
    txt = CVi.desenhar(j, j.vista)
    assert txt and "Cascas:" in txt and "elementos" in txt
    j._tema_render = object()                                  # plotter de figura: nada
    try:
        import pyvista as pv
        pl = pv.Plotter(off_screen=True)
        assert CVi.desenhar(j, pl) is None
        pl.close()
    finally:
        j._tema_render = None
    j.ac_ver_malha.setChecked(False)
    assert CVi.desenhar(j, j.vista) is None


def test_configurar_cascas_uma_varias_todas_excluir_regerar(j):
    from interface.janela.casca_ribbon import abrir_config
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    d = abrir_config(j)
    m = j.proj.sap
    barra = d.arvore.topLevelItem(0)
    assert barra.childCount() == 5                             # I: 4 meias-mesas + alma
    alma = next(barra.child(i) for i in range(barra.childCount()) if barra.child(i).text(0) == "alma")
    alma.setSelected(True)
    d.sp_t.setValue(8.0)
    assert d.aplicar() == 1
    f = min(m.barras)
    assert CV.ajustes(m)[f"{f}:alma"]["t"] == 8.0
    d.arvore.selectAll()                                       # todas
    d.sp_t.setValue(0.0)
    d.cb_form_sel.setCurrentIndex(d.cb_form_sel.findData("fina"))
    d.aplicar()
    assert all(CV.ajustes(m)[p["chave"]].get("form") == "fina" for p in CV.paredes_da_barra(m, f))
    d.arvore.clearSelection()
    barra = d.arvore.topLevelItem(0)
    barra.child(0).setSelected(True)
    assert d.excluir() == 1
    assert sum(p["excluir"] for p in CV.paredes_da_barra(m, f)) == 1
    d.regerar()
    assert CV.ajustes(m) == {}
    d.close()


def test_casca_solta_vai_para_configurar_cascas(j):
    from interface.janela import ir_para_correcao as IR
    m = j.proj.sap
    MD.definir_secao_area(m, "CH", "casca", "A36", 8.0)
    n = [MD.adicionar_no(m, x, y, 500.0) for x, y in ((0, 0), (1000, 0), (1000, 1000), (0, 1000))]
    MD.adicionar_area(m, n, "CH")
    from nucleo import verificar_modelo as VM
    item = next(x for x in VM.verificar(m) if "Casca solta" in x["texto"])
    assert IR.destino(item).startswith("6 Análise e ajustes › Configurar cascas")
    assert IR.ir_para(j, item) == "cascas" and j.dlg_cascas.isVisible()
    j.dlg_cascas.close()
