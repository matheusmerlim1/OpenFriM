"""Regressão (24/dez): exportar_excel com duas tabelas de nome longo com o mesmo começo e "/" (ex.: "Concrete Design
1/2 - …") — a 2ª aba ("~2") cortava o nome original, com "/", e o openpyxl recusava (ValueError); ":", "?", "*",
"[", "]" e "\\" nem eram trocados."""
from openpyxl import load_workbook

from nucleo import tabelas_sap as TS


def test_nomes_de_aba_validos_e_unicos(tmp_path):
    nome = "Concrete Design 1/2 - Beam Summary Data - ACI 318-19"
    tabs = [(nome, ["a"], [[1]]), (nome + " b", ["a"], [[2]]), ("Tab: x? [1] *\\", ["a"], [[3]])]
    wb = load_workbook(TS.exportar_excel(tabs, tmp_path / "x.xlsx"))
    abas = wb.sheetnames
    assert len(abas) == 3 and len(set(abas)) == 3
    assert all(not set(a) & set("[]:*?/\\") and len(a) <= 31 for a in abas)
    assert [wb[a]["A3"].value for a in abas] == [1, 2, 3]
