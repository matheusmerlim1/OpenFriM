"""Cargas unificadas (18/dez: "verifique a carga por clique se já tem a carga por nó — talvez valha a pena juntar os
dois"): na aba 4 um botão Cargas ▾ (Força no nó, Momento no nó, Distribuída na barra, Concentrada na barra) e o botão
Fixação abrem o MESMO painel já no tipo; os botões Força nos nós, Carga distribuída e Carga por clique saíram. Tudo o
que o PropertyManager antigo fazia continua possível no painel (um teste por item migrado), e árvore, menu de
contexto e atalhos do menu Estudo abrem o painel novo."""
import pytest
from PySide6.QtWidgets import QApplication, QPushButton

from nucleo import modelador as M
from nucleo.projeto import Projeto
from testes.test_interface_solidworks import app, j  # noqa: F401

ABA = "4 Fixações e cargas"


def _modelo(j, tmp_path):
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    n = [M.adicionar_no(m, x, 0, z) for x, z in ((0, 0), (0, 3000), (4000, 3000), (4000, 0))]
    fs = [M.adicionar_barra(m, n[k], n[k + 1], "T48") for k in range(3)]
    j._carregar(Projeto(tmp_path / "c.$2k", tmp_path / "t", m))
    j.camera("xz")
    j.desenhar()
    return j.proj.sap, n, fs


def test_botao_cargas_com_menu_e_fixacao_abrem_o_painel_no_tipo(j, tmp_path):  # noqa: F811
    _modelo(j, tmp_path)
    bts = j.cm.paginas[ABA].botoes
    assert {"Fixação", "Link", "Cargas", "Conferir entradas"} <= set(bts)
    assert not {"Força nos nós", "Carga distribuída", "Carga por clique"} & set(bts)       # botões antigos saíram
    assert not {"Força nos nós", "Carga distribuída", "Carga por clique"} & set(j._acoes_cm)
    menu = bts["Cargas"].menu()
    assert [a.text() for a in menu.actions()] == ["Força no nó", "Momento no nó", "Distribuída na barra",
                                                  "Concentrada na barra"]
    for a, tipo in zip(menu.actions(), ("no", "momento", "dist", "ponto")):
        a.trigger()
        assert j.cc_ativo() and j.cc_tipo == tipo and j.cb_cc_tipo.currentData() == tipo
        assert j.cc_norma.isVisibleTo(j.pcc) == (tipo in ("no", "dist"))
    bts["Cargas"].defaultAction().trigger()                  # clique no corpo do botão: Força no nó
    assert j.cc_tipo == "no"
    bts["Fixação"].defaultAction().trigger()
    assert j.cc_ativo() and j.cc_tipo == "apoio" and "apoio" in j.pcc.campos and not j.pm_ativo
    j.cc_fechar()


def test_campos_aparecem_conforme_a_escolha(j, tmp_path):  # noqa: F811
    """Componentes Fx…Mz, total repartido, pressão × área e trecho — os grupos do PM antigo, no mesmo painel."""
    _modelo(j, tmp_path)
    j.abrir_carga_clique("no")
    c, f = j.pcc.campos, j.pcc.form
    assert {"fx", "fy", "fz", "mx", "my", "mz", "reparte"} <= set(c) and not f.isRowVisible(c["fx"])
    j.pcc.definir("direcao", "comp")
    assert all(f.isRowVisible(c[k]) for k in ("fx", "fy", "fz", "mx", "my", "mz")) and not f.isRowVisible(c["valor"])
    j.pcc.definir("direcao", "X")
    j.pcc.definir("reparte", "total")
    assert c["valor"].suffix() == " kN (total)"
    j.abrir_carga_clique("dist")
    c, f = j.pcc.campos, j.pcc.form
    assert j.pcc.valores()["reparte"] == "item"               # abrir de novo: "por item", barra inteira, uniforme
    assert not f.isRowVisible(c["a"]) and not f.isRowVisible(c["area"])
    j.pcc.definir("trecho", "sim")
    assert f.isRowVisible(c["a"]) and f.isRowVisible(c["b"])
    j.pcc.definir("reparte", "pressao")
    assert f.isRowVisible(c["area"]) and not c["variavel"].isEnabled() and not f.isRowVisible(c["a"])
    assert c["valor"].suffix() == " kN/m² (pressão)"
    j.cc_fechar()


def test_pressao_e_trecho_pela_interface(j, tmp_path):  # noqa: F811
    m, n, fs = _modelo(j, tmp_path)
    j.abrir_carga_clique("dist", "V")
    j.cc_definir_selecao(fs[:2])
    j.pcc.definir("direcao", "X")
    j.pcc.definir("reparte", "pressao")
    j.pcc.definir("valor", 1.0)
    j.pcc.definir("area", 6.0)
    assert j.cc_aplicar(True)                                # Recarregar: continua aberto
    assert [c.trechos[0][2] for c in m.padroes["V"].barras] == pytest.approx([1.0, 0.75])   # 3 kN ÷ L
    j.pcc.definir("reparte", "item")
    j.pcc.definir("trecho", "sim")
    j.pcc.definir("a", 1000.0)
    j.pcc.definir("b", 2000.0)
    j.cc_definir_selecao([fs[1]])
    assert j.cc_aplicar()
    assert m.padroes["V"].barras[-1].trechos[0][:2] == (1000.0, 2000.0)


