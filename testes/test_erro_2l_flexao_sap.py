"""Erros-20: flexão da dupla cantoneira na AISC 360-16 e 360-22 × SAP2000 26.

1. Eixo de simetria (M2): o programa usava min(Fy·Zy, 1,6·Fy·Sy) com a F10-7 e sem flambagem lateral — Mc 3 a 26 %
   ACIMA do SAP2000 (contra a segurança). O SAP2000 26: My = Fy·Sy, Mn = 1,5·My, flambagem lateral com
   Mcr = π·√(E·Ix·G·J)/L (Cb = 1) na forma da F10-2/F10-3 e aba esbelta com Fcr = 0,69·E/λ² (360-16) / 0,70·E/λ²
   (360-22), a da F6. Agora ≤ 0,06 % (a favor da segurança).
2. Momento só em M2: o sinal do ruído do M3 (~10⁻⁸ N·mm) escolhia a H2-1 (abas verticais comprimidas) — razão 11 %
   acima da do SAP2000, que usa a H1.
Fica de fora (decisão do usuário, como na cantoneira simples): 2L 100×3 com as abas verticais comprimidas — o SAP2000
não aplica a flambagem local da aba (F10-7) e dá Mc 13 % acima do programa. Valores em erro_cantoneira_flexao_sap.json
(balanços de test_erro_cantoneira_flexao_sap) e erro_2l_flexao_y_sap.json."""
import json
from pathlib import Path

import numpy as np
import pytest

from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from testes.bateria_sap_modelos import FIXO, _base, _combo
from testes.test_erro_cantoneira_flexao_sap import SAP, _of, modelo

SAP_Y = json.loads(Path(__file__).with_name("erro_2l_flexao_y_sap.json").read_text(encoding="utf-8"))["barras"]
CASOS_Y = [("2L 60x4+8", 500.0), ("2L 60x4+8", 1000.0), ("2L 60x4+8", 2000.0), ("2L 50x5+8", 1000.0),
           ("2L 75x5+8", 1500.0), ("2L 90x6+8", 3000.0), ("2L 100x8+8", 4000.0), ("2L 40x3+8", 1500.0)]
ABA_V_ESBELTA = {"20", "24"}                         # 2L 100×3 com M3 < 0: F10-7 × SAP2000 sem ela


def modelo_y():
    """Balanços de 2L com 100 N em Y no topo (momento só em M2) e 500 N de compressão."""
    from nucleo import trelica_perfis as TP
    m = _base(0.0)
    p = Padrao("P", 0.0)
    for k, (nome, H) in enumerate(CASOS_Y):
        nm = f"Y{k + 1}"
        m.secoes[nm] = dict(TP.secao_parametrica(nome, "A36"), SectionName=nm)
        a, b = NB.adicionar_no(m, k * 2000.0, 0, 0), NB.adicionar_no(m, k * 2000.0, 0, H)
        NB.adicionar_barra(m, a, b, nm)
        m.restricoes[a] = FIXO
        p.nos.append((b, np.array([0, 100.0, -500.0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


@pytest.mark.parametrize("norma", ["AISC 360-16", "AISC 360-22"])
def test_dupla_cantoneira_nos_balancos_igual_ao_sap(norma):
    of = _of(modelo(), norma)
    n = 0
    for fr, s in SAP["balancos"][norma].items():
        if not s["DesignSect"].startswith("D") or fr in ABA_V_ESBELTA:
            continue
        d = of[fr]["detalhes"]
        assert d["Mcy"] == pytest.approx(s["McMinor"], rel=5e-4), (fr, d["Mcy"], s["McMinor"])
        if abs(s["MrMajorDsgn"]) > 0:
            assert d["Mcx"] == pytest.approx(s["McMajor"], rel=2e-4), fr
        assert of[fr]["razao"] == pytest.approx(s["TotalRatio"], rel=1e-3), fr
        assert of[fr]["eq"] in s["Equation"], (fr, of[fr]["eq"], s["Equation"])
        n += 1
    assert n == 16


def test_eixo_de_simetria_com_flambagem_lateral_igual_ao_sap():
    of = _of(modelo_y(), "AISC 360-16")
    for fr, s in SAP_Y.items():
        assert of[fr]["detalhes"]["Mcy"] == pytest.approx(s["McMinor"], rel=8e-4), fr      # antes: até +26 %
        assert of[fr]["razao"] == pytest.approx(s["TotalRatio"], rel=8e-4), fr
