"""Casca-5: chapa sobre vigas em CASCAS × SAP2000 26 (testes/bateria_sap_casca5; valores em casca5_sap.json; o
programa roda ao vivo). Mesma malha nos dois (a chapa vai ao SAP2000 já partida nos elementos do programa; corpo
rígido = aranha de barras rígidas); cascas Shell-Thick / MITC4:

| medida                         | SAP2000     | OpenFriM    | dif.    |
|--------------------------------|-------------|-------------|---------|
| U3 centro da chapa             | −1,66833 mm | −1,63978 mm | −1,7 %  |
| U3 mesa de baixo, meio do vão  | −0,25458 mm | −0,25112 mm | −1,4 %  |
| Σ reações                      | 12 000 N    | 12 000 N    | exata   |

A diferença é a da placa espessa (MITC4 × Shell-Thick do SAP2000, ver test_casca4_sap: −0,85 % a −4,7 %).

Pórtico em U com mãos-francesas na análise INTELIGENTE (modelo misto: barras no vão, 8 ligações em casca; geometria
"corpo rígido no nó"), testes/bateria_sap_casca5_misto (29/dez), DEAD:

| medida                          | SAP2000     | OpenFriM    | dif.    |
|---------------------------------|-------------|-------------|---------|
| U1 topo do pilar esquerdo       |  4,55622 mm |  4,54365 mm | −0,28 % |
| U3 mão-francesa na viga (esq.)  | −4,82401 mm | −4,81534 mm | −0,18 % |
| U3 mão-francesa na viga (dir.)  | −3,56776 mm | −3,56081 mm | −0,20 % |
| maior deslocamento              |  7,85364 mm |  7,83372 mm | −0,25 % |
| Σ reações (F1, F3)              | −5 000 / 60 000 N | −5 000 / 60 000 N | exata |"""
import json
from pathlib import Path

import pytest

_J = json.loads(Path(__file__).with_name("casca5_sap.json").read_text(encoding="utf-8"))
SAP = _J["chapa_vigas"]["SAP"]


def test_chapa_sobre_vigas_igual_ao_sap(tmp_path):
    from testes import bateria_sap_casca5 as B
    of = B.openfrim(tmp_path)
    assert of["R"][2] == pytest.approx(SAP["R"][2], rel=1e-6)
    assert of["U_centro"] == pytest.approx(SAP["U_centro"], rel=0.025)
    assert of["U_mesa"] == pytest.approx(SAP["U_mesa"], rel=0.025)


def test_portico_u_inteligente_igual_ao_sap(tmp_path):
    from testes import bateria_sap_casca5_misto as B
    sap = _J["portico_u_misto"]["SAP"]
    of = B.openfrim(tmp_path)
    for i in (0, 2):
        assert of["R"][i] == pytest.approx(sap["R"][i], rel=1e-6)
    for k in ("U1_topo", "U3_mf_esq", "U3_mf_dir", "Umax"):
        assert of[k] == pytest.approx(sap[k], rel=0.01), k
