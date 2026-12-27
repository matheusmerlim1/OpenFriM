"""Erros-29 (1): sobrescritas Fy, DCLimit e B1/B2 do dimensionamento de aço (OVERWRITES - STEEL DESIGN) × SAP2000 26.
Antes ficavam só no aviso "não aplicadas". Agora o Fy sobrescrito substitui o do material (AISC 360-16 e ASD 89);
DCLimit não muda nada no SAP2000 (razão e Status iguais — medido) e sai do aviso; B1/B2 continuam com aviso: o SAP2000
separa M = Mnt + Mlt numa conta própria (registrado abaixo). Valores do SAP2000 26 (sobrescritas pela OAPI) em
erros29_ow_sap.json."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

SAP = json.loads((Path(__file__).parent / "erros29_ow_sap.json").read_text(encoding="utf-8"))
NORMA = {"AISC 360-16": "AISC 360-16", "AISC-ASD89": "AISC ASD 1989"}


def _razoes(tmp_path, caso, fora=()):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros28 import modelo
    d = SAP[caso]
    m = modelo("portico")
    m.sobrescritas_aco = {d["codigo"]: {int(f): {k: v for k, v in ow.items() if k not in fora}
                                        for f, ow in d["ow"].items() if ow}}
    tmp_path.mkdir(parents=True, exist_ok=True)
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "p")
    res = pj.verificar_aisc("1a", motor="interno", norma=NORMA[d["codigo"]], metodo="ASD", combos=["C1"])
    return pj, {pj.sap.nome_barra(f): r for f, r in res.items()}


@pytest.mark.parametrize("caso", ["ow1_360", "ow1_asd89"])
def test_fy_e_dclimit_iguais_ao_sap(tmp_path, caso):
    """Pilar 1 e viga 5 com Fy 300 (ASD 89: viga 6 com Fy 200, razão 1,0557 "Overstressed"): razões iguais ao SAP2000;
    viga 6 com DCLimit 0,5 (360-16): razão 0,678954 e Status "No Messages" no SAP2000, como sem a sobrescrita."""
    _, res = _razoes(tmp_path, caso)
    for f, s in SAP[caso]["pmm"].items():
        if any(k.startswith("B") for k in SAP[caso]["ow"].get(f, {})):
            continue                                       # B1/B2: test_b1_b2_continua_no_aviso
        assert res[f]["razao"] == pytest.approx(s["TotalRatio"], abs=2e-5), f
    if caso == "ow1_360":
        assert SAP[caso]["pmm"]["6"]["Status"] == "No Messages" and SAP[caso]["pmm"]["6"]["DCLimit"] == 0.95
    else:
        assert SAP[caso]["pmm"]["6"]["Status"] == "Overstressed" and res["6"]["razao"] > 1


def test_fy_muda_a_razao(tmp_path):
    """Sem o Fy sobrescrito a razão do pilar 1 volta à do aço do material (0,290552 do SAP2000 sem sobrescrita)."""
    _, com = _razoes(tmp_path / "a", "ow1_360")
    _, sem = _razoes(tmp_path / "b", "ow1_360", fora=("Fy",))
    assert com["1"]["razao"] == pytest.approx(0.241521, abs=2e-6)
    assert sem["1"]["razao"] == pytest.approx(0.290552, abs=2e-6)


def test_b1_b2_continua_no_aviso(tmp_path):
    """B1/B2: o SAP2000 não multiplica o momento da análise (B1 1,3 baixou Mr; B2 1,4 deu 1,396·M e também mudou o
    P) — o programa não aplica e avisa; DCLimit não aparece mais no aviso."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sap.leitura import ler_sap
    from testes.bateria_sap_erros28 import modelo
    pm = SAP["ow1_360"]["pmm"]
    assert pm["3"]["MrMajorDsgn"] < pm["3"]["MrMajor"]                    # B1 = 1,3 e o Mr diminuiu
    assert pm["7"]["MrMajorDsgn"] / pm["7"]["MrMajor"] == pytest.approx(1.39626, abs=1e-5)
    assert pm["7"]["PrDsgn"] != pytest.approx(SAP["cap_360"]["pmm"]["7"]["Pr"])
    m = modelo("portico")
    m.sobrescritas_aco = {"AISC 360-16": {int(f): ow for f, ow in SAP["ow1_360"]["ow"].items() if ow}}
    av = " | ".join(ler_sap(escrever_s2k(m, tmp_path / "m.$2k")).avisos)
    assert "B1Major (1)" in av and "B2Minor (1)" in av and "DCLimit" not in av and "Fy (" not in av
