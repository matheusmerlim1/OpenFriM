"""Erros-29 (2): Cb da ASD 89 / API RP 2A com a sobrescrita XLMinor < 1 × SAP2000 26. O programa calculava o Cb da
F1.3 pelas pontas da barra inteira (pilar 1: 2,074); o SAP2000 26 usa o trecho XLMinor·L CENTRADO no meio da barra na
ASD 89 (1,790) — a mesma regra do XLLTB da AISC 360 (erros-28) — e Cb = 1,0 na API RP 2A. Agora igual (lote e
verificação barra a barra). Valores do SAP2000 26 (XL pela OAPI, bateria_sap_erros29 xl_*) em erros29_xl_sap.json."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from testes import bateria_sap_erros29 as B

SAP = json.loads((Path(__file__).parent / "erros29_xl_sap.json").read_text(encoding="utf-8"))
CASOS = [("xl_asd89", "AISC ASD 1989", "AISC-ASD89"), ("xl_api", "API RP 2A-WSD", "API RP2A-WSD2014")]
CAMPO = {17: "XLMajor", 18: "XLMinor"}


def _res(tmp_path, norma, cod, sem_lote=False, monkeypatch=None):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.normas import NORMAS
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros28 import modelo
    if sem_lote:
        monkeypatch.setitem(NORMAS, norma, {k: v for k, v in NORMAS[norma].items() if k != "lote"})
    m = modelo("portico")
    por: dict = {}
    for f, it, v in B.OW_XL_ASD:
        por.setdefault(f, {})[CAMPO[it]] = v
    m.sobrescritas_aco = {cod: por}
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "p")
    res = pj.verificar_aisc("1a", motor="interno", norma=norma, metodo="ASD", combos=["C1"])
    return {pj.sap.nome_barra(f): r for f, r in res.items()}


@pytest.mark.parametrize("caso,norma,cod", CASOS)
@pytest.mark.parametrize("sem_lote", [False, True])
def test_cb_e_razao_iguais_ao_sap(tmp_path, monkeypatch, caso, norma, cod, sem_lote):
    res = _res(tmp_path, norma, cod, sem_lote, monkeypatch)
    for f, s in SAP[caso].items():
        d = res[f]["detalhes"]
        assert d["Cb"] == pytest.approx(s["Cb"], abs=2e-6), f
        assert d["Fbx"] == pytest.approx(s["FbMajor"], abs=1e-3), f
        assert res[f]["razao"] == pytest.approx(s["TotalRatio"], abs=2e-5), f


def test_pilar_1_cb_do_trecho():
    """Pilar 1 (M3 linear 8,02 → −2,29 kN·m, L = 3,5 m): trecho 0,6·L centrado → 1,790402 (sem: 2,074044); API: 1,0."""
    from nucleo.normas.sobrescritas import cb_asd_trecho
    xs, ms = [0.0, 3500.0], [8.0245e6, -2.2898e6]
    assert SAP["xl_asd89"]["1"]["Cb"] == pytest.approx(1.790402)
    assert cb_asd_trecho(xs, ms, 3500.0, 0.6) == pytest.approx(1.7904, abs=2e-4)
    assert cb_asd_trecho(xs, ms, 3500.0, 0.6, api=True) == 1.0
