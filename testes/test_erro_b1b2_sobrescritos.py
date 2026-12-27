"""Erros-31 (2): B1/B2 sobrescritos no dimensionamento AISC 360 do SAP2000 (OVERWRITES B1Major/B1Minor/B2Major/
B2Minor) eram só aviso — o programa verificava com os esforços da análise e a razão saía diferente da do SAP2000
(B2Major 1,4 em todas as barras de bateria_sap_erros31.membros_b: 0,592 contra 0,829 do SAP2000). Agora nucleo/
normas/b1b2: Mr = B1·Mnt + B2·Mlt e Pr = Pnt + max(B2Major, B2Minor)·Plt, nt = padrões Dead/Super Dead/Live/Reduce
Live/Roof Live/Snow, B1 só com compressão (medido no SAP2000 26: VARIANTES_B, valores em erros31_sap.json "b1b2").

Fica de fora (registrado): o padrão "Reduce Live" — o SAP2000 26 multiplica P e M dele por 1,07 no dimensionamento
(com ou sem sobrescrita; RLLF mostrado 1,0), o programa não; a barra 1 de TIPOS_B2 fica 6,5 % abaixo."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from testes.bateria_sap_erros31 import TIPOS_B2, VARIANTES_B, modelo_b

SAP = json.loads(Path(__file__).with_name("erros31_sap.json").read_text(encoding="utf-8"))["b1b2"]
NOMES = {29: "B1Major", 30: "B1Minor", 31: "B2Major", 32: "B2Minor"}


def _razoes(tmp_path, nome, analise="1a"):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    m, fs = modelo_b(nome)
    ow = VARIANTES_B[nome][0]
    if ow:
        m.sobrescritas_aco = {"AISC 360-16": {f: {NOMES[i]: v for i, v in ow} for f in fs}}
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "p")
    res = pj.verificar_aisc(analise, motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C1"])
    return {pj.sap.nome_barra(f): r for f, r in res.items()}


@pytest.mark.parametrize("nome", list(VARIANTES_B))
def test_razao_igual_ao_sap(tmp_path, nome):
    res = _razoes(tmp_path, nome)
    for f, s in SAP[nome].items():
        if VARIANTES_B[nome][1] is TIPOS_B2 and f == "1":
            assert res[f]["razao"] / s["TotalRatio"] == pytest.approx(1 / 1.07, abs=2e-3)   # Reduce Live: pendente
            continue
        assert res[f]["razao"] == pytest.approx(s["TotalRatio"], rel=2e-5), (nome, f)


def test_b1_so_com_compressao_e_por_tipo():
    """Regras medidas: B1 = 1 na viga sem compressão; Pattern Live / Notional / Quake são lt; Snow / Roof Live, nt."""
    from nucleo.normas.b1b2 import NT
    assert SAP["b_tipos"]["3"]["B1Major"] == 1.0 and SAP["b_tipos2"]["3"]["B1Major"] == 1.3
    assert SAP["b_tracao"]["3"]["B1Major"] == 1.0
    assert {"snow", "roof live", "reduce live", "super dead"} <= set(NT)
    assert not {"pattern live", "notional", "quake", "wind", "other"} & set(NT)


def test_segunda_ordem_avisa(tmp_path):
    """Na 2ª ordem a parcela nt não sai por superposição: razão da análise e aviso no resultado."""
    from nucleo.normas.b1b2 import AVISO
    res = _razoes(tmp_path, "b_b2", "2a")
    assert all(AVISO in (r.get("aviso") or "") for r in res.values())
