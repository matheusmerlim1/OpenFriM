"""Erros-43: massa da aceleração concentrada também no nó do CRUZAMENTO das barras com AtFrames × SAP2000 26
(testes/bateria_sap_erros43_acel, valores em erros43_acel_sap.json). Antes a massa ia só aos nós da malha sem o
cruzamento (o SAP2000 divide a barra lá e depois em trechos de 500 mm): 1,9 % nos esforços e 1,2 % nos
deslocamentos; agora como sem AtFrames (resíduo de arredondamento do SAP2000 nos deslocamentos pequenos)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from testes.bateria_sap_erros43_acel import COMBOS, resultados_of

SAP = json.loads((Path(__file__).with_name("erros43_acel_sap.json")).read_text(encoding="utf-8"))


def _pior(of: dict, sap: dict, grandeza: str, combo: str, comp=slice(None)) -> float:
    chaves = [k for k in sap[grandeza] if k.startswith(combo + "|") and k in of[grandeza]]
    a = np.array([np.ravel(of[grandeza][k])[comp] for k in chaves])
    b = np.array([np.ravel(sap[grandeza][k])[comp] for k in chaves])
    return float((np.abs(a - b) / np.maximum(np.abs(b).max(axis=0), 1e-9)).max())


@pytest.mark.parametrize("var", ["x0", "x2"])
def test_aceleracao_com_cruzamentos(var, tmp_path):
    of, sap = resultados_of(var, tmp_path), SAP[var]
    for c in COMBOS:
        assert _pior(of, sap, "reacoes", c) < 1e-3, c
        assert _pior(of, sap, "pontas", c) < 1e-2, c
        assert _pior(of, sap, "desloc", c, slice(0, 3)) < 1e-2, c
    if var == "x2":
        for c in COMBOS:
            assert _pior(of, sap, "pontas", c) < 4e-3, c
            assert _pior(of, sap, "desloc", c, slice(0, 3)) < 4e-3, c
