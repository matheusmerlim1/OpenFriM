"""Regressões de QA do concreto (22/dez): o que se perdia ao salvar/reabrir o .$2k e contas conferidas à mão."""
import pytest

from nucleo import modelador as M
from nucleo.concreto import materiais as MA


def test_agregado_e_eci_voltam_do_s2k(tmp_path):
    """Bug: o .$2k só tem E1 (Ecs); ao reabrir o concreto perdia αE e Eci — o diálogo Material mostrava granito
    (αE = 1) para um concreto de basalto e a memória trocava Eci por Ecs."""
    from nucleo.conversor_sap import ler_sap
    m = M.novo_modelo()
    MA.garantir_concreto(m, 30, 1.2, nome="CB")
    MA.garantir_concreto(m, 60, 0.9, nome="CC")
    M.escrever_s2k(m, tmp_path / "m.$2k")
    m2 = ler_sap(tmp_path / "m.$2k")
    for k in ("CB", "CC"):
        assert m2.materiais[k]["alfaE"] == m.materiais[k]["alfaE"]
        assert m2.materiais[k]["Eci"] == pytest.approx(m.materiais[k]["Eci"])
