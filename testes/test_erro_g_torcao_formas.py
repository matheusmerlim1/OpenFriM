"""Erros-30 (1): G da torção nas outras formas e normas × SAP2000 26. O erros-29 pôs o G = 11 200 ksi da AISC só no I/U
da 360; a dupla cantoneira (E4 e F9) e a cantoneira simples continuavam com E/(2(1 + ν)) do material. Medido
(bateria_sap_erros30 nu20|…: as treliças da bateria erros-11 com ν = 0,2 — o ν muda também a análise, então o
programa roda com o mesmo ν e se comparam as hipóteses de G): na 360 a 2L só bate com 11 200 ksi (barra 13:
0,2 % de erro com o G do material); na ASD 89 o SAP2000 usa o G DO MATERIAL (2L e U: 11 200 ksi ou E/2,6 erram até
0,4 %) — a ASD continua como estava. Cantoneira simples: a flexo-torção não governa em nenhuma barra medida."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

AQUI = Path(__file__).parent
S11 = json.loads((AQUI / "bateria_sap_erros11.json").read_text(encoding="utf-8"))
S30 = json.loads((AQUI / "erros30_sap.json").read_text(encoding="utf-8"))
# barras sem as diferenças antigas (U 5/8/11/14/22 da ASD: +2e-4 a +4e-4 com qualquer ν — J/Cw do U, não o G)
BARRAS = {("trelica_2l", "AISC 360-16"): ("13", "17"), ("trelica_2l", "AISC-ASD89"): ("13", "17"),
          ("trelica_u_param", "AISC-ASD89"): ("1", "4", "6", "7", "9", "10", "15", "19")}


def _of(tmp_path, caso, cod, nu=None) -> dict:
    from testes import bateria_sap_erros11 as B
    m = B.CASOS[caso]()
    for mat in m.materiais.values():
        mat["nu"] = nu or mat["nu"]
    return B.razoes(m, tmp_path, cod)


@pytest.mark.parametrize("caso,cod", list(BARRAS))
def test_nu_02_igual_ao_sap(tmp_path, caso, cod):
    """ν = 0,2: 360 com G = 11 200 ksi e ASD 89 com o G do material — iguais ao SAP2000 nas barras da torção."""
    of = _of(tmp_path, caso, cod, nu=0.2)
    sap = S30[f"nu20|{caso}|{cod}"]["razoes"]
    for b in BARRAS[(caso, cod)]:
        assert of[b] == pytest.approx(sap[b], abs=2e-6), b


@pytest.mark.parametrize("cod", ["AISC 360-16", "AISC 360-22"])
def test_dupla_cantoneira_360_igual_ao_sap(tmp_path, cod):
    """ν = 0,3 (bateria erros-11): antes 0,245398/0,236152 × 0,245261/0,236015 do SAP2000."""
    of = _of(tmp_path, "trelica_2l", cod)
    for b, r in {"13": 0.245261, "17": 0.236015}.items():
        assert S11["trelica_2l"]["razoes"][cod][b] == r
        assert of[b] == pytest.approx(r, abs=2e-6), b


def test_g_da_360_fixo():
    from nucleo.normas.aisc_dupla_cantoneira import G_AISC as G2
    from nucleo.normas.g_torcao import G_AISC
    assert G_AISC == pytest.approx(77221.28, abs=0.01) and G2 == G_AISC


@pytest.mark.parametrize("mod", ["modelo", "modelo_2l"])
def test_esbeltas_sap_nao_muda_com_nu(mod):
    """Balanços de L e 2L de abas esbeltas: o Pc do SAP2000 é o mesmo com ν = 0,3 e 0,2 (G fixo); com o G = 11 200 ksi
    e o c2 exato da E7 o programa iguala (test_erro_cantoneira_esbelta_sap)."""
    a, b = S30[f"esb|{mod}|0.3"]["Pc"], S30[f"esb|{mod}|0.2"]["Pc"]
    assert a == b and len(a) == 6
