"""Casca-4: relatório de uma análise em CASCAS. As barras viram cascas e a rodada não tem tensão por elemento de
barra: o resumo ficava sem "Tensões" e sem a barra crítica (Word/SMath/PowerPoint sem o passo da conta). Agora a
tensão normal sai dos esforços integrados (|P|/A + |M3|/S33 + |M2|/S22), a mesma conta da barra crítica.
Medido no modelo de 28 tubos: barras 75,45 MPa (barra 2321) × cascas 75,49 MPa (barra 16, a simétrica)."""
from types import SimpleNamespace

import pytest

from nucleo import relatorio_analise as R
from nucleo.resumo_colunas import Colunas


def _proj():
    secoes = {"T": {"Area": 100.0, "S33": 1000.0, "S22": 500.0}, "U": {"Area": 200.0, "S33": 4000.0, "S22": 0}}
    barras = {"1": {"secao": "T"}, "2": {"secao": "U"}}
    return SimpleNamespace(sap=SimpleNamespace(secoes=secoes, barras=barras))


LINHAS = [{"Frame": "1", "Station": 0.0, "P": -2.0, "M2": 0.1, "M3": 0.5},      # 20 + 200 + 500/... MPa
          {"Frame": "1", "Station": 900.0, "P": 1.0, "M2": 0.0, "M3": -0.2},
          {"Frame": "2", "Station": 0.0, "P": 10.0, "M2": 9.0, "M3": 1.0},       # S22 = 0: M2 não entra
          {"Frame": "9", "Station": 0.0, "P": 99.0, "M2": 0.0, "M3": 0.0}]       # barra fora do modelo: ignora


def test_normal_pelos_esforcos_igual_a_conta_da_barra_critica():
    t = R._normal_por_esforcos(_proj(), LINHAS)
    esperado1 = 2.0e3 / 100 + 0.5e6 / 1000 + 0.1e6 / 500                    # 720 MPa
    esperado2 = 10.0e3 / 200 + 1.0e6 / 4000                                   # 300 MPa
    assert t["normal"]["barra"] == "1"
    assert t["normal"]["valor"] == pytest.approx(max(esperado1, esperado2))


def test_tabela_em_colunas_da_o_mesmo():
    c = Colunas.__new__(Colunas)
    c.frame = [r["Frame"] for r in LINHAS]
    c.x = [r["Station"] for r in LINHAS]
    c.caso = "C1"
    import numpy as np
    c.cols = {k: np.array([r.get(k, 0.0) for r in LINHAS]) for k in ("P", "V2", "V3", "T", "M2", "M3")}
    assert R._normal_por_esforcos(_proj(), c) == R._normal_por_esforcos(_proj(), LINHAS)


def test_sem_linhas_validas_fica_vazio():
    assert R._normal_por_esforcos(_proj(), [LINHAS[3]]) == {}
