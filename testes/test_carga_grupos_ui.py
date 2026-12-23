"""Grupos no painel de Fixação e de Cargas — interface (pedido de 23/dez): caixa Grupos (Novo / Excluir / renomear),
lista dos nós/barras do grupo ativo (clique realça, Remover, Mover para), abrir mostra os grupos que já existem, ✓
grava todos os grupos mudados de uma vez, Ctrl+Z desfaz; modos da direção (componentes, plano) no painel."""
import numpy as np
import pytest
from PySide6.QtCore import Qt

from nucleo import carga_clique as CC
from nucleo import modelador as M
from nucleo.projeto import Projeto
from testes.test_interface_solidworks import app, j  # noqa: F401


def _modelo(j, tmp_path):
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    n = [M.adicionar_no(m, x, 0, z) for x, z in ((0, 0), (0, 3000), (4000, 3000), (4000, 0))]
    fs = [M.adicionar_barra(m, n[k], n[k + 1], "T48") for k in range(3)]
    j._carregar(Projeto(tmp_path / "c.$2k", tmp_path / "t", m))
    j.camera("xz")
    j.desenhar()
    return j.proj.sap, n, fs


def _grupos(j):
    return [j.cc_caixa.lista.item(i).text() for i in range(j.cc_caixa.lista.count())]


def _itens(j):
    return [j.cc_itens.item(i).text() for i in range(j.cc_itens.count())]


def test_fixacao_dois_grupos_itens_remover_mover_e_desfazer(j, tmp_path):  # noqa: F811
    m, n, fs = _modelo(j, tmp_path)
    j.abrir_carga_clique("apoio")
    assert j.cc_caixa.isVisibleTo(j.pcc) and len(_grupos(j)) == 1          # um grupo = o painel de antes
    j.cc_definir_selecao([n[0], n[3]])
    assert _itens(j) == ["Nó 1 — (0; 0; 0)", "Nó 4 — (4000; 0; 0)"]
    j.cc_itens.clicou.emit(n[3])                                           # clique na lista: realça na vista
    assert j.cc_realce == n[3]
    j.desenhar()
    j.cc_caixa.bt_novo.click()                                             # Grupo 2: rotulados
    assert len(_grupos(j)) == 2 and j.cc_sel == []
    j.pcc.definir("apoio", "Rótula (fixo)")
    j.cc_definir_selecao([n[1], n[3]])                                     # o nó 4 sai do Grupo 1
    j.cc_caixa.lista.setCurrentRow(0)
    assert j.cc_sel == [n[0]] and j.pcc.valores()["apoio"] == "Engaste"
    j.cc_caixa.lista.setCurrentRow(1)
    menu = {a.text(): a for a in j.cc_itens.montar_menu(j.cc_itens.item(0)).actions()}
    assert {"Remover", "Mover para", "Mostrar na vista"} <= set(menu)
    j.cc_itens.mover.emit([n[1]], 0)                                       # Mover para › Grupo 1
    assert j.cc_sel == [n[3]]
    j.cc_itens.remover.emit([n[3]])
    assert j.cc_sel == []
    j.cc_definir_selecao([n[3]])
    assert j.cc_aplicar()
    assert m.restricoes[n[0]] == m.restricoes[n[1]] == (True,) * 6
    assert m.restricoes[n[3]] == (True, True, True, False, False, False)
    assert [g["nome"] for g in m.grupos_fixacao] == ["Grupo 1", "Grupo 2"]
    j.abrir_carga_clique("apoio")                                          # reabrir: os 2 grupos e um novo
    assert len(_grupos(j)) == 3 and "Engaste" in _grupos(j)[0] and "Rótula" in _grupos(j)[1]
    j.cc_caixa.lista.setCurrentRow(1)
    j.cc_caixa.nome_hook = lambda atual: "Rotulados"
    j.cc_caixa.pedir_nome(1)
    j.pcc.definir("apoio", "Engaste")                                      # ajustar todo o grupo de uma vez
    assert j.cc_aplicar()
    assert m.restricoes[n[3]] == (True,) * 6 and [g["nome"] for g in m.grupos_fixacao] == ["Grupo 1", "Rotulados"]
    j.desfazer()
    assert j.proj.sap.restricoes[n[3]] == (True, True, True, False, False, False)


