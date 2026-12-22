"""Coluna da direita só de consulta (22/dez, pedido do usuário): as tabelas do painel Modelo não editam; tudo o que
entra no modelo entra pelo painel de edição da esquerda (duplo clique na linha / Editar… → PainelFerramenta com ✓,
Recarregar e ✗). Um teste por aba, editor solto e na janela, e o núcleo (separar trecho de carga distribuída)."""
from __future__ import annotations

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import Qt  # noqa: E402

from nucleo import modelador as M  # noqa: E402
from nucleo.conversor_sap import Padrao  # noqa: E402
from testes.test_simulacoes import app, j  # noqa: F401,E402


def _modelo():
    m = M.novo_modelo()
    m.secoes["W250X32.7"] = M.secao_catalogo("W250X32.7", "A36")
    a, b, c = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 6000, 0, 0), M.adicionar_no(m, 6000, 0, 3000)
    M.adicionar_barra(m, a, b, "W250X32.7")
    M.adicionar_barra(m, b, c, "W250X32.7")
    M.definir_apoio(m, a, M.APOIOS["Engaste"])
    m.padroes["LIVE"] = Padrao("LIVE")
    M.carga_distribuida(m, "DEAD", 1, "Gravity", 4.0)
    m.padroes["DEAD"].nos.append((c, np.array([1e3, 0, 0, 0, 0, 0.0])))
    m.combos["C1"] = {"tipo": "Linear Add", "casos": [("DEAD", 1.0)], "aco": "Strength"}
    return m


@pytest.fixture()
def ed(app):  # noqa: F811
    from interface.editor import EditorModelo
    e = EditorModelo()
    e.definir_modelo(_modelo())
    e._erro = lambda err: e.__dict__.setdefault("erros", []).append(str(err))    # sem caixa de mensagem
    return e


def _tabelas(ed):
    a = ed.aba_areas
    return [ed.t_nos, ed.t_barras, ed.t_secoes, ed.t_mat, ed.t_pad, ed.t_cn, ed.t_cd, ed.t_comb, a.t_sec, a.t_areas,
            a.t_cargas]


# ---- direita: só consulta -------------------------------------------------------------------------------------------
def test_tabelas_da_direita_nao_editam(ed):
    for t in _tabelas(ed):
        assert t.editTriggers() == QtWidgets.QAbstractItemView.NoEditTriggers
        for i in range(t.rowCount()):
            for c in range(t.columnCount()):
                assert t.cellWidget(i, c) is None, (t, i, c)                    # sem caixas de escolha
        if t.rowCount():
            ix = t.model().index(0, 0)
            assert not (t.model().flags(ix) & Qt.ItemIsEditable)
    assert ed.t_nos.texto(0, 4) == "Engaste" and ed.t_barras.texto(0, 3) == "W250X32.7"
    assert ed.t_pad.texto(1, 2) == "Other" or ed.t_pad.texto(0, 2) == "Dead"


def test_comandos_de_incluir_ficam_no_painel_da_esquerda(ed):
    from interface.editor_abas.edicao import ABAS_EDICAO
    for aba in ABAS_EDICAO:
        p = ed.editar(aba)
        assert p is not None and ed.forms[aba].parent() is p and ed.forms[aba].isVisibleTo(p)
        assert not ed.abas.isAncestorOf(ed.forms[aba])                           # nada de edição à direita
    assert ed.paineis["Barras"].isAncestorOf(ed.cx_barra_nova) and ed.paineis["Barras"].isAncestorOf(ed.cx_molas)
    assert ed.paineis["Norma"].isAncestorOf(ed.cb_norma) and ed.cb_norma.currentText() in ed.lb_norma_resumo.text()


# ---- esquerda: um item por aba --------------------------------------------------------------------------------------
def _duplo(t, linha):
    t.doubleClicked.emit(t.model().index(linha, 0))