def test_limpar_selecao(j, tmp_path):  # noqa: F811
    m, n, fs = _modelo(j, tmp_path)
    j.abrir_carga_clique("no")
    j.cc_definir_selecao(n[:3])
    bt = next(b for b in j.pcc.findChildren(QPushButton) if b.text() == "Limpar seleção")
    bt.click()
    assert j.cc_sel == [] and "0 nó(s)" in j.pcc.lb_sel.text()
    j.cc_fechar()


def test_arvore_menu_de_contexto_e_menu_estudo_abrem_o_painel_novo(j, tmp_path):  # noqa: F811
    m, n, fs = _modelo(j, tmp_path)
    j.arvore.carregar(m)
    acoes = {a.text(): a for a in j.arvore.montar_menu(None, j.arvore.item_de(("padrao", "DEAD"))).actions()}
    for txt, tipo in (("Força / momento nos nós…", "no"), ("Momento no nó…", "momento"),
                      ("Carga distribuída nas barras…", "dist"), ("Carga concentrada na barra…", "ponto")):
        acoes[txt].trigger()
        assert j.cc_ativo() and j.cc_tipo == tipo and j.pcc.valores()["padrao"] == "DEAD", txt
    acoes = {a.text(): a for a in j.arvore.montar_menu(None, j.arvore.item_de(("grupo_fix",))).actions()}
    acoes["Nova fixação…"].trigger()
    assert j.cc_tipo == "apoio"
    acoes["Novo link (prender nós sem barra)…"].trigger()     # o link continua no PropertyManager
    assert j.pm_ativo and j.pm.modo == "link" and not j.cc_ativo()
    j.fechar_pm()
    menu = {a.text(): a for mn in j.menuBar().actions() if mn.menu() for a in mn.menu().actions()}
    for txt, tipo, atalho in (("Acessório de fixação…", "apoio", "Ctrl+Shift+F"),
                              ("Força / momento nos nós…", "no", "Ctrl+Shift+N"),
                              ("Carga distribuída nas barras…", "dist", "Ctrl+Shift+D"),
                              ("Carga concentrada na barra…", "ponto", "")):
        assert menu[txt].shortcut().toString() == atalho
        menu[txt].trigger()
        assert j.cc_ativo() and j.cc_tipo == tipo, txt
    j.cc_fechar()


def test_editar_pela_arvore_forca_pontual_e_fixacao(j, tmp_path):  # noqa: F811
    m, n, fs = _modelo(j, tmp_path)
    j.abrir_carga_clique("ponto", "P")
    j.cc_definir_selecao([fs[1]])
    j.pcc.definir("valor", 2.0)
    j.pcc.definir("dist", 1000.0)
    assert j.cc_aplicar()
    j.abrir_carga_clique("no", "P")
    j.cc_definir_selecao([n[1]])
    j.pcc.definir("direcao", "comp")
    j.pcc.definir("fx", 1.0)
    j.pcc.definir("mz", 2.0)
    assert j.cc_aplicar()
    j.arvore.carregar(m)
    arv = j.arvore
    arv.itemDoubleClicked.emit(arv.item_de(("pontual", "P", 0)), 0)        # pontual: antes não era editável
    assert j.cc_ativo() and j.cc_tipo == "ponto" and j.cc_editando == ("pontual", "P", 0)
    assert j.pcc.valores()["dist"] == pytest.approx(1000.0) and j.cc_sel == [fs[1]]
    j.pcc.definir("dist", 1500.0)
    assert j.cc_aplicar()
    assert [(p.dist, p.P) for p in m.padroes["P"].pontos] == [(1500.0, 2000.0)]
    menu = {a.text(): a for a in arv.montar_menu(None, arv.item_de(("pontual", "P", 0))).actions()}
    assert "Editar…" in menu
    arv.itemDoubleClicked.emit(arv.item_de(("nodal", "P", 0)), 0)           # força com 2 componentes
    assert j.cc_tipo == "no" and j.pcc.valores()["direcao"] == "comp" and j.pcc.valores()["mz"] == 2.0
    j.pcc.definir("mz", 0.0)
    assert j.cc_aplicar()
    assert list(m.padroes["P"].nos[0][1]) == [1000.0, 0, 0, 0, 0, 0]
    j.abrir_carga_clique("apoio")
    j.cc_definir_selecao([n[0]])
    assert j.cc_aplicar()
    arv.itemDoubleClicked.emit(arv.item_de(("fixacao", n[0])), 0)
    assert j.cc_tipo == "apoio" and j.cc_sel == [n[0]] and not j.cb_cc_tipo.isEnabled()
    j.cc_definir_selecao([n[3]])                                            # troca o nó: o antigo fica livre
    assert j.cc_aplicar()
    assert n[0] not in m.restricoes and n[3] in m.restricoes
    QApplication.processEvents()
