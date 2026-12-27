"""Erros-34: a membrana das áreas de casca/membrana com o giro normal (drilling) do SAP2000 (nucleo/casca_giro).

Antes (erros-33) o giro normal era uma mola relativa simples (γ = 1e-2·G·t·A em (θᵢ − ω) de cada nó) sobre a
membrana Q4 com modos incompatíveis: com carga NO PLANO da chapa sobrava 7–8 % no V3/M2 das vigas da laje em 12 × 8
(gravhm) e, num elemento só (gravh), F1/F2 2,5/5,6 % e M2 17 %. A matriz do elemento do SAP2000 26 foi medida
(testes/bateria_sap_erros34: 4 nós presos, recalque unitário em cada GDL u, v, θz → reações) e reproduzida:
Allman + bolha condensada, correção de Wilson (patch test), Gauss 2 × 2, penalidade γ = 0,4·G no centro e
estabilização do modo ampulheta dos giros (5e-5·G·t·Ω). Elemento × SAP2000: ~1e-7; gravh e gravhm: < 5e-4.
Com a rigidez de giro real, a penalidade das molas_par (rótula na casca) passou a usar a diagonal antes das
penalidades de corpo rígido (nucleo/molas_par._escala)."""
import json
from pathlib import Path

import numpy as np
import pytest

SAP = json.loads(Path(__file__).with_name("erros34_sap.json").read_text(encoding="utf-8"))
E, NU, T = 200000.0, 0.3, 10.0
I3 = [6 * k + d for k in range(4) for d in (0, 1, 5)]


def _k_global(xy):
    """Bloco u, v, θz (12 × 12, eixos globais) da rigidez do programa para a chapa no plano XY."""
    from nucleo.casca_formulacao import k_elemento
    xyz = np.array([[x, y, 0.0] for x, y in xy])
    c = {"E": E, "nu": NU, "t": T, "tipo": "casca", "giro": True}
    return k_elemento(xyz, c)[np.ix_(I3, I3)]


@pytest.mark.parametrize("caso", ["ret", "quadrado", "quad"])
def test_membrana_igual_a_do_sap2000(caso):
    Ks = np.array(SAP[caso]["K"])
    K = _k_global(SAP[caso]["xy"])
    u = [0, 1, 3, 4, 6, 7, 9, 10]
    g = [2, 5, 8, 11]
    for a, b in ((u, u), (u, g), (g, g)):                    # translações, acoplamento, giros (escalas diferentes)
        ix = np.ix_(a, b)
        assert np.abs(K[ix] - Ks[ix]).max() <= 1e-6 * np.abs(Ks[ix]).max(), (caso, a == b)


@pytest.mark.parametrize("tipo", ["casca", "membrana"])
def test_giro_rigido_e_deformacao_constante(tipo):
    """Corpo rígido (girar no plano, com os θz iguais ao giro) sem força; deformação constante (θz = 0) sem momento
    nos nós e com a força da tensão exata (patch test de um elemento torto)."""
    from nucleo.casca_formulacao import k_elemento
    xyz = np.array([[0.0, 0, 0], [6000.0, 500, 0], [5000.0, 4000, 0], [-500.0, 3500, 0]])
    K = k_elemento(xyz, {"E": E, "nu": NU, "t": T, "tipo": tipo, "giro": True})
    d = np.zeros(24)
    for k, p in enumerate(xyz):
        d[6 * k:6 * k + 2] = 1e-3 * np.array([-p[1], p[0]])
        d[6 * k + 5] = 1e-3
    assert np.abs(K @ d).max() < 1e-6 * np.abs(K).max() * 1e-3
    d = np.zeros(24)
    for k, p in enumerate(xyz):
        d[6 * k] = 1e-3 * p[0]                                 # εx = 1e-3
    f = (K @ d).reshape(4, 6)
    assert np.abs(f[:, 5]).max() < 1e-6 * np.abs(f[:, 0]).max() * 1000
    sx = E / (1 - NU * NU) * 1e-3
    assert f[:, 0].sum() == pytest.approx(0.0, abs=1e-6)
    assert f[[1, 2], 0].sum() == pytest.approx(sx * T * 3500.0, rel=1e-9)   # lado 2-3 projetado em y: 3 500 mm


def test_pilha_igual_ao_elemento():
    """giro_pilha (lote) = k_elemento um a um, bit a bit, também com a membrana nova."""
    from nucleo import areas_elemento as AE
    from nucleo.casca_formulacao import giro_pilha, k_elemento
    rng = np.random.default_rng(34)
    P = np.array([[[0, 0, 0], [500, 0, 0], [500, 400, 0], [0, 400, 0]]], float) + rng.normal(0, 30, (6, 4, 3))
    c = {"E": E, "nu": NU, "t": T, "tipo": "casca", "giro": True}
    K = np.array([AE.k_casca(p, E, NU, T, "casca") for p in P])
    loc = [AE._local(p) for p in P]
    Kp = giro_pilha(K, np.array([a for a, _ in loc]), np.array([b for _, b in loc]), E, NU, T)
    for p, k in zip(P, Kp):
        assert np.array_equal(k, k_elemento(p, c))


def test_portico_rotulado_em_cascas_fecha_o_equilibrio(tmp_path):
    """Com o giro do SAP2000 a diagonal de giro das cascas sobe; a mola da rótula (junta ↔ nó mestre, só corpo
    rígido) era fator × a diagonal JÁ penalizada (1e5 × 1e5 × …) e o pórtico com viga rotulada em CASCAS perdia o
    equilíbrio (reações 7,2 kN para 5 kN de carga). Agora molas_par usa a diagonal antes das penalidades (ou a
    penalizada × 1 no nó só de corpo rígido)."""
    from nucleo.edicao.links_cargas import definir_rotulas
    from testes.test_casca_esforcos_norma import _portico
    from testes.test_casca_rotulas import _reacoes, _rodar
    m, fs = _portico()
    definir_rotulas(m, fs[2], ("M3I",), ("M3J",))
    pj, rod = _rodar(m, tmp_path)
    assert not any("Equilíbrio" in str(x) for x in rod.avisos)
    R = _reacoes(pj, rod)
    assert sum(v[0] for v in R.values()) == pytest.approx(-5.0, abs=1e-4)     # kN (antes −7,19)
