"""Erros-29 (3): Pc com a torção (E4) governando na AISC 360 — o programa dava −0,04 % (543,36 × 543,56 kN do SAP2000,
"Lz = 0,9983·L"). Medido no SAP2000 26 (XLMajor = XLMinor = 0,3 e KLTB 0,6/1,0/1,5/2,0 nos quatro pilares do pórtico,
mesma seção W200X35.9): o termo π²E·Cw/Lz² bate (1,000015) e o G·J sai 0,387 % maior — J da GetSectProps igual ao do
programa e G = 11 200 ksi (77 221 MPa) fixo, também com E 210 000 (não E/(2(1 + ν)) = 76 923 / 80 769). Agora a
cap. E da 360-16/22 usa G_AISC. Valores do SAP2000 26 em erros29_e4_sap.json."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

SAP = json.loads((Path(__file__).parent / "erros29_e4_sap.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("caso,E", [("e4_360", 200000.0), ("e4_360_e210", 210000.0)])
def test_pc_e4_igual_ao_sap(tmp_path, caso, E):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes import bateria_sap_erros29 as B
    from testes.bateria_sap_erros28 import modelo
    m = modelo("portico")
    for mat in m.materiais.values():
        mat["E"] = E
    campo = {18: "XLMajor", 19: "XLMinor", 25: "KLTB"}
    por: dict = {}
    for f, it, v in B.OW_E4:
        por.setdefault(f, {})[campo[it]] = v
    m.sobrescritas_aco = {"AISC 360-16": por}
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "p")
    res = {pj.sap.nome_barra(f): r for f, r in pj.verificar_aisc("1a", motor="interno", combos=["C1"]).items()}
    for f, (_, pc) in SAP[caso]["pc"].items():
        d = res[f]["detalhes"]
        assert d["compressao"]["modo"] == "E4 (torção)", f
        assert abs(d["Pc"]) == pytest.approx(pc, rel=2e-6), f


def test_g_da_aisc():
    """G_AISC = 11 200 ksi; o J do programa é o da GetSectProps do SAP2000 (a diferença era só o G)."""
    from nucleo.normas.aisc360_16 import G_AISC
    assert G_AISC == pytest.approx(77221.28, abs=0.01)
    assert SAP["e4_360"]["props"]["TorsConst"] == pytest.approx(126358.9778, rel=1e-9)
    assert G_AISC / (200000 / 2.6) - 1 == pytest.approx(0.003877, abs=1e-5)
    assert not math.isclose(G_AISC, 210000 / 2.6)
