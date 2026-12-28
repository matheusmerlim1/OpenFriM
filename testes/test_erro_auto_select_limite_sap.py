"""Erros-39: o limite de razão do Auto Select vem da coluna SRatioLimit de PREFERENCES - STEEL DESIGN - AISC 360-16
(medido no SAP2000 26: GetPreference item 25 = 0,95 e a tabela grava "SRatioLimit"; bateria_sap_erros39
"auto_lim_<x>": o auto_med4 do erros-38 com SetPreference(25, x)). Com 0,95 / 0,6 / 0,3 o SAP2000 escolhe V / Q / P;
o programa, lendo o limite do .$2k, escolhe as mesmas com a mesma razão (e grava a coluna de volta)."""
import json
import tempfile
from pathlib import Path

import pytest

SAP = json.loads(Path(__file__).with_name("erros39_sap.json").read_text(encoding="utf-8"))
SAP38 = json.loads(Path(__file__).with_name("erros38_sap.json").read_text(encoding="utf-8"))
RESUMO = "STEEL DESIGN 1 - SUMMARY DATA - AISC 360-16"
PREF = "PREFERENCES - STEEL DESIGN - AISC 360-16"


def _s2k(t, nome):
    from testes.bateria_sap_erros37 import _trocar_tabelas
    from testes.bateria_sap_erros38 import auto_s2k
    return _trocar_tabelas(auto_s2k(t, "auto_med4", SAP38["auto_med4"]), {PREF: SAP[nome]["pref"]["tab"]})


@pytest.mark.parametrize("nome", ["auto_lim_0.95", "auto_lim_0.6", "auto_lim_0.3"])
def test_limite_das_preferencias_como_o_sap(nome):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.leitor_s2k import ler_tabelas
    from nucleo.normas.auto_select import limite
    from nucleo.projeto import Projeto
    lim = float(nome.split("_")[2])
    assert SAP[nome]["pref"]["get"]["25"][1] == pytest.approx(lim)
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(str(_s2k(t, nome)), Path(t) / "of")
        assert limite(pj.sap) == pytest.approx(lim)
        res = pj.verificar_aisc("1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C1"])
        T = ler_tabelas(escrever_s2k(pj.sap, Path(t) / "g.$2k", limpo=True))
    s, r = SAP[nome]["aco"][RESUMO][0], res[1]
    assert r["secao"] == s["DesignSect"] and abs(r["razao"] - s["Ratio"]) < 2e-6, (r, s)
    assert float(T[PREF][0]["SRatioLimit"]) == pytest.approx(lim)
