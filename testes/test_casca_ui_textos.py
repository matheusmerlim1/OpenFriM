"""Textos da análise em cascas sem corte nem sobreposição (casca-2, 27/dez):
- Ver malha: legenda num bloco só (canto de baixo à direita), uma informação por linha, com a malha das barras
  (beam) do modelo em CASCAS para comparar com a de análise;
- Configurar cascas: coluna "Casca" com o nome inteiro (barra e paredes: "mesa superior (lado −3)"), espessura com
  unidade;
- aba 6: Ver malha embaixo do combo Modelo; Configurar cascas… só aparece em CASCAS (a faixa compactava em 1280 px)."""
import pytest

from nucleo import casca_config as CC
from nucleo import casca_malha as CM
from nucleo import modelador as MD
from nucleo.edicao.secoes import secao_para


@pytest.fixture(scope="module")
def app():
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6 import QtWidgets
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def j(app, tmp_path):
    from interface.app import Janela
    from nucleo.projeto import Projeto
    j = Janela(fora_da_tela=True)
    pj = Projeto.novo(tmp_path)
    m = pj.sap
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, 3000, 0, 0)
    MD.adicionar_barra(m, a, b, secao_para(m, "W200X26.6", "A36"))
    c = MD.adicionar_no(m, 3000, 2000, 0)
    MD.adicionar_barra(m, b, c, secao_para(m, "C200X17.1", "A36"))
    MD.definir_apoio(m, a, (True,) * 6)
    MD.definir_apoio(m, c, (True,) * 6)
    j._carregar(pj)
    j.vista.ren_win.SetSize(1000, 700)
    yield j
    j.modificado = False
    j.close()


def test_resumo_uma_informacao_por_linha_e_malha_beam(j):
    d = CM.dados(j.proj, j.proj.combos[0])
    assert d["beam"] is None                                  # BARRAS: a malha de análise já é a das barras
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    d = CM.dados(j.proj, j.proj.combos[0])
    bm = d["beam"]
    assert len(bm["juntas"]) == 3 and len(bm["barras"]) >= 2 and len(bm["nos"]) == len(bm["barras"]) + 1
    linhas = CM.resumo(d).split("\n")
    assert linhas[0].startswith("Malha de análise:") and linhas[1].startswith("Cascas:")
    assert linhas[2].startswith("Razão de aspecto") and linhas[-1].startswith("Malha das barras (beam):")
    assert all(len(x) <= 90 for x in linhas)                  # nada de linha comprida cobrindo a vista


def test_legenda_no_canto_de_baixo_e_beam_desenhado(j):
    from interface.janela import casca_vista as CVi
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    j.ac_ver_malha.setChecked(True)
    txt = CVi.desenhar(j, j.vista)
    assert "Malha das barras (beam)" in txt
    atores = j.vista.renderer.actors
    assert "ver_malha_beam" in atores and "ver_malha_beam_juntas" in atores
    leg = atores["ver_malha_legenda"]
    assert leg.GetText(1) == txt                              # vtkCornerAnnotation: 1 = canto de baixo à direita
    j.ac_ver_malha.setChecked(False)


def test_arvore_nomes_inteiros_e_espessura_com_unidade(j):
    from PySide6.QtWidgets import QHeaderView
    from interface.janela.casca_ribbon import abrir_config
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    d = abrir_config(j)
    d.arvore.expandAll()
    cab = d.arvore.header()
    assert cab.sectionResizeMode(0) == QHeaderView.ResizeToContents
    barra = d.arvore.topLevelItem(0)
    assert barra.text(0) == "Barra 1 — W200X26.6"
    nomes = [barra.child(i).text(0) for i in range(barra.childCount())]
    assert nomes == ["mesa superior (lado −3)", "mesa superior (lado +3)", "mesa inferior (lado −3)",
                     "mesa inferior (lado +3)", "alma"]
    assert barra.child(0).text(1).endswith(" mm")
    fm = d.arvore.fontMetrics()
    for i in range(barra.childCount()):                       # coluna larga o bastante para o nome inteiro
        it = barra.child(i)
        assert d.arvore.columnWidth(0) >= fm.horizontalAdvance(it.text(0)) + 2 * d.arvore.indentation()
    u = d.arvore.topLevelItem(1)
    assert [u.child(i).text(0) for i in range(u.childCount())] == ["mesa superior", "mesa inferior", "alma"]
    d.close()


def test_faixa_ver_malha_no_grupo_e_configurar_so_em_cascas(j):
    assert j.cb_modelo.parentWidget() is not None
    grupo = j.cb_modelo.parentWidget()
    from PySide6.QtWidgets import QToolButton
    assert any(b.defaultAction() is j.ac_ver_malha for b in grupo.findChildren(QToolButton))
    assert not j.col_cfg_casca.isVisibleTo(j.col_cfg_casca.parentWidget())
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    assert j.col_cfg_casca.isVisibleTo(j.col_cfg_casca.parentWidget()) and j.ac_cfg_casca.isEnabled()
    assert CC.em_cascas(j.proj.sap)
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("barras"))
    assert not j.col_cfg_casca.isVisibleTo(j.col_cfg_casca.parentWidget())


@pytest.mark.parametrize("largura", [1280, 1366])
def test_configurar_cascas_e_ver_malha_com_o_nome_na_faixa(j, largura):
    """29/dez ("não tem o botão para configurar a casca"): compactada, a faixa deixava os dois só como ícone pequeno;
    Configurar cascas… agora é botão grande e os dois ficam com o nome em 1280/1366 px."""
    from PySide6.QtCore import Qt
    from interface.janela.casca_ribbon import _recompactar
    j.resize(largura, 800)
    j.show()
    j.cm.mostrar("6 Análise e ajustes")
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    from PySide6.QtWidgets import QApplication
    QApplication.processEvents()
    _recompactar(j.col_cfg_casca)
    pg = j.cm.paginas["6 Análise e ajustes"]
    for nome in ("Configurar cascas…", "Ver malha", "Combinações"):   # Combinações sumia ao trocar para Cascas
        assert pg.botoes[nome].toolButtonStyle() != Qt.ToolButtonIconOnly, nome
    assert pg.botoes["Configurar cascas…"].toolButtonStyle() == Qt.ToolButtonTextUnderIcon
    j.hide()
