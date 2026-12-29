"""Regressão (erros-47): nome só com número no .$2k (seção "1,5", padrão "12", seção "007", combinação "3") volta
como TEXTO. Antes o leitor convertia todo campo sem aspas que parecesse número: a seção "1,5" (com aspas na tabela de
seções, sem aspas na barra) fazia o arquivo salvo pelo programa não abrir mais ("seção '1.5' não existe"), "007"
voltava "7" e as chaves dos padrões misturavam float e texto ('DEAD', 12.0)."""
from pathlib import Path

import numpy as np

from testes.bateria_sap_modelos import FIXO, _base, _sec


def _modelo():
    from nucleo.conversor_sap import Padrao
    from nucleo.edicao import nos_barras as NB
    m = _base(0.0)
    for nm in ("1,5", "007", "12"):
        _sec(m, nm, "W200X35.9")
    a, b, c = (NB.adicionar_no(m, 0.0, 0.0, z) for z in (0.0, 3000.0, 6000.0))
    m.restricoes[a] = FIXO
    NB.adicionar_barra(m, a, b, "1,5")
    NB.adicionar_barra(m, b, c, "007")
    m.padroes["12"] = Padrao("12", 1.0)
    m.padroes["1,5"] = Padrao("1,5", 0.5)
    for p in ("12", "1,5"):
        m.casos[p] = {"tipo": "LinStatic", "cargas": [(p, 1.0)]}
    m.combos["3"] = {"tipo": "Linear Add", "aco": None, "casos": [("12", 1.0), ("1,5", 2.0)]}
    return m


def test_nomes_voltam_como_texto(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m = ler_sap(escrever_s2k(_modelo(), tmp_path / "x.$2k"))
    assert list(m.secoes) == ["1,5", "007", "12"]
    assert set(m.padroes) == {"DEAD", "12", "1,5"} and set(m.casos) >= {"12", "1,5"}
    assert list(m.combos) == ["3"] and m.combos["3"]["casos"] == [("12", 1.0), ("1,5", 2.0)]
    assert sorted(b["secao"] for b in m.barras.values()) == ["007", "1,5"]


def test_projeto_abre_e_roda(tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pj = Projeto.abrir(str(escrever_s2k(_modelo(), tmp_path / "x.$2k")), Path(tmp_path) / "of")
    r = pj.rodar("3", "1a", "interno")
    assert np.abs(np.asarray(r.final.esforcos)).max() > 0


def test_leitor_campos(tmp_path):
    """No leitor: nome sem aspas fica texto ("inf" também); número continua número; entre aspas, texto."""
    from nucleo.leitor_s2k import ler_tabelas
    arq = tmp_path / "t.$2k"
    arq.write_text('TABLE:  "X"\n   LoadPat=1,5   Material=inf   Frame=12   SelfWtMult=0,5   Name="7"\n'
                   'TABLE:  "Y"\n   Combo=007   CaseName="a b"   ScaleFactor=2\n', encoding="utf-8")
    T = ler_tabelas(arq)
    assert T["X"] == [{"LoadPat": "1,5", "Material": "inf", "Frame": 12.0, "SelfWtMult": 0.5, "Name": "7"}]
    assert T["Y"] == [{"Combo": "007", "CaseName": "a b", "ScaleFactor": 2.0}]