def test_no_coordenadas_e_apoio(ed):
    _duplo(ed.t_nos, 1)
    p = ed.paineis["Nós"]
    assert ed._edicao == ["Nós", ("nos", [2])] and p.campos["x"].value() == 6000
    p.campos["z"].setValue(500)
    p.campos["apoio"].setCurrentIndex(p.campos["apoio"].findData("Rótula (fixo)"))
    assert p.bt_recarregar.isEnabled()                                           # alterou: Recarregar aceso
    assert ed.aplicar_edicao(False)                                              # Recarregar: aplica e fica
    assert ed.m.juntas[2][2] == 500 and ed.m.restricoes[2] == M.APOIOS["Rótula (fixo)"]
    assert ed._edicao[0] == "Nós" and not p.bt_recarregar.isEnabled()
    assert ed.t_nos.texto(1, 3) == "500"                                         # tabela da direita atualizada


def test_varios_nos_so_apoio(ed):
    ed.editar("Nós", ("nos", [2, 3]))
    p = ed.paineis["Nós"]
    assert not p.campos["x"].isEnabled()
    p.campos["apoio"].setCurrentIndex(p.campos["apoio"].findData("Engaste"))
    ed.aplicar_edicao()
    assert ed._edicao is None and all(ed.m.restricoes[k] == M.APOIOS["Engaste"] for k in (2, 3))


def test_barra_nos_secao_rotula_insercao(ed):
    ed.editar("Barras", ("barras", [2]))
    p = ed.paineis["Barras"]
    p.campos["secao"].setCurrentText("w200x15")                                  # do catálogo, minúsculas
    p.campos["rel_j"].setCurrentIndex(p.campos["rel_j"].findData("M2 + M3 (rótula)"))
    p.campos["cardinal"].setCurrentIndex(p.campos["cardinal"].findData("Topo (meio)"))
    assert ed.aplicar_edicao()
    b = ed.m.barras[2]
    assert b["secao"] == "W200X15" and "W200X15" in ed.m.secoes and b["rel_j"] == ("M2J", "M3J")
    assert b["cardinal"] == M.INSERCAO["Topo (meio)"]
    ed.editar("Barras", ("barras", [2]))
    p.campos["j"].setValue(99)                                                   # nó que não existe
    assert not ed.aplicar_edicao() and "99" in ed.erros[-1] and ed.m.barras[2]["j"] == 3


def test_barra_clicada_na_vista_troca_o_item(ed):
    ed.editar("Barras", ("barras", [1]))
    ed.selecionar_barra(2)
    assert ed._edicao == ["Barras", ("barras", [2])]


def test_secao_material_padrao_combinacao(ed):
    ed.m.materiais["A572Gr50"] = dict(M.MATERIAIS_PADRAO["A572Gr50"])
    ed.recarregar()
    ed.editar("Seções", ("secao", "W250X32.7"))
    p = ed.paineis["Seções"]
    p.campos["material"].setCurrentIndex(p.campos["material"].findData("A572Gr50"))
    ed.aplicar_edicao()
    assert ed.m.secoes["W250X32.7"]["Material"] == "A572Gr50"
    ed.editar("Materiais", ("material", "A36"))
    p = ed.paineis["Materiais"]
    assert p.campos["gama"].value() == pytest.approx(78.49)
    p.campos["Fy"].setValue(300)
    ed.aplicar_edicao()
    assert ed.m.materiais["A36"]["Fy"] == 300 and ed.m.materiais["A36"]["E"] == 200000
    _duplo(ed.t_pad, 1)                                                          # LIVE
    p = ed.paineis["Cargas"]
    p.campos["tipo"].setCurrentIndex(p.campos["tipo"].findData("Live"))
    p.campos["pp"].setValue(0.5)
    ed.aplicar_edicao()
    assert ed.m.padroes["LIVE"].tipo == "Live" and ed.m.padroes["LIVE"].peso_proprio == 0.5
    ed.editar("Combinações", ("combo", "C1"))
    p = ed.paineis["Combinações"]
    p.campos["fatores"].setText("1,2 DEAD + 1,6 LIVE")
    p.campos["aco"].setChecked(False)
    ed.aplicar_edicao()
    assert ed.m.combos["C1"]["casos"] == [("DEAD", 1.2), ("LIVE", 1.6)] and ed.m.combos["C1"]["aco"] is None
    ed.editar("Combinações", ("combo", "C1"))
    p.campos["fatores"].setText("1 VENTO")
    assert not ed.aplicar_edicao() and "VENTO" in ed.erros[-1]


