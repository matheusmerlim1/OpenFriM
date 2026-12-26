"""Erros-20: Fa da cantoneira simples na AISC ASD 1989 e na API RP 2A-WSD × SAP2000 26.

Balanços de 600 mm (K = 2) de L 100×3, 80×3, 150×5, 60×2, 120×4, 90×6 (b/t 15 a 33): o programa calculava o Fa só
com K·L/rz e ficava 6 a 59 % ACIMA do SAP2000 (contra a segurança; razão 0,33 × 0,51 na L 100×3). O SAP2000 usa a
esbeltez equivalente π·√(E/Fe) da flexo-torção (E4 da AISC 360 nos eixos principais, Cw = t³·(b'³ + d'³)/36 — o
mesmo da 360-16, erros-19), com o Qs do Apêndice B5. Agora Fa e razão iguais (≤ 0,01 %). A dupla cantoneira (mesmos
b/t, 8 mm entre as costas) já batia — fica segura aqui. Valores em erro_cantoneira_asd89_sap.json."""
import json
import math
import tempfile
from pathlib import Path

import pytest

from testes.test_erro_cantoneira_esbelta_sap import modelo, modelo_2l

SAP = json.loads(Path(__file__).with_name("erro_cantoneira_asd89_sap.json").read_text(encoding="utf-8"))
NORMAS = {"AISC-ASD89": "AISC ASD 1989", "API RP2A-WSD2014": "API RP 2A-WSD"}


def _of(m, norma):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(escrever_s2k(m, Path(t) / "m.$2k"), Path(t) / "p")
        res = pj.verificar_aisc("1a", motor="interno", norma=norma, combos=["C1"])
        return {pj.sap.nome_barra(f): r for f, r in res.items()}


@pytest.mark.parametrize("codigo", list(NORMAS))
@pytest.mark.parametrize("forma", ["L", "2L"])
def test_fa_da_cantoneira_igual_ao_sap(forma, codigo):
    of = _of(modelo() if forma == "L" else modelo_2l(), NORMAS[codigo])
    for fr, s in SAP[forma][codigo].items():
        d = of[fr]["detalhes"]
        assert d["Fa"] == pytest.approx(s["Fa"], rel=2e-4), (forma, fr, d["Fa"], s["Fa"])
        assert d["Fex"] == pytest.approx(s["FeMajor"], rel=2e-4), (forma, fr)
        assert d["Fey"] == pytest.approx(s["FeMinor"], rel=2e-4), (forma, fr)
        assert of[fr]["razao"] == pytest.approx(s["TotalRatio"], rel=3e-4), (forma, fr)


def test_esbeltez_da_flexo_torcao_governa_na_aba_esbelta():
    """L 100×3, K·L = 1 200 mm: K·L/rz = 59,6, flexo-torção 167,1 (Fa 51,9 → 33,3 MPa)."""
    from nucleo.normas import asd89_formas as F
    from nucleo.normas.aisc360_16 import Secao
    from testes.bateria_sap_modelos import cantoneira
    s = Secao.do_sap(cantoneira("L", 100, 100, 3))
    s.kx = s.ky = 2.0
    assert F.klr_l(s, 200000.0, 0.3, 600.0) == pytest.approx(167.10, abs=0.01)
    (_, _, _), (Iz, _, _) = F.eixos_l(s)
    assert 1200 / math.sqrt(Iz / s.A) == pytest.approx(59.61, abs=0.01)
