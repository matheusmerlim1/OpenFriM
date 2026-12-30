"""Casca-4 (5): áreas de casca × SAP2000 26 nos casos da bateria_sap_casca4 (valores em casca4_sap.json; o programa
roda ao vivo). Medido |OF − SAP| / SAP (U = flecha do nó medido; M11/M22 dos 4 elementos do centro; Rmax = maior
reação; teoria de Kirchhoff, Timoshenko tab. 8/35, b/a = 2: apoiada w = 5,531 mm, Mx = 1 017, My = 464 N·mm/mm;
engastada w = 1,387 mm):

| caso                         | SAP2000         | OpenFriM        | dif.          |
|------------------------------|-----------------|-----------------|---------------|
| apoiada Shell-Thin/Plate-Thin| 5,49672 mm      | 5,49672 mm      | < 1e-6 (U, M, R)|
| engastada Thin               | 1,39767 mm      | 1,39767 mm      | < 1e-6        |
| apoiada Shell-Thick t = 10   | 5,50337 mm      | 5,45685 mm      | −0,85 % (Rmax −4,0 %) |
| engastada Thick t = 10       | 1,38486 mm      | 1,31994 mm      | −4,7 % (Rmax −19 %)   |
| apoiada Thick t = 100        | 0,005763 mm     | 0,005767 mm     | +0,07 % (M11 +1,5 %)  |
| triângulos Thin (DKT)        | 5,48216 mm      | 5,48216 mm      | 4e-8 (casca-4 (4)) |
| malha torta / malha auto     | 5,49344 / 5,52683 | iguais        | ≤ 2e-5        |
| inclinada Dir=3/Gravity/Proj | 1,92028 / 1,66314 / 1,44032 | iguais | < 1e-6 |
| temperatura + vigas de borda | P = 409 939 N   | 409 939 N       | < 1e-6        |
| viga + laje Thick            | 4,02388 mm      | 4,01730 mm      | −0,16 % (M3 −0,08 %) |
| viga entre paredes Thin, rígida | M3 3 237 445 | 3 237 445       | < 1e-6        |
| viga entre paredes, rotulada | M3 = q·L²/8     | igual           | exato         |
| viga entre paredes Thick, rígida | M3 3 422 230 | 3 363 378      | −1,7 % (U +8 %) |
| laje 30 × 30 Thick t = 150   | Σ = 139 913 N   | igual           | Σ exata; U +1,5 % |
| membrana / em triângulos     | 1,32637 / 1,08505 | 1,32637 / 1,08534 | 0 / +0,03 % |

Shell-Thick/Plate-Thick: a placa espessa do programa (MITC4) converge por baixo (engastada 8 × 16 −4,7 %, 16 × 32
−1,2 %, 32 × 64 −0,3 % do SAP2000) e a do SAP2000 já está convergida na malha grossa — formulação do SAP2000 não
identificada (erros-35: nem MITC4, DKMQ nem DSE). O teste segura cada caso na diferença medida (+ folga)."""
import json
from pathlib import Path

import pytest

SAP = json.loads(Path(__file__).with_name("casca4_sap.json").read_text(encoding="utf-8"))
EXATO = 2e-5
# caso → tolerância relativa de (U, M11/M22, Rmax); None = não medido
TOL = {"placa_s_thin": EXATO, "placa_s_pthin": EXATO, "placa_e_thin": EXATO, "placa_e_pthin": EXATO,
       "tri_s": EXATO, "irr_s": 5e-4, "malha_s": EXATO, "incl_local": EXATO, "incl_grav": EXATO, "incl_proj": EXATO,
       "temp_viga": EXATO, "viga_laje_rot": 1e-3, "viga_laje_rig_fina": EXATO, "membrana": EXATO,
       "tri_mem": 1e-3, "placa_s_thick": 0.045, "placa_s_pthick": 0.045, "placa_e_thick": 0.20,
       "placa_e_pthick": 0.20, "placa_s_t100": 0.02, "viga_laje": 0.03, "viga_laje_rig": 0.09, "muitas": 0.04}


def _perto(a, b, tol, nome):
    assert abs(a - b) <= tol * max(abs(b), 1e-9), (nome, a, b)


@pytest.mark.parametrize("caso", sorted(TOL))
def test_area_de_casca_igual_ao_sap(tmp_path, caso):
    from testes import bateria_sap_casca4 as B
    of, sap, tol = B.openfrim(caso, tmp_path), SAP[caso]["SAP"], TOL[caso]
    for i in range(3):                                           # Σ reações = carga (a dos dois)
        assert abs(of["R"][i] - sap["R"][i]) <= 1e-5 * max(abs(x) for x in sap["R"]) + 0.1, (caso, of["R"], sap["R"])
    for k in ("M11", "M22", "Rmax", "Umax"):
        if k in sap and abs(sap[k]) > 1e-6:
            _perto(of[k], sap[k], tol, k)
    if "U" in sap:
        _perto(of["U"][2], sap["U"][2], tol, "U3")
    for k in ("M3", "P"):
        if sap["F"].get(k, 0) > 1e-3:
            _perto(of["F"][k], sap["F"][k], tol, k)


def test_placa_fina_perto_da_teoria(tmp_path):
    """Kirchhoff (Timoshenko): apoiada b/a = 2 → w = 0,01013·q·a⁴/D; engastada → 0,00254·q·a⁴/D (malha 8 × 16)."""
    from testes import bateria_sap_casca4 as B
    D = 199947.9788 * 10.0 ** 3 / (12 * (1 - 0.09))
    for caso, alfa, tol in (("placa_s_thin", 0.01013, 0.01), ("placa_e_thin", 0.00254, 0.01)):
        (tmp_path / caso).mkdir()
        w = -B.openfrim(caso, tmp_path / caso)["U"][2]
        assert abs(w / (alfa * 0.01 * 1000.0 ** 4 / D) - 1) <= tol, (caso, w)
