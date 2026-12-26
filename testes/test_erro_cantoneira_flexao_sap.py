"""Erros-20: flexão da cantoneira simples na AISC 360-16 e 360-22 × SAP2000 26 (balanços com carga no topo).

1. 360-16, abas iguais, eixo principal maior: o programa usava Mcr = 9·E·A·rz·t·Cb/(8·Lb), My até a ponta externa da
   aba e Cb do momento (≤ 1,5) — Mc até 4,9 % ACIMA do SAP2000 (L 60×4) e 3 % abaixo nas diagonais da treliça de L.
   O SAP2000 26 usa Mcr = 0,46·E·b²·t²·Cb/Lb, My = Fy·Iw/c com c até a ponta da aba na meia espessura (também no
   1,5·My da F10-1) e Cb = 1 (as 39 barras da treliça de L e os 18 balanços).
2. 360-22: com momento só em M2, o Cb saía do ruído do M3 (~10⁻⁸ N·mm): 1,31 e 1,5 em vez de 1 — Mc 3 a 6 % acima.
Fica de fora (para decisão do usuário): a L 100×3 de abas esbeltas (b/t 33) — o SAP2000 não aplica a flambagem local
da aba (F10-7) em nenhum dos eixos e dá Mc 1,7 a 2,9 × o do programa. Valores em erro_cantoneira_flexao_sap.json."""
import json
import tempfile
from pathlib import Path

import numpy as np
import pytest

from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from testes.bateria_sap_modelos import FIXO, _base, _combo, cantoneira

SAP = json.loads(Path(__file__).with_name("erro_cantoneira_flexao_sap.json").read_text(encoding="utf-8"))
CARGAS = [(300.0, 0), (-300.0, 0), (0, 300.0), (0, -300.0), (300.0, 300.0), (-300.0, 300.0)]
ESBELTA = {"L1"}                                     # aba esbelta: F10-7 × SAP2000 sem ela (decisão do usuário)


def modelo(H=1000.0):
    """Balanços de L 100×3, 90×6, 60×4 e das 2L (8 mm), 2 kN de compressão e 300 N no topo em seis direções."""
    from nucleo import trelica_perfis as TP
    m = _base(0.0)
    for nm, (d, t) in (("L1", (100, 3)), ("L2", (90, 6)), ("L3", (60, 4))):
        m.secoes[nm] = cantoneira(nm, d, d, t)
    for nm, nome in (("D1", "2L 100x3+8"), ("D2", "2L 90x6+8"), ("D3", "2L 60x4+8")):
        m.secoes[nm] = dict(TP.secao_parametrica(nome, "A36"), SectionName=nm)
    p = Padrao("P", 0.0)
    k = 0
    for nm in ("L1", "L2", "L3", "D1", "D2", "D3"):
        for fx, fy in CARGAS:
            a, b = NB.adicionar_no(m, k * 2000.0, 0, 0), NB.adicionar_no(m, k * 2000.0, 0, H)
            NB.adicionar_barra(m, a, b, nm)
            m.restricoes[a] = FIXO
            p.nos.append((b, np.array([fx, fy, -2000.0, 0, 0, 0])))
            k += 1
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def _of(m, norma):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(escrever_s2k(m, Path(t) / "m.$2k"), Path(t) / "p")
        res = pj.verificar_aisc("1a", motor="interno", norma=norma, metodo="ASD", combos=["C1"])
        return {pj.sap.nome_barra(f): r for f, r in res.items()}


@pytest.mark.parametrize("norma", ["AISC 360-16", "AISC 360-22"])
def test_mc_da_cantoneira_simples_igual_ao_sap(norma):
    of = _of(modelo(), norma)
    n = 0
    for fr, s in SAP["balancos"][norma].items():
        if not s["DesignSect"].startswith("L") or s["DesignSect"] in ESBELTA:
            continue
        d = of[fr]["detalhes"]
        assert d["Mcx"] == pytest.approx(s["McMajor"], rel=2e-4), (fr, d["Mcx"], s["McMajor"])
        assert d["Mcy"] == pytest.approx(s["McMinor"], rel=2e-4), fr
        assert d["Cb"] == pytest.approx(s["Cb"], abs=1e-6), fr
        assert of[fr]["razao"] == pytest.approx(s["TotalRatio"], rel=1e-3), fr
        n += 1
    assert n == 12


def test_trelica_de_l_mc_e_razao_iguais_ao_sap():
    from testes import bateria_sap_modelos as M
    of = _of(M.trelica_l(), "AISC 360-16")
    for fr, s in SAP["trelica_l"]["AISC 360-16"].items():
        d = of[fr]["detalhes"]
        assert d["Mcx"] == pytest.approx(s["McMajor"], rel=2e-4), (fr, d["Mcx"], s["McMajor"])   # antes: até −3 %
        assert d["Cb"] == 1.0 == s["Cb"]
        assert of[fr]["razao"] == pytest.approx(s["TotalRatio"], abs=5e-4), fr


def test_cb_ignora_o_ruido_do_m3():
    from nucleo.normas.aisc_cantoneira import _m3_sem_ruido
    pts = [{"x": 0.0, "M2": 3e5, "M3": 4e-8}, {"x": 500.0, "M2": 1.5e5, "M3": -2e-8}, {"x": 1e3, "M2": 0.0, "M3": 0.0}]
    assert [m for _, m in _m3_sem_ruido(pts)] == [0.0, 0.0, 0.0]
    pts[0]["M3"] = 10.0
    assert _m3_sem_ruido(pts)[0][1] == 10.0