def test_fixacao_de_arquivo_antigo_agrupa_por_configuracao(j, tmp_path):  # noqa: F811
    m, n, fs = _modelo(j, tmp_path)
    for k, ap in ((0, "Engaste"), (1, "Rótula (fixo)"), (3, "Engaste")):
        CC.aplicar(m, "apoio", [n[k]], {"apoio": ap})
    j.abrir_carga_clique("apoio")
    gs = _grupos(j)
    assert len(gs) == 3 and "Engaste" in gs[0] and "2 nó(s)" in gs[0] and "Rótula" in gs[1]
    j.cc_caixa.lista.setCurrentRow(0)
    assert j.cc_sel == [n[0], n[3]]
    j.cc_caixa.bt_excluir.click()                                          # excluir o grupo: os nós ficam livres
    assert j.cc_aplicar()
    assert n[0] not in m.restricoes and n[3] not in m.restricoes and n[1] in m.restricoes


def test_cargas_do_padrao_por_grupo_editar_um_grupo_inteiro(j, tmp_path):  # noqa: F811
    m, n, fs = _modelo(j, tmp_path)
    for k in (1, 2):
        CC.aplicar(m, "no", [n[k]], {"padrao": "DEAD", "direcao": "Gravity", "valor": 10.0})
    CC.aplicar(m, "dist", [fs[1]], {"padrao": "DEAD", "direcao": "X", "valor": 1.0})
    j.abrir_carga_clique("no", "DEAD")
    gs = _grupos(j)
    assert len(gs) == 3 and "Força 10 kN" in gs[0] and "2 nó(s)" in gs[0] and "Distribuída" in gs[1]
    j.cc_caixa.lista.setCurrentRow(0)
    assert j.cc_tipo == "no" and j.cc_sel == [n[1], n[2]] and j.pcc.valores()["valor"] == 10.0
    j.pcc.definir("valor", 4.0)
    assert j.cc_aplicar()
    assert [F[2] for _, F in m.padroes["DEAD"].nos] == [-4000.0, -4000.0]
    assert len(m.padroes["DEAD"].barras) == 1 and m.padroes["DEAD"].barras[0].trechos[0][2] == 1.0


def test_modo_componentes_e_plano_no_painel(j, tmp_path):  # noqa: F811
    m, n, fs = _modelo(j, tmp_path)
    j.abrir_carga_clique("dist", "V")
    c, f = j.pcc.campos, j.pcc.form
    assert j.pcc.valores()["modo"] == "eixo" and f.isRowVisible(c["direcao"]) and not f.isRowVisible(c["fx"])
    assert j.pcc.campos["direcao"].findData("-2") >= 0                    # eixo local da barra
    j.pcc.definir("modo", "comp")
    assert f.isRowVisible(c["fx"]) and not f.isRowVisible(c["valor"]) and f.isRowVisible(c["sistema"])
    assert f.labelForField(c["fx"]).text() == "qx" and not c["variavel"].isEnabled()
    j.pcc.definir("sistema", "local")
    assert f.labelForField(c["fz"]).text() == "q3"
    j.pcc.definir("sistema", "global")
    j.pcc.definir("fx", 1.0)
    j.pcc.definir("fz", -2.0)
    j.cc_definir_selecao([fs[1]])
    assert j.cc_aplicar(True)
    assert [(list(x.direcao), x.trechos[0][2]) for x in m.padroes["V"].barras] == [([1, 0, 0], 1.0), ([0, 0, 1], -2.0)]
    j.cb_cc_tipo.setCurrentIndex(j.cb_cc_tipo.findData("no"))
    j.pcc.definir("modo", "plano")
    assert f is j.pcc.form and j.pcc.form.isRowVisible(j.pcc.campos["plano"])
    j.pcc.definir("plano", "Plano XZ (Y = 0)")
    j.pcc.definir("valor", 3.0)
    j.cc_definir_selecao([n[1]])
    assert "(0; −1; 0)" in j.pcc.lb_sel.text()                             # a direção que o plano dá
    assert j.cc_aplicar()
    assert np.allclose(m.padroes["V"].nos[-1][1], [0, -3000.0, 0, 0, 0, 0])
    j.abrir_carga_clique("dist", "V")                                      # reabrir: o grupo dos componentes
    j.cc_caixa.lista.setCurrentRow(0)
    assert j.pcc.valores()["modo"] == "comp" and j.pcc.valores()["fz"] == pytest.approx(-2.0)
    j.cc_fechar()


