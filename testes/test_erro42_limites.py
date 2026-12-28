"""Erros-42: limites de tração/compressão de barra (FRAME TENSION AND COMPRESSION LIMITS) de um .$2k de terceiros
× SAP2000 26 (testes/bateria_sap_erros42, valores em erros42_sap.json). Antes o limite só era avisado e as diagonais
só de tração trabalhavam comprimidas: 50 a 66 % de diferença nas reações, deslocamentos e esforços da combinação do
caso não linear."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from testes.bateria_sap_erros42 import resultados_of, s2k

SAP = json.loads((Path(__file__).with_name("erros42_sap.json")).read_text(encoding="utf-8"))


def _pior(of: dict, sap: dict, grandeza: str, combo: str, comp=slice(None)) -> float:
    chaves = [k for k in sap[grandeza] if k.startswith(combo + "|") and k in of[grandeza]]
    a = np.array([np.ravel(of[grandeza][k])[comp] for k in chaves])
    b = np.array([np.ravel(sap[grandeza][k])[comp] for k in chaves])
    return float((np.abs(a - b) / np.maximum(np.abs(b).max(axis=0), 1e-9)).max())


@pytest.mark.parametrize("var", ["nl0", "nl0r", "cl", "tl", "pd", "lin"])
def test_combinacao_do_caso_nao_linear_igual_ao_sap(var, tmp_path):
    of, sap = resultados_of(var, tmp_path), SAP[var]
    assert _pior(of, sap, "reacoes", "C1") < 1e-3
    assert _pior(of, sap, "pontas", "C1") < 2e-3
    assert _pior(of, sap, "desloc", "C1", slice(0, 3)) < 1e-3       # giros: o SAP2000 grava 3 algarismos
    if var != "lin":
        assert any("Limites de tração/compressão" in a for a in of["log"]["C1"])
        assert any("soma os resultados de cada caso" in a for a in of["log"]["CB"])
        assert not any("soma os resultados" in a for a in of["log"]["C1"])


def test_lin_sem_iteracao(tmp_path):
    of = resultados_of("lin", tmp_path)
    assert not any("Limites" in a for c in of["log"] for a in of["log"][c])


def test_leitura_e_gravacao(tmp_path):
    """Compressão gravada NEGATIVA, como o SAP2000 (a positiva abre janela modal na importação); a leitura guarda o
    módulo (N) e não avisa mais."""
    from nucleo.sap.leitura import ler_sap
    p = s2k("cl", tmp_path)
    txt = p.read_text(encoding="utf-8")
    assert "Compression=-15000" in txt
    m = ler_sap(p)
    lim = [b["limite"] for b in m.barras.values() if b.get("limite")]
    assert len(lim) == 16 and all(x == (None, 15000.0) for x in lim)
    assert not any("dois sentidos" in a for a in m.avisos)


def test_aviso_malha_nos_cruzamentos(tmp_path):
    """AtFrames = Yes na FRAME AUTO MESH ASSIGNMENTS era ignorada sem aviso (o SAP2000 liga as barras que se cruzam)."""
    from nucleo.sap.leitura import ler_sap
    p = s2k("nl0", tmp_path)
    assert not any("AtFrames" in a for a in ler_sap(p).avisos)
    p.write_text(p.read_text(encoding="utf-8").replace("AtFrames=No", "AtFrames=Yes"), encoding="utf-8")
    assert any("AtFrames) ignorada em 32 barra(s)" in a for a in ler_sap(p).avisos)