def test_cancelar_nao_aplica_e_norma_volta(ed):
    ed.editar("Nós", ("nos", [3]))
    ed.paineis["Nós"].campos["x"].setValue(1)
    ed.cancelar_edicao()
    assert ed.m.juntas[3][0] == 6000 and ed._edicao is None
    ed.editar("Norma")
    antes = dict(ed.m.verificacao)
    ed.cb_norma.setCurrentText("API RP 2A-WSD")                                  # vale na hora…
    assert ed.m.verificacao["Norma"] == "API RP 2A-WSD" and "API" in ed.lb_norma_resumo.text()
    ed.cancelar_edicao()                                                         # … e ✗ desfaz
    assert ed.m.verificacao == antes and ed.cb_norma.currentText() != "API RP 2A-WSD"


def test_areas_secao_area_e_carga(ed):
    a = ed.aba_areas
    M.definir_apoio(ed.m, 3, M.APOIOS["Engaste"])
    n4 = M.adicionar_no(ed.m, 0, 0, 3000)
    M.definir_secao_area(ed.m, "LAJE", "carga")
    k = M.adicionar_area(ed.m, [1, 2, 3, n4], "LAJE")
    M.carga_area(ed.m, "LIVE", k, "Gravidade (−Z)", 2e-3)
    ed.recarregar()
    _duplo(a.t_sec, 0)
    p = ed.paineis["Áreas"]
    assert ed._edicao[1] == ("secao_area", "LAJE")
    p.campos["tipo"].setCurrentIndex(p.campos["tipo"].findData("casca"))
    ed.aplicar_edicao()
    s = ed.m.secoes_area["LAJE"]
    assert s["tipo"] == "casca" and s["Material"] and s["espessura"] == 10.0     # material e espessura padrão
    _duplo(a.t_areas, 0)
    p.campos["nos"].setText("1, 2, 3")
    ed.aplicar_edicao()
    assert ed.m.areas[k]["nos"] == [1, 2, 3]
    _duplo(a.t_cargas, 0)
    p.campos["q"].setValue(5.0)
    ed.aplicar_edicao()
    assert ed.m.padroes["LIVE"].areas[0].q == pytest.approx(5e-3)


def test_carga_sem_janela_abre_o_padrao(ed):
    _duplo(ed.t_cn, 0)
    assert ed._edicao == ["Cargas", ("padrao", "DEAD")]


# ---- núcleo ---------------------------------------------------------------------------------------------------------
def test_separar_trecho_mantem_a_carga():
    from nucleo.cargas_trechos import separar_trecho
    m = _modelo()
    c = m.padroes["DEAD"].barras[0]
    c.trechos.append((3000.0, 6000.0, 1.0, 1.0))
    assert separar_trecho(m, "DEAD", 0, 1) == ("dist", "DEAD", 1)
    cs = m.padroes["DEAD"].barras
    assert len(cs) == 2 and cs[0].trechos == [(0.0, 6000.0, 4.0, 4.0)] and cs[1].trechos == [(3000.0, 6000.0, 1.0, 1.0)]
    assert separar_trecho(m, "DEAD", 1, 0) == ("dist", "DEAD", 1)               # um trecho só: nada muda


