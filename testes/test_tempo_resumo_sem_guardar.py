"""Rodada 26 de tempo (RAM da memória): o resumo de cada combinação (relatorio_analise.resumo_rodada) pedia a tabela de
esforços com proj.esforcos — guardada na rodada e copiada linha a linha. Numa memória de 70 combinações do galpão de
2 000 barras ficavam ~600 MB presos até o fim. Agora só lê: usa a guardada (sem cópia) se houver, senão faz e solta.
Mesmo resumo."""
import tempfile

import pytest

from nucleo import relatorio_analise as R
from nucleo.projeto import Projeto
from testes.modelos_galpao import galpao


@pytest.fixture(scope="module")
def proj():
    p = Projeto.novo(tempfile.mkdtemp())
    p.sap = galpao(3, 8, n_combos=4, n_strength=1)
    p.atualizar()
    for c in p.combos:
        p.rodar(c, "1a", "interno")
    return p


def test_resumo_igual_e_tabela_nao_fica_presa(proj):
    rods = [proj.rodadas[(c, "1a")] for c in proj.combos]
    novo = [R.resumo_rodada(proj, r) for r in rods]
    assert not any("_esforcos" in r.__dict__ for r in rods)          # nada guardado
    for r in rods:
        proj.esforcos(r)                                              # o jeito de antes: guardada na rodada
    antes = [R.resumo_rodada(proj, r) for r in rods]                  # (agora lida da guardada, sem cópia)
    assert novo == antes and novo[0]["esforcos"] and novo[0]["critica"]
    assert all(len(proj.esforcos(r)) == len(r._esforcos[-1][2]) for r in rods)   # a guardada não mudou


def test_maior_abs_igual_ao_max():
    import numpy as np
    r = np.random.default_rng(3)
    v = list(r.normal(size=500)) + [3.5, -3.5, 3.5]                    # empate: a 1ª, como o max
    linhas = [{"P": x, "i": n} for n, x in enumerate(v)]
    assert R._maior_abs(linhas, "P") is max(linhas, key=lambda d: abs(d["P"]))
    linhas[7]["P"] = float("nan")
    assert R._maior_abs(linhas, "P") is max(linhas, key=lambda d: abs(d["P"]))
