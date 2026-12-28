"""Erros-38: lista de seleção automática (Auto Select) do SAP2000. Antes um .$2k com lista abria sem aviso e a análise
caía (KeyError 'Area' em nucleo/sap/mastan: a "seção" AUTO não tem propriedades). Agora (nucleo/sap/auto_select +
nucleo/normas/auto_select) a análise usa a AnalSect e a verificação escolhe, como o SAP2000 26, a seção mais leve
da lista com razão ≤ 0,95 ou, se nenhuma passa, a mais pesada (bateria_sap_erros38 "auto_*": V, Q, P escolhidas
como no SAP2000, também com a lista invertida). Junto: o I fora da biblioteca do SAP2000 (soldado) vai pelo
G2.1(b), Ω = 1,67, no cortante (auto_curta: razão 1,813 → 2,018 = SAP2000)."""
import json
import tempfile
from pathlib import Path

import pytest

SAP = json.loads(Path(__file__).with_name("erros38_sap.json").read_text(encoding="utf-8"))
RESUMO = "STEEL DESIGN 1 - SUMMARY DATA - AISC 360-16"
CASOS = ["auto_ini", "auto_med", "auto_med7", "auto_med4", "auto_curta", "auto_curta_r", "auto_med4_r"]


def _projeto(t, nome):
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros38 import auto_s2k
    return Projeto.abrir(str(auto_s2k(t, nome, SAP[nome])), Path(t) / "of")


@pytest.mark.parametrize("nome", CASOS)
def test_escolhe_como_o_sap(nome):
    with tempfile.TemporaryDirectory() as t:
        pj = _projeto(t, nome)
        assert pj.sap.barras[1]["auto"] == "AUTO" and "AUTO" not in pj.sap.secoes
        assert pj.sap.barras[1]["secao"] == SAP[nome]["tabelas"]["FRAME SECTION ASSIGNMENTS"][0]["AnalSect"]
        res = pj.verificar_aisc("1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C1"])
    s, r = SAP[nome]["aco"][RESUMO][0], res[1]
    assert r["secao"] == s["DesignSect"] and abs(r["razao"] - s["Ratio"]) < 2e-6, (r, s)
    assert r["auto"] == "AUTO" and r["secao_analise"] == pj.sap.barras[1]["secao"]


def test_grava_e_rele():
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sap.leitura import ler_sap
    with tempfile.TemporaryDirectory() as t:
        m = _projeto(t, "auto_med").sap
        txt = escrever_s2k(m, Path(t) / "g.$2k", limpo=True).read_text(encoding="utf-8")
        m2 = ler_sap(Path(t) / "g.$2k")
    assert "Shape=\"Auto Select\"" in txt and "AutoSelect=AUTO" in txt
    assert m2.listas_auto == {"AUTO": ["V", "Q", "P"]} and m2.barras[1]["auto"] == "AUTO"


def test_detalhes_com_a_escolhida():
    from nucleo import detalhes_barra as DB
    with tempfile.TemporaryDirectory() as t:
        pj = _projeto(t, "auto_med4")
        res = pj.verificar_aisc("1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C1"])
        out = DB.detalhes(pj, 1, res)
    assert res[1]["secao"] == "V" and abs(out["norma"]["combos"][0]["razao"] - res[1]["razao"]) < 1e-9
