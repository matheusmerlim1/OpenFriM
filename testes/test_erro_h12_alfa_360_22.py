"""Erros-30 (2): viga 5 do pórtico r24 na AISC 360-22 × SAP2000 26 — 0,437643 × 0,437564 (+0,018 %), também sem
sobrescrita (o erros-29 registrou). Causa: a viga está TRACIONADA e governa a FLT com o fator da H1.2,
Cb·√(1 + α·Pr/Pey): o programa usava α = 1,5 (ASD) nas duas edições — o SAP2000 26 usa 1,5 na 360-16 (medido no
24/dez, valor da edição 2005) mas 1,6 na 360-22 (o da norma). Com α = 1,6: 0,437564 igual; Mcx 27,451 → 27,463 kN·m.
As demais barras da bateria erros-11 na 360-22 não mudam (a H1.2 só pesa onde a FLT governa com tração)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

SAP = json.loads((Path(__file__).parent / "erros29_sap.json").read_text(encoding="utf-8"))


def _razoes(tmp_path, norma):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros28 import modelo
    pj = Projeto.abrir(escrever_s2k(modelo("portico"), tmp_path / "m.$2k"), tmp_path / "p")
    res = pj.verificar_aisc("1a", motor="interno", norma=norma, metodo="ASD", combos=["C1"])
    return {pj.sap.nome_barra(f): r for f, r in res.items()}


@pytest.mark.parametrize("norma,caso", [("AISC 360-22", "controle_360_22"), ("AISC 360-16", "controle_360")])
def test_viga_tracionada_igual_ao_sap(tmp_path, norma, caso):
    r = _razoes(tmp_path, norma)
    assert float(r["5"]["detalhes"]["Pr"]) > 0                     # tração: H1.2
    for b, s in SAP[caso]["razoes"].items():
        if b == "1":
            continue                                               # barra 1 do controle com XLMajor 0,7
        assert float(r[b]["razao"]) == pytest.approx(s, abs=2e-6), b


def test_alfa_por_edicao():
    from nucleo.normas.aisc_h1 import ALFA, ALFA_22
    assert ALFA["ASD"] == 1.5 and ALFA_22["ASD"] == 1.6 and ALFA["LRFD"] == ALFA_22["LRFD"] == 1.0
