"""Erros-43: combinação que soma caso NÃO LINEAR com outros casos × SAP2000 26 (testes/bateria_sap_erros43, valores
em erros43_sap.json). O SAP2000 soma os resultados de cada caso, cada um analisado por si; antes a combinação rodava
numa análise só com as cargas somadas: até 37 % nas reações e 32 % nos deslocamentos (limites de compressão,
CW = 0,8 × NL + WC − 0,5 × LVC), 21 % nos esforços com P-Δ e, com limite + P-Δ e fator 1,5, resultado sem sentido
(o P-Δ de 1,5 × as cargas contra 1,5 × o P-Δ das cargas)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from testes.bateria_sap_erros43 import COMBOS, resultados_of

SAP = json.loads((Path(__file__).with_name("erros43_sap.json")).read_text(encoding="utf-8"))


def _pior(of: dict, sap: dict, grandeza: str, combo: str, comp=slice(None)) -> float:
    chaves = [k for k in sap[grandeza] if k.startswith(combo + "|") and k in of[grandeza]]
    a = np.array([np.ravel(of[grandeza][k])[comp] for k in chaves])
    b = np.array([np.ravel(sap[grandeza][k])[comp] for k in chaves])
    return float((np.abs(a - b) / np.maximum(np.abs(b).max(axis=0), 1e-9)).max())


@pytest.mark.parametrize("var", ["lim", "limpd", "pdt"])
def test_soma_dos_casos_igual_ao_sap(var, tmp_path):
    of, sap = resultados_of(var, tmp_path), SAP[var]
    for c in COMBOS:
        assert _pior(of, sap, "reacoes", c) < 1e-3, c
        assert _pior(of, sap, "pontas", c) < 2e-3, c
        assert _pior(of, sap, "desloc", c, slice(0, 3)) < 1e-3, c
    for c in COMBOS[1:]:
        assert any("resultados de cada caso somados" in a for a in of["log"][c]), c
    assert not any("somados" in a for a in of["log"]["C1"])


def test_pdelta_sem_limite(tmp_path):
    """P-Δ sem limite com a tolerância PADRÃO do SAP2000 (1e-4): reações e deslocamentos iguais; nos esforços fica o
    resíduo do caso NL sozinho (C1: momentos pequenos dos pilares, ~7 % da escala de 1,4 kN·m, entre a 1ª e a 2ª
    ordem) — é a convergência do SAP2000: com 1e-8 ("pdt") dá 0,00 %. Antes CW chegava a 21 %."""
    of, sap = resultados_of("pd", tmp_path), SAP["pd"]
    c1 = _pior(of, sap, "pontas", "C1")
    for c in COMBOS:
        assert _pior(of, sap, "reacoes", c) < 1e-3, c
        assert _pior(of, sap, "desloc", c, slice(0, 3)) < 1e-3, c
        assert _pior(of, sap, "pontas", c) <= c1 + 1e-3, c


def test_so_lineares_sem_mudanca():
    """Combinação sem caso não linear (ou só 1 × o não linear) não passa pela soma."""
    from nucleo.sap.superposicao_casos import precisa
    from testes.bateria_sap_erros43 import modelo
    m = modelo("limpd")
    m.combos["L"] = {"tipo": "Linear Add", "aco": None, "casos": [("LVC", 1.5), ("WC", 1.0)]}
    assert not precisa(m, "L", "2a") and not precisa(m, "C1", "2a")
    assert precisa(m, "CF", "2a") and precisa(m, "CF", "1a") and not precisa(m, "CF", "flamb")
    m = modelo("pd")
    assert precisa(m, "CF", "2a") and not precisa(m, "CF", "1a")      # sem limite, 1ª ordem: tudo linear
