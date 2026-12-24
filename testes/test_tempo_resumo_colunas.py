"""Rodada 28 de tempo — o resumo de cada combinação da memória (relatorio_analise.resumo_rodada) lê os esforços em
colunas (nucleo/resumo_colunas) em vez de montar a tabela de 100 mil dicionários por combinação: mesmo maior |P|,
|V2|…, mesma barra crítica e mesmas linhas dela, número a número (galpão 1 913 barras × 30 combinações: tabela +
máximos 0,24 s → resumos inteiros 0,23 s)."""
import tempfile

import numpy as np
import pytest

from nucleo import relatorio_analise as R
from nucleo import resumo_colunas as RC
from nucleo import saida_sap as SS
from nucleo.projeto import Projeto
from testes.modelos_galpao import galpao


@pytest.fixture(scope="module")
def proj():
    p = Projeto.novo(tempfile.mkdtemp())
    p.sap = galpao(3, 8, n_combos=3, n_strength=1)
    p.atualizar()
    for c in p.combos:
        p.rodar(c, "1a", "interno")
    return p


def _tab(proj, rod):
    return SS.tabela_esforcos(proj.sap, proj.mapa(rod.combo), rod.passos[-1], rod.combo)


def _col(proj, rod):
    return RC.Colunas(proj.sap, proj.mapa(rod.combo), rod.passos[-1], rod.combo)


def test_maiores_e_linhas_da_barra_iguais_aos_da_tabela(proj):
    rod = proj.rodadas[(proj.combos[0], "1a")]
    tab, col = _tab(proj, rod), _col(proj, rod)
    assert len(col) == len(tab) and [col.linha(i) for i in (0, 7, len(tab) - 1)] == [tab[0], tab[7], tab[-1]]
    for k in SS.COLS:
        assert RC.maior_abs(col, k) == RC.maior_abs(tab, k) == max(tab, key=lambda d: abs(d[k]))
    for f in sorted(proj.sap.barras)[::5] + [10 ** 6]:
        assert RC.linhas_da_barra(col, f) == RC.linhas_da_barra(tab, f)


def test_empate_e_nan_como_o_max(proj):
    rod = proj.rodadas[(proj.combos[0], "1a")]
    col = _col(proj, rod)
    P = col.cols["P"]
    P[[3, 9]] = np.abs(P).max() * 2                     # empate: a 1ª
    assert RC.maior_abs(col, "P")["Station"] == col.x[3] and RC.maior_abs(col, "P")["Frame"] == col.frame[3]
    P[5] = np.nan
    tab = [col.linha(i) for i in range(len(col))]
    assert RC.maior_abs(col, "P") == max(tab, key=lambda d: abs(d["P"]))


def test_resumo_sem_montar_a_tabela(proj, monkeypatch):
    rods = [proj.rodadas[(c, "1a")] for c in proj.combos]
    for r in rods:
        r.__dict__.pop("_esforcos", None)
    monkeypatch.setattr(SS, "tabela_esforcos", lambda *a: pytest.fail("tabela de dicionários montada"))
    novo = [R.resumo_rodada(proj, r) for r in rods]
    monkeypatch.undo()
    for r in rods:                                       # o jeito de antes: a tabela em dicionários (guardada)
        proj.esforcos(r)
    antes = [R.resumo_rodada(proj, r) for r in rods]
    assert novo == antes and novo[0]["critica"] and len(novo[0]["esforcos"]) == 6