def test_cor_do_padrao_no_painel_e_nas_setas(j, tmp_path):  # noqa: F811
    m, n, fs = _modelo(j, tmp_path)
    CC.aplicar(m, "no", [n[1]], {"padrao": "DEAD", "direcao": "Gravity", "valor": 1.0})
    CC.aplicar(m, "no", [n[2]], {"padrao": "DEAD2", "direcao": "Gravity", "valor": 1.0})
    j._modelo_mudou()
    from interface.estudo_pm.textos import cor_padrao
    azul = cor_padrao(m, "DEAD2")
    assert azul == "#1e88e5"                                               # o quadrado azul da árvore
    setas = []
    orig = j._setas
    j._setas = lambda pl, c, v, cor, cab, **kw: (setas.append(cor), orig(pl, c, v, cor, cab, **kw))[1]
    j.cb_combo.setCurrentText("DEAD2")
    j.cb_vista.setCurrentText("Cargas")
    j.desenhar()
    assert azul in setas and "#d81b60" not in setas                       # antes: tudo magenta
    j.abrir_carga_clique("no", "DEAD2")
    assert j.bt_cc_cor.property("cor") == azul and j.w_cc_cor.isVisibleTo(j.pcc)
    j.cor_hook = lambda atual: "#00ff00"
    j.bt_cc_cor.click()
    assert m.padroes["DEAD2"].cor == "#00ff00" and j.bt_cc_cor.property("cor") == "#00ff00"
    j.cc_fechar()
    setas.clear()
    j.cb_combo.setCurrentText("DEAD2")
    j.cb_vista.setCurrentText("Cargas")
    j.desenhar()
    assert "#00ff00" in setas
    j.desfazer()
    assert not j.proj.sap.padroes["DEAD2"].cor
    j._setas = orig


def test_arvore_por_grupo_duplo_clique_menu_excluir_e_quadrado_da_cor(j, tmp_path):  # noqa: F811
    m, n, fs = _modelo(j, tmp_path)
    for k in (1, 2):
        CC.aplicar(m, "no", [n[k]], {"padrao": "DEAD", "direcao": "Gravity", "valor": 10.0})
    CC.aplicar(m, "apoio", [n[0], n[3]], {"apoio": "Engaste"})
    arv = j.arvore
    arv.carregar(m)
    g = arv.item_de(("grupo_carga", "DEAD", "Grupo 1"))
    assert g is not None and "Força 10 kN" in g.text(0) and g.childCount() == 2
    assert g.child(0).data(0, Qt.UserRole) == ("nodal", "DEAD", 0)
    fx = arv.item_de(("grupo_fixacao", "Grupo 1"))
    assert fx is not None and "Engaste — nó(s) 1, 4" in fx.text(0)
    assert fx.child(1).data(0, Qt.UserRole) == ("fixacao", n[3])
    arv.itemDoubleClicked.emit(g, 0)                                       # duplo clique: o painel no grupo
    assert j.cc_ativo() and j.cc_sel == [n[1], n[2]] and j.cc_gr_atual()["nome"] == "Grupo 1"
    j.cc_fechar()
    menu = {a.text(): a for a in arv.montar_menu(None, arv.item_de(("grupo_carga", "DEAD", "Grupo 1"))).actions()}
    assert {"Editar…", "Excluir grupo (Del)"} <= set(menu)
    menu["Excluir grupo (Del)"].trigger()
    assert not m.padroes["DEAD"].nos
    j.desfazer()
    assert len(j.proj.sap.padroes["DEAD"].nos) == 2
    arv.carregar(j.proj.sap)
    ip = arv.item_de(("padrao", "DEAD"))
    from interface.estudo_pm.arvore_grupos_carga import padrao_no_quadrado, retangulo_quadrado
    arv.scrollToItem(ip)
    r = retangulo_quadrado(arv, ip)
    assert padrao_no_quadrado(arv, r.center()) == "DEAD"
    j.cor_hook = lambda atual: "#123456"
    menu = {a.text(): a for a in arv.montar_menu(None, ip).actions()}
    menu["Cor do padrão…"].trigger()
    assert j.proj.sap.padroes["DEAD"].cor == "#123456"
