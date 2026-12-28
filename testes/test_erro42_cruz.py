"""Erros-42: malha automática nos cruzamentos de barras (AtFrames) × SAP2000 26 (testes/bateria_sap_erros42_cruz,
valores em erros42_cruz_sap.json). Antes ignorada: diagonais em X com AtFrames ficavam soltas no cruzamento — 400 %
nos deslocamentos e 568 % nos esforços."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from testes.bateria_sap_erros42_cruz import VARIANTES, resultados_of, s2k

SAP = json.loads((Path(__file__).with_name("erros42_cruz_sap.json")).read_text(encoding="utf-8"))


def _pior(of: dict, sap: dict, comp=slice(None)) -> float:
    ch = [k for k in sap if k in of]
    a = np.array([np.ravel(of[k])[comp] for k in ch])
    b = np.array([np.ravel(sap[k])[comp] for k in ch])
    return float((np.abs(a - b) / np.maximum(np.abs(b).max(axis=0), 1e-9)).max())


@pytest.mark.parametrize("var", VARIANTES)
def test_cruzamentos_iguais_ao_sap(var, tmp_path):
    of, sap = resultados_of(var, tmp_path), SAP[var]
    assert _pior(of["reacoes"], sap["reacoes"]) < 1e-3
    assert _pior(of["pontas"], sap["pontas"]) < 1e-3
    assert _pior(of["desloc"], sap["desloc"], slice(0, 3)) < 1e-3          # giros: 3 algarismos no SAP2000
    assert not any("AtFrames" in a for a in of["avisos"])


def test_gravado_e_lido(tmp_path):
    from nucleo.sap.leitura import ler_sap
    from nucleo.sap.cruzamentos import cruzamentos
    p = s2k("c1", tmp_path)
    assert p.read_text(encoding="utf-8").count("AtFrames=Yes") == 8
    m = ler_sap(p)
    assert sum(1 for b in m.barras.values() if b.get("malha_cruz")) == 8
    assert cruzamentos(m) == {}                     # uma diagonal de cada X: nada se liga (como no SAP2000)
    m2 = ler_sap(s2k("c2", tmp_path))
    cz = cruzamentos(m2)
    assert len(cz) == 16 and all(len(v) == 1 for v in cz.values())
