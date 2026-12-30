"""Erros-35: Shell-Thin/Plate-Thin do SAP2000 com a placa DKQ (Batoz–Tahar), como o SAP2000 (nucleo/casca_dkq).

O programa analisava as seções Thin lidas do SAP2000 com a placa espessa (MITC4). A matriz de placa de um elemento
Shell-Thin do SAP2000 26 (testes/bateria_sap_erros35, "placa_fina") é a DKQ dentro dos 4–5 algarismos que o SAP2000
imprime. placa8 (8 × 8 áreas Shell-Thin, test_erro_casca_terceiros): reações 3,2 % → 2e-5, flecha 0,37 % → 5e-7.
Shell-Thick e as cascas do próprio programa não mudam (MITC4). Casca-4: triângulo Thin com a DKT."""
import json
from pathlib import Path

import numpy as np
import pytest

SAP = json.loads(Path(__file__).with_name("erros35_sap.json").read_text(encoding="utf-8"))
E, NU = 200000.0, 0.3


def test_matriz_igual_a_do_sap2000():
    from nucleo.casca_dkq import placa_dkq
    d = SAP["placa_fina"]
    xy = np.array(d["xy"])
    Ks, K = np.array(d["K"]), placa_dkq(xy - xy.mean(axis=0), E, NU, d["t"])
    assert np.abs(K - Ks).max() <= 1e-6 * np.abs(Ks).max()
    grandes = np.abs(Ks) > 1.0
    assert (np.abs(K - Ks)[grandes] / np.abs(Ks)[grandes]).max() < 5e-4      # o SAP2000 imprime 4–5 algarismos


def test_patch_curvatura_constante():
    """Elemento torto: w = x²/2 com as rotações correspondentes → κx = 1 em todo o elemento (Kirchhoff)."""
    from nucleo.casca_dkq import curvatura_centro, placa_dkq
    xy = np.array([[0.0, 0.0], [600.0, 50.0], [500.0, 400.0], [-50.0, 350.0]])
    xy = xy - xy.mean(axis=0)
    u = np.zeros(12)
    for k, (x, y) in enumerate(xy):
        u[3 * k:3 * k + 3] = (0.5 * x * x * 1e-6, 0.0, -x * 1e-6)    # βx = θy = −w,x
    assert curvatura_centro(xy, u) == pytest.approx([-1e-6, 0.0, 0.0], abs=1e-12)
    K = placa_dkq(xy, E, NU, 10.0)
    assert np.allclose(K, K.T, rtol=0, atol=1e-9 * np.abs(K).max())


def test_triangulo_com_a_dkt():
    """Casca-4: o triângulo Thin tem a placa DKT (como o SAP2000; antes ficava com a MITC4 — test_casca4_dkt)."""
    from nucleo.casca_dkq import placa_dkq
    from nucleo.casca_formulacao import k_elemento
    tri = np.array([[0.0, 0, 0], [500, 0, 0], [0, 400, 0], [0, 400, 0]])
    assert placa_dkq(tri[:, :2], E, NU, 10.0) is not None
    c = {"E": E, "nu": NU, "t": 10.0, "tipo": "casca"}
    assert not np.allclose(k_elemento(tri, dict(c, dkq=True)), k_elemento(tri, c))
    dois = np.array([[0.0, 0], [0, 0], [500, 0], [500, 0]])          # 2 lados degenerados: não é triângulo
    assert placa_dkq(dois, E, NU, 10.0) is None


def test_secao_thin_volta_do_proprio_arquivo(tmp_path):
    """O .$2k do programa grava Type = Shell-Thin; relido, a seção continua Thin e a malha usa a DKQ."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros35 import _placa
    m, _ = _placa(10.0, "Shell-Thin")
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "t")
    assert pj.sap.secoes_area["CH"]["sap_tipo"] == "Shell-Thin"
    assert all(c.get("dkq") for c in pj.malha_geo("C1").cascas)
    m, _ = _placa(10.0)
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "n.$2k"), tmp_path / "u")
    assert not any(c.get("dkq") for c in pj.malha_geo("C1").cascas)
