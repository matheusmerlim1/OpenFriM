"""Seção composta (Shape General) tem de ir para o .$2k com R33/R22: sem eles o SAP2000 grava r = 0 e o Steel
Design dá kl/r > 200 e razões absurdas (U4+L1½ no galpão: 2,5e8). Erro achado na conferência com o SAP2000."""
import math

import pytest

from nucleo import perfil_composto as PC
from nucleo.edicao.exportar_sap import secao_para_sap

U = {"forma": "C", "dims": {"d": 101.6, "bf": 38.1, "tf": 3.175, "tw": 3.175, "r": 0.0}}
L = {"forma": "L", "dims": {"d": 38.1, "bf": 38.1, "tf": 3.175, "tw": 3.175, "r": 0.0}}


def test_composto_leva_raios_de_giracao():
    """R33 = √(I33/A) e R22 = √(I22/A) na linha da seção que vai para o SAP2000."""
    s = PC.secao("U4+L", "A36", [U, dict(L, rot=225, x=-19.05 - 2.25, y=0.0)], opcoes={"solda_continua": True})
    lin = secao_para_sap("U4+L", s)
    assert lin.get("R33") == pytest.approx(math.sqrt(s["I33"] / s["Area"]), rel=1e-6)
    assert lin.get("R22") == pytest.approx(math.sqrt(s["I22"] / s["Area"]), rel=1e-6)
    assert lin["R33"] > 0 and lin["R22"] > 0
