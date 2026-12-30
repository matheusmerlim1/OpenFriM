"""Casca-4 (4): triângulo de Shell-Thin/Plate-Thin como o SAP2000 26 — placa DKT (nucleo/casca_dkq) e área de 3 nós
que cabe no tamanho da malha = UM elemento (nucleo/sap/chapas_sap._triangulo_cabe). Antes o triângulo virava 3
quadriláteros (malha_3d) com a MITC4 degenerada: a placa apoiada 1 000 × 2 000 × 10 em 256 triângulos
(bateria_sap_casca4 "tri_s", casca4_sap.json) dava flecha +0,89 %, M11 +1,15 %, M22 +1,55 % e reação máxima
+2,6 % sobre o SAP2000; agora igual (≤ 1e-5). A parede Membrane em triângulos ("tri_mem") passou de +30,6 % para +0,03 %."""
import json
from pathlib import Path

import numpy as np
import pytest

SAP = json.loads(Path(__file__).with_name("casca4_sap.json").read_text(encoding="utf-8"))
E, NU, T = 200000.0, 0.3, 10.0
TRI = np.array([[0.0, 0.0], [500.0, 0.0], [120.0, 400.0], [120.0, 400.0]])     # 3º nó repetido


def test_dkt_simetrica_corpo_rigido_e_curvatura_constante():
    from nucleo.casca_dkq import curvatura_centro, placa_dkq
    K = placa_dkq(TRI, E, NU, T)
    assert np.allclose(K, K.T, atol=1e-9 * np.abs(K).max())
    assert np.abs(K[9:]).max() == 0.0                              # o nó repetido não tem rigidez própria
    xy = TRI
    for modo in ([(1.0, 0.0, 0.0)] * 4, [(x, 0.0, -1.0) for x, _ in xy], [(y, 1.0, 0.0) for _, y in xy]):
        u = np.array(modo).ravel()                                 # w = 1, x, y (θx = ∂w/∂y, θy = −∂w/∂x)
        assert abs(u @ K @ u) <= 1e-9 * np.abs(K).max() * max(1.0, u @ u)
    # w = x²/2 (κx = 1): θx = 0, θy = −x → energia = D11·A, curvatura do centro (1, 0, 0) com o sinal da DKQ
    u = np.array([[0.5 * x * x, 0.0, -x] for x, _ in xy]).ravel()
    D = E * T ** 3 / (12 * (1 - NU ** 2))
    A = 0.5 * 500.0 * 400.0
    assert u @ K @ u == pytest.approx(D * A, rel=1e-9)
    k = curvatura_centro(xy, u)
    assert np.allclose(np.abs(k), [1.0, 0.0, 0.0], atol=1e-9)


def test_placa_em_triangulos_igual_ao_sap(tmp_path):
    from testes import bateria_sap_casca4 as B
    of, sap = B.openfrim("tri_s", tmp_path), SAP["tri_s"]["SAP"]
    assert of["U"][2] == pytest.approx(sap["U"][2], rel=1e-5)
    for k in ("M11", "M22", "Rmax"):
        assert of[k] == pytest.approx(sap[k], rel=2e-5), k


def test_membrana_em_triangulos_igual_ao_sap(tmp_path):
    """A parede Membrane em balanço com 128 triângulos ("tri_mem"): cada um UM elemento como no SAP2000 (antes 3
    quadriláteros: flecha +30,6 %, 1,417 × 1,085 mm); agora +0,03 % (o triângulo do SAP2000 é de deformação quase
    constante, como o quadrilátero degenerado do programa)."""
    from testes import bateria_sap_casca4 as B
    of, sap = B.openfrim("tri_mem", tmp_path), SAP["tri_mem"]["SAP"]
    assert of["U"][2] == pytest.approx(sap["U"][2], rel=1e-3)
    assert of["Rmax"] == pytest.approx(sap["Rmax"], rel=1e-3)