# ---- janela ---------------------------------------------------------------------------------------------------------
def test_janela_mostra_o_painel_na_esquerda(j):  # noqa: F811
    j.proj.sap.secoes["W250X32.7"] = M.secao_catalogo("W250X32.7", "A36")
    a, b = M.adicionar_no(j.proj.sap, 0, 0, 0), M.adicionar_no(j.proj.sap, 6000, 0, 0)
    M.adicionar_barra(j.proj.sap, a, b, "W250X32.7")
    M.carga_distribuida(j.proj.sap, "DEAD", 1, "Gravity", 4.0)
    j.editor.recarregar()
    ed = j.editor
    _duplo(ed.t_nos, 0)
    assert j.edicao_modelo_aberta() == "Nós" and j.pilha.currentWidget().widget() is ed.paineis["Nós"]
    ed.paineis["Nós"].campos["apoio"].setCurrentIndex(ed.paineis["Nós"].campos["apoio"].findData("Engaste"))
    ed.paineis["Nós"].ok.emit()                                                  # ✓
    assert j.proj.sap.restricoes[a] == M.APOIOS["Engaste"] and j.pilha.currentIndex() == 0
    assert j.desfazer() is not None and not any(j.proj.sap.restricoes.get(a, (False,)))   # Ctrl+Z desfaz
    _duplo(ed.t_cd, 0)                                                           # distribuída: painel de cargas
    assert j.cc_ativo() and j.cc_editando == ("dist", "DEAD", 0)
    j.cc_fechar()
    j.barra_por_coordenadas()                                                    # faixa › Membro por coordenadas
    assert j.edicao_modelo_aberta() == "Barras" and ed.e_p1[0].hasFocus() or j.edicao_modelo_aberta() == "Barras"
    j.editar_padroes()
    assert j.edicao_modelo_aberta() == "Cargas"
    j.esb.abrir_membro()                                                         # outro PropertyManager por cima
    assert j.edicao_modelo_aberta() is None


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_paineis_sem_texto_cortado(j, tema):  # noqa: F811
    """Painel da esquerda pedido estreito (340 px) nos dois temas: rótulos, botões e títulos dos grupos cabem e o
    painel não fica espremido (texto cortado, 15/dez)."""
    from PySide6.QtWidgets import QCheckBox, QGroupBox, QLabel, QPushButton
    from interface.editor_abas.edicao import ABAS_EDICAO
    m = j.proj.sap
    m.secoes["W250X32.7"] = M.secao_catalogo("W250X32.7", "A36")
    M.adicionar_barra(m, M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 6000, 0, 0), "W250X32.7")
    j.editor.recarregar()
    antes = j.tema
    j.definir_tema(tema)
    try:
        j.resize(1366, 768)
        j.show()
        j.resizeDocks([j._docks["Estudo"]], [340], Qt.Horizontal)
        itens = {"Nós": ("nos", [1]), "Barras": ("barras", [1]), "Seções": ("secao", "W250X32.7"),
                 "Materiais": ("material", next(iter(m.materiais))), "Cargas": ("padrao", "DEAD")}
        for aba in ABAS_EDICAO:
            p = j.editor.editar(aba, itens.get(aba))
            QtWidgets.QApplication.processEvents()
            assert j.edicao_modelo_aberta() == aba and p.isVisible()
            for w in p.findChildren(QLabel):
                if w.isVisible() and w.text() and not w.wordWrap():
                    assert w.width() >= w.sizeHint().width() - 1, (aba, w.text())
            for w in p.findChildren(QPushButton) + p.findChildren(QCheckBox):
                if w.isVisible() and w.text():
                    assert w.width() >= w.fontMetrics().horizontalAdvance(w.text()) + 8, (aba, w.text())
            for g in p.findChildren(QGroupBox):
                if g.isVisible():
                    assert g.width() >= g.fontMetrics().horizontalAdvance(g.title()) + 16, (aba, g.title())
            assert p.width() >= p.minimumSizeHint().width() - 1, aba               # nada espremido sob a rolagem
            assert p.minimumSizeHint().width() < 520, aba                         # como os outros PropertyManagers
    finally:
        j.definir_tema(antes)
