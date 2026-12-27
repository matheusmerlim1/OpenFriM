"""Casca-2 (3): cascas geradas a partir dos perfis × SAP2000 26 (testes/bateria_sap_casca2, valores em
casca2_sap.json). W200X26.6, C200X17.1, tubo retangular 150 × 100 × 6,4 e tubo circular 168,3 × 7,11, biapoiada
(6 m, 5 N/mm) e balanço (3 m, 1 kN): o programa na análise em CASCAS (corpo rígido nas pontas) e o SAP2000 com o
mesmo modelo convertido (aranha de barras rígidas no lugar do corpo). Medido |OF − SAP| / SAP:
- flecha: W −0,01 / −0,21 %, U +0,25 / +0,04 %, caixão −0,05 / −0,18 %, tubo −0,06 / −0,24 % (bi / balanço);
- von Mises do elemento mais solicitado da faixa: ≤ 0,13 % (U em balanço −0,38 %: torção do U na média dos nós);
- reações (F3 e M2 do engaste): exatas nos dois (o balanço fecha P·L).
O teste segura o programa nessas diferenças (+ folga)."""
import json
from pathlib import Path

import pytest

from testes import bateria_sap_casca2 as B

SAP = json.loads(Path(__file__).with_name("casca2_sap.json").read_text(encoding="utf-8"))
TOL_U, TOL_VM = 0.004, 0.006


@pytest.mark.parametrize("caso", B.CASOS)
def test_casca_do_perfil_igual_ao_sap(tmp_path, caso):
    of, sap = B.openfrim(caso, tmp_path), SAP[caso]
    assert abs(of["U3"] - sap["U3"]) / abs(sap["U3"]) <= TOL_U
    # a área do SAP2000 é a de maior tensão aqui também — a menos de empate por simetria (casca-3: com o corpo
    # rígido por mestre-escravo o arredondamento troca qual das áreas simétricas vem primeiro no máximo)
    assert of["vms"][sap["area"]] >= of["VM"] * (1 - 1e-6)
    assert abs(of["VM"] - sap["VM"]) / sap["VM"] <= TOL_VM
    assert set(of["R"]) == set(sap["R"])
    for j, (F3, M2) in sap["R"].items():
        assert abs(of["R"][j][0] - F3) <= 1e-5 * max(abs(F3), 1.0)
        assert abs(of["R"][j][1] - M2) <= 1e-5 * 3e6
