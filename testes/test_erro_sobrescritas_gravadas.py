"""Erros-29 (0): tabela OVERWRITES - STEEL DESIGN gravada PELO PROGRAMA — nunca tinha sido aberta no SAP2000 (o validar
do runner a aceitava desde o erros-28). Teste controlado (testes/bateria_sap_erros29: 1 sobrescrita, vigia de abertura
de 15 s): as quatro tabelas abriram limpas, mas a da 360-22, ASD 89 e API SE PERDIAM (GetOverwrite devolvia erro e a
tabela vinha vazia) — o .$2k gravava sempre SteelCode="AISC 360-16" e o SAP2000 só lê as sobrescritas do código
corrente. Agora o código lido do arquivo volta para o .$2k (sem ele, o das sobrescritas): XLMajor 0,7 relido nas quatro
e razões iguais às do programa. Valores do SAP2000 26 em erros29_sap.json."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from testes import bateria_sap_erros29 as B

SAP = json.loads((Path(__file__).parent / "erros29_sap.json").read_text(encoding="utf-8"))
NORMA = {"AISC 360-16": "AISC 360-16", "AISC 360-22": "AISC 360-22", "AISC-ASD89": "AISC ASD 1989",
         "API RP2A-WSD2014": "API RP 2A-WSD"}


@pytest.mark.parametrize("caso", sorted(B.CONTROLE))
def test_sap_releu_a_sobrescrita(caso):
    """O SAP2000 releu o XLMajor 0,7 gravado pelo programa (GetOverwrite = 0, valor 0,7) nos quatro códigos."""
    (ret, valor, _), = SAP[caso]["GET"].values()
    assert ret == 0 and valor == pytest.approx(0.7)
    assert SAP[caso]["linha1"] == {"Frame": 1.0, "XLMajor": 0.7}


@pytest.mark.parametrize("caso", sorted(B.CONTROLE))
def test_razoes_iguais_ao_sap(tmp_path, caso):
    """Razões do programa × SAP2000 com a sobrescrita vinda do arquivo. Viga 5 na 360-22: −0,018 % (0,437643 ×
    0,437564), igual SEM a sobrescrita — divergência da 360-22 nessa viga, não da tabela."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    cod = B.CONTROLE[caso]
    f, campo, _ = B.UMA_360 if cod.startswith("AISC 360") else B.UMA_ASD
    pj = Projeto.abrir(escrever_s2k(B.modelo_com(cod, {f: {campo: 0.7}}), tmp_path / "m.$2k"), tmp_path / "p")
    res = pj.verificar_aisc("1a", motor="interno", norma=NORMA[cod], metodo="ASD", combos=["C1"])
    r = {pj.sap.nome_barra(b): v["razao"] for b, v in res.items()}
    for b, s in SAP[caso]["razoes"].items():
        tol = 1e-4 if (caso, b) == ("controle_360_22", "5") else 6e-6
        assert r[b] == pytest.approx(s, abs=tol), b


def test_steelcode_do_arquivo(tmp_path):
    """O .$2k grava o código das sobrescritas e a releitura o guarda (ida e volta sem perder a tabela)."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.leitor_s2k import ler_tabelas
    from nucleo.normas.sobrescritas import codigo_s2k
    from nucleo.sap.leitura import ler_sap
    m = B.modelo_com("AISC-ASD89", {1: {"XLMajor": 0.7}})
    assert codigo_s2k(m) == "AISC-ASD89"
    p = escrever_s2k(m, tmp_path / "m.$2k")
    assert ler_tabelas(p)["PROGRAM CONTROL"][0]["SteelCode"] == "AISC-ASD89"
    m2 = ler_sap(p)
    assert m2.codigo_aco_sap == "AISC-ASD89" and codigo_s2k(m2) == "AISC-ASD89"
    m2.sobrescritas_aco = {}
    assert codigo_s2k(m2) == "AISC-ASD89"                  # código do arquivo fica mesmo sem sobrescrita
    m3 = B.modelo_com("AISC 360-16", {})
    m3.sobrescritas_aco = {}
    assert codigo_s2k(m3) == "AISC 360-16"                 # modelo novo sem nada: como antes


def test_validador_recusa_nao_testada(tmp_path, monkeypatch):
    """Tabela na lista NAO_TESTADAS é recusada, salvo com liberar=(prefixo,); as OVERWRITES saíram da lista."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes import sap_rodar_norma as R
    p = escrever_s2k(B.modelo_com("AISC 360-16", {1: {"XLMajor": 0.7}}), tmp_path / "m.$2k", limpo=True)
    assert R.validar(p)["erros"] == []
    monkeypatch.setattr(R, "NAO_TESTADAS", ("OVERWRITES - STEEL DESIGN - ",))
    assert any("ainda não testada" in e for e in R.validar(p)["erros"])
    assert R.validar(p, ("OVERWRITES - STEEL DESIGN - ",))["erros"] == []
