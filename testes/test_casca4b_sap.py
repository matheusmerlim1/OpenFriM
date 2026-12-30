"""Casca 4 (7): perfis no modo CASCAS × SAP2000 26 com o MESMO modelo convertido (testes/bateria_sap_casca4b →
casca4b_sap.json; SAP oculto, área de trabalho 3). Medido em 29/dez:

| caso | grandeza | OpenFriM cascas | SAP2000 cascas | dif. | OpenFriM barra |
|---|---|---|---|---|---|
| L100X75X10 biapoiada 6 m, 1 N/mm | U2 / U3 (mm) | −70,6635 / −83,1958 | −70,6625 / −83,1965 | 1e-5 | — |
| L100X75X10 balanço 6 m, 1 kN | U2 / U3 (mm) | −300,738 / −355,015 | −300,811 / −355,099 | −0,02 % | −297,17 / −353,33 |
| U enrijecido 150×60×20×2, pilar 1,5 m | λ1 | 69,87 | 70,74 | −1,2 % | 42,89 (Euler) |
| W200X26.6 pilar 0,6 m | λ1 | 3 885 | 3 819 | +1,7 % | 16 551 (Euler) |

O U enrijecido de 2 mm nas cascas é mais RÍGIDO que a barra (o programa calcula a barra como U simples, erros-11:
o enrijecedor só entra nas cascas); o W curto flamba LOCALMENTE (mesa) muito antes do Euler da barra — é o que as
cascas mostram e a barra não. A verificação de norma em cascas usa os esforços integrados com a seção da barra
(o KL pela flambagem global sai da flambagem em BARRAS, test_casca4_memoria_kl)."""
import json
from pathlib import Path

import pytest

from testes import bateria_sap_casca4b as B

SAP = json.loads(Path(__file__).with_name("casca4b_sap.json").read_text(encoding="utf-8"))
TOL = {"l_bi": 1e-4, "l_bal": 1e-3, "ue_col": 0.02, "w_col_local": 0.025}


@pytest.mark.parametrize("caso", list(TOL))
def test_perfil_em_cascas_igual_ao_sap(tmp_path, caso):
    of, sap = B.openfrim(caso, tmp_path), SAP[caso]["SAP"]
    if "lam" in sap:
        assert abs(of["lam"] / sap["lam"] - 1) <= TOL[caso], (of, sap)
    else:
        for a, b in zip(of["U"], sap["U"]):
            assert abs(a / b - 1) <= TOL[caso], (of, sap)
