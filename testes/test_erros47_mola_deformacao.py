"""Erros-47: deformações impostas (Strain11/12, Curvature1/2/3) em barra com MOLA NA LIBERAÇÃO (Partial Fixity)
contra o SAP2000 26 (testes/bateria_sap_erros47c, erros47c_sap.json): a forma livre −k·d₀ com a k condensada pela
mola (nucleo/solver_molas_ponta) dá as mesmas reações, deslocamentos e esforços."""
import json
from pathlib import Path

import pytest

from testes import bateria_sap_erros47c as B
from testes.test_erros46_sap import _confere

SAP = json.loads((Path(__file__).with_name("erros47c_sap.json")).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def of(tmp_path_factory):
    return B.resultados_of(tmp_path_factory.mktemp("e47c"), SAP["tabelas"])


@pytest.mark.parametrize("combo", B.COMBOS)
def test_mola_na_liberacao_como_o_sap(of, combo):
    assert not of["avisos"], of["avisos"]
    _confere(of, combo, tol=5e-4, sap=SAP)
