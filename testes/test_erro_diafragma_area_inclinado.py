"""Erros-31 (1c): diafragma de ÁREA com plano inclinado/empenado perdia dígitos — a penalidade das áreas (fator × o
maior dᵢ/cᵢ², nucleo.areas.penalizar) ia a ~1e10 × a diagonal quando os eixos do plano têm componentes pequenas num
GDL rígido (o mesmo achado dos constraints de terceiros, test_erro_constraints_terceiros). Antes: área-diafragma no
andar com degrau de 300 mm do prédio da bateria_sap_erros31 0,87 % fora do SAP2000 26 (o mesmo diafragma Auto criado
pela OAPI, erros31_sap.json); laje girada 0,03 rad 2,7e-5 fora da mesma laje horizontal. Agora o teto Rayleigh dos
constraints (areas._kp) vale nos grupos de plano inclinado: 1e-5 e 2e-6. Corpo e diafragma horizontal/vertical: a
regra de antes (mesmos números)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from nucleo import areas as AR
from nucleo import modelador as MD
from testes.test_areas import _portico_duplo, _rodar

SAP = json.loads(Path(__file__).with_name("erros31_sap.json").read_text(encoding="utf-8"))


def test_area_diafragma_com_degrau_igual_ao_sap():
    from testes.bateria_sap_erros31 import predio
    m, andares = predio(300.0)
    MD.definir_secao_area(m, "LAJE", "diafragma")
    MD.adicionar_area(m, andares[1], "LAJE")
    _, _, _, d, _ = _rodar(m, "C1")
    sap = SAP["diaf_degrau_auto"]["desloc"]
    ref = max(abs(v) for j in d for v in sap[m.nome_junta(j)][:3])
    erro = max(abs(d[j][k] - sap[m.nome_junta(j)][k]) for j in d for k in range(3)) / ref
    assert erro < 3e-5                                   # antes: 8,7e-3


def _girado(ang: float) -> np.ndarray:
    """Pórtico duplo com laje-diafragma girado de ang em torno de Y (vigas em Y com o eixo local girado junto):
    deslocamentos de volta aos eixos da laje horizontal."""
    m, _, topo = _portico_duplo()
    MD.definir_secao_area(m, "LAJE", "diafragma")
    MD.adicionar_area(m, topo, "LAJE")
    c, s = np.cos(ang), np.sin(ang)
    R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    for j in m.juntas:
        m.juntas[j] = R @ m.juntas[j]
    for b in m.barras.values():
        if abs((m.juntas[b["j"]] - m.juntas[b["i"]])[1]) > 1:
            b["ang"] = float(np.degrees(ang))
    p = m.padroes["DEAD"]
    p.nos = [(j, np.r_[R @ F[:3], R @ F[3:]]) for j, F in p.nos]
    _, _, _, d, _ = _rodar(m)
    return np.array([R.T @ d[j][:3] for j in sorted(d)])


@pytest.mark.parametrize("ang", [0.03, 0.3, 1.0])
def test_laje_girada_igual_a_horizontal(ang):
    u0, u = _girado(0.0), _girado(ang)
    assert np.abs(u - u0).max() / np.abs(u0).max() < 5e-6       # antes: 2,7e-5 com 0,03 rad


def test_teto_so_no_plano_inclinado():
    P = np.array([[0, 0, 0], [4000, 0, 0], [4000, 3000, 0], [0, 3000, 0]], float)
    assert not AR.inclinado(AR.equacoes(P, "diafragma"))
    assert not AR.inclinado(AR.equacoes(P[:, [0, 2, 1]], "diafragma"))      # parede vertical
    assert not AR.inclinado(AR.equacoes(P + [[0, 0, 0], [0, 0, 300], [0, 0, 0], [0, 0, 0]], "corpo"))
    assert AR.inclinado(AR.equacoes(P + [[0, 0, 0], [0, 0, 300], [0, 0, 0], [0, 0, 0]], "diafragma"))
