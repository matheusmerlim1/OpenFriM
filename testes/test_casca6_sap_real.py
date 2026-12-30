"""Casca-6 (4): pórtico em U com mãos-francesas no INTELIGENTE com a geometria REAL da ligação (aparada, soldada por
interpolação, sem corpo rígido no nó) × SAP2000 26 (testes/bateria_sap_casca6_real; valores em casca6_sap.json; o
programa roda ao vivo). No SAP2000 os pontos soldados entram na malha da parede (imprint: 70 elementos partidos em
triângulos, Delaunay), os corpos rígidos que sobram viram aranha de barras rígidas. DEAD:

| medida                          | SAP2000     | OpenFriM    | dif.    |
|---------------------------------|-------------|-------------|---------|
| U1 topo do pilar esquerdo       |  4,53221 mm |  4,50745 mm | −0,55 % |
| U3 mão-francesa na viga (esq.)  | −4,81739 mm | −4,78842 mm | −0,60 % |
| U3 mão-francesa na viga (dir.)  | −3,57099 mm | −3,54488 mm | −0,73 % |
| maior deslocamento              |  7,82716 mm |  7,79673 mm | −0,39 % |
| Σ reações (F1, F3)              | −5 000 / 60 000 N | −5 000 / 60 000 N | exata |
| σvm máx. no canto direito       | 63,56 MPa   | 60,62 MPa   | −4,6 % (o mesmo elemento) |
| σvm, 20 maiores do canto        | mediana |dif.| 1,0 %; a maior 9,8 % (vizinhos da boca do tubo) |

A mesma malha com os pontos na parede (imprint) rodada no programa fica a 0,3 % da soldada por interpolação: a
diferença que sobra para o SAP2000 é a do elemento (MITC4 × Shell-Thick) e a dos triângulos junto da solda."""
import json
from pathlib import Path

import numpy as np
import pytest

_J = json.loads(Path(__file__).with_name("casca6_sap.json").read_text(encoding="utf-8"))["portico_u_real"]
SAP = _J["SAP"]


def test_portico_u_real_igual_ao_sap(tmp_path):
    from testes import bateria_sap_casca6_real as B
    of = B.openfrim(tmp_path)
    for i in (0, 2):
        assert of["R"][i] == pytest.approx(SAP["R"][i], rel=1e-6)
    for k in ("U1_topo", "U3_mf_esq", "U3_mf_dir", "Umax"):
        assert of[k] == pytest.approx(SAP[k], rel=0.015), k
    ks = list(SAP["VM"])
    a = np.array([of["VM"][int(k)] for k in ks])
    b = np.array([SAP["VM"][k] for k in ks])
    r = np.abs(a - b) / b
    assert a.max() == pytest.approx(b.max(), rel=0.06)
    assert int(ks[int(np.argmax(a))]) == int(ks[int(np.argmax(b))])        # o mesmo elemento mais tensionado
    assert np.median(r) < 0.03 and r.max() < 0.12


def test_imprint_malha_conforme_e_igual_a_soldada():
    """O imprint (só para o SAP2000) dá a mesma resposta que a solda por interpolação no programa."""
    from nucleo import casca_inteligente as CI
    from nucleo.conversor_sap import montar_mastan
    from nucleo.saida_sap import tabela_deslocamentos
    from nucleo.solver import resolver_1a_ordem
    from testes import bateria_sap_casca6_real as B
    from testes.bateria_sap_casca5_misto import aranha
    m, n = B.modelo()
    mc = CI.modelo_misto(m, ["DEAD"])
    pontos = {j for j, _ in mc.casca_amarras}
    area0 = _area_total(mc)
    assert B.imprimir(mc) > 0 and not mc.casca_amarras
    assert _area_total(mc) == pytest.approx(area0, rel=1e-9)            # os triângulos cobrem o elemento partido
    usados = {j for a in mc.areas.values() for j in a["nos"]}
    assert all(j in usados for j in pontos if j in mc.juntas)
    tri = [a["nos"] for a in mc.areas.values() if len(a["nos"]) == 3]
    asp = [_aspecto(np.array([mc.juntas[j] for j in t])) for t in tri]
    assert max(asp) < 40                                                 # sem lascas (Delaunay)
    mc = aranha(mc)
    mod, mapa = montar_mastan(mc, "DEAD")
    U = {int(x["Joint"]): float(x["U1"]) for x in tabela_deslocamentos(mc, mapa, resolver_1a_ordem(mod), "DEAD")}
    assert U[n[2]] == pytest.approx(_J["OF"]["U1_topo"], rel=0.01)


def _area_total(mc) -> float:
    s = 0.0
    for a in mc.areas.values():
        if a["secao"] == "CORPO_CASCA":
            continue
        P = np.array([mc.juntas[j] for j in a["nos"]], float)
        for i in range(1, len(P) - 1):
            s += np.linalg.norm(np.cross(P[i] - P[0], P[i + 1] - P[0])) / 2
    return s


def _aspecto(P) -> float:
    L = max(np.linalg.norm(P[i] - P[(i + 1) % 3]) for i in range(3))
    return L * L / np.linalg.norm(np.cross(P[1] - P[0], P[2] - P[0]))
