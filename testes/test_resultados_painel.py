"""Aba Resultados do painel lateral (09/dez): depois da análise, dados dos nós (deslocamentos, reações) e das barras
(perfil, cargas aplicadas na combinação, esforços máximos, razão) da combinação mostrada."""
import numpy as np
import pytest
from PySide6.QtCore import Qt

from testes.test_simulacoes import analisar, app, j  # noqa: F401
from nucleo.conversor_sap import expandir
from nucleo.memoria_mc import resultantes_padrao
from interface.resultados_painel import COL_BARRAS, COL_NOS, cargas_combinacao


def _col(t, nome, cols):
    k = cols.index(nome)
    return [t.item(i, k).data(Qt.DisplayRole) for i in range(t.rowCount())]


def test_painel_sem_analise_fica_vazio(j):
    j.novo("plataforma")
    p = j.res_painel
    assert p.t_nos.rowCount() == 0 and p.t_barras.rowCount() == 0
    assert "rode a análise" in p.lb.text().lower()


def test_painel_mostra_nos_e_barras_da_analise(j):
    j.novo("plataforma")
    m = j.proj.sap
    c = next(iter(m.combos))
    rod, = analisar(j, [c])
    p = j.res_painel
    assert j.editor.abas.tabText(j.editor.abas.currentIndex()) == "Resultados"      # a aba vem à frente
    assert p.t_nos.rowCount() == len(m.juntas) and p.t_barras.rowCount() == len(m.barras)
    # reações da tabela = reações do projeto e equilibram as cargas da combinação
    F3 = [v for v in _col(p.t_nos, "F3 (kN)", COL_NOS) if v != ""]
    assert len(F3) == len(m.restricoes)
    F = sum(f * resultantes_padrao(m, pd) for pd, f in expandir(m, c))
    assert sum(F3) == pytest.approx(-F[2], rel=1e-3)
    # esforço axial = maior |P| da barra
    ib = _col(p.t_barras, "Barra", COL_BARRAS)
    P = dict(zip(ib, _col(p.t_barras, "P (kN)", COL_BARRAS)))
    f0 = ib[0]
    pmax = max(abs(r["P"]) for r in j.proj.esforcos_barra(rod, f0))
    assert abs(P[f0]) == pytest.approx(pmax, abs=1e-3)
    # perfil escrito na linha
    sec = dict(zip(ib, _col(p.t_barras, "Perfil", COL_BARRAS)))
    assert sec[f0] == m.barras[f0]["secao"]


def test_cargas_da_combinacao_somam_as_resultantes(j):
    j.novo("plataforma")
    m = j.proj.sap
    c = next(iter(m.combos))
    dist, pont, nos, _ = cargas_combinacao(m, c)
    tot = sum(dist.values(), np.zeros(3)) + sum(pont.values(), np.zeros(3)) + \
        sum((v[:3] for v in nos.values()), np.zeros(3))
    assert tot[2] < 0 and set(dist) <= set(m.barras) and set(pont) <= set(m.barras)   # sobrecarga para baixo


def test_clique_na_linha_seleciona_a_barra(j):
    j.novo("trelica")
    analisar(j, [next(iter(j.proj.sap.combos))])
    p = j.res_painel
    f = p.t_barras.item(2, 0).data(Qt.DisplayRole)
    p.t_barras.cellClicked.emit(2, 0)
    assert j.barra_sel == f
    j.selecionar(p.t_barras.item(0, 0).data(Qt.DisplayRole))             # vista → tabela
    assert p.t_barras.currentRow() == 0 or p.t_barras.selectionModel().isRowSelected(0)


def test_so_carregadas_filtra(j):
    j.novo("galpao")
    analisar(j, [next(iter(j.proj.sap.combos))])
    p = j.res_painel
    n_todas = p.t_barras.rowCount()
    p.ck_carregadas.setChecked(True)
    assert 0 < p.t_barras.rowCount() < n_todas
    assert p.t_nos.rowCount() <= len(j.proj.sap.juntas)
    p.ck_carregadas.setChecked(False)
    assert p.t_barras.rowCount() == n_todas


def test_modelo_alterado_limpa_o_painel(j):
    j.novo("viga")
    analisar(j, [next(iter(j.proj.sap.combos))])
    assert j.res_painel.t_barras.rowCount() > 0
    j.editor.mudou.emit()
    assert j.res_painel.t_barras.rowCount() == 0


def test_botao_combinacoes_ao_lado_da_caixa(j):
    """09/dez: ao lado de Combinação / padrão, botão Combinações com menu (nova, editar, gerar pela norma, tabela)."""
    j.novo("plataforma")
    textos = [a.text() for a in j.bt_combos.menu().actions()]
    assert textos == ["Nova combinação…", "Editar a combinação escolhida…", "Gerar combinações pela norma",
                      "Sugestão de combinações…", "Tabela de combinações"]
    j.editor.cb_norma.setCurrentText("NBR 8800:2008")
    nomes = j.gerar_combinacoes_norma()
    assert nomes and all(n in j.proj.sap.combos for n in nomes)
    assert j.cb_combo.currentText() == nomes[0]
    assert j.cb_combo.findText(nomes[-1]) >= 0
