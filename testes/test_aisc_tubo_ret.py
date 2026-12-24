"""Tubo retangular (Box/Tube) pela AISC 360-16 igual ao SAP2000 26 (nucleo/normas/aisc_tubo_ret.py).

Valores do SAP2000 gravados em bateria_sap_box.json (instância própria e oculta, AISC 360-16 ASD — preferência 3 =
2,0 — e LRFD; o SAP2000 não é preciso para rodar): por barra, os esforços na estação que governa, Pc, Pt, Mc33,
Mc22, Vc2, Vc3, a razão PMM e a razão da barra (maior entre PMM e cortante). Casos em testes/bateria_sap_box.py e
os dois de tubo retangular da bateria r25 (balanço e pórtico espacial)."""
import json
from pathlib import Path

import pytest

from nucleo.normas import aisc_tubo_ret as BX
from nucleo.normas.aisc360_16 import Resultado, Secao, _fator, verificar_barra
from nucleo.sap.props_sap import de_projeto
from testes import bateria_sap_box as B
from testes import bateria_sap_modelos_r25 as R25
from testes import bateria_sap_util as BU

SAP = json.loads(Path(__file__).with_name("bateria_sap_box.json").read_text(encoding="utf-8"))
CASOS = {**B.CASOS, "balanco_tubo_ret": R25.balanco_tubo_ret, "portico_tubo_ret": R25.portico_tubo_ret}
BARRAS = [(c, met, f) for c in SAP for met in SAP[c] for f in SAP[c][met]]
_MOD: dict = {}


def _modelo(caso):
    if caso not in _MOD:
        _MOD[caso] = CASOS[caso]()
    return _MOD[caso]


def _sec(caso, nome) -> Secao:
    return Secao.do_sap(de_projeto(_modelo(caso).secoes[nome]))


@pytest.mark.parametrize("caso,met,f", BARRAS)
def test_resistencias_e_razao_iguais_ao_sap2000(caso, met, f):
    """Pc, Pt, Mc, Vc e a razão PMM com os esforços do SAP2000 na estação: ≤ 0,05 % (meta 0,5 %)."""
    x = SAP[caso][met][f]
    c = BX.capacidades(_sec(caso, x["secao"]), 200000.0, x["Fy"], x["L"], _fator(met, None))
    P, M3, M2, T, V2, V3 = x["forcas"]
    r, eq, _ = BX.razao_estacao({"P": P, "M3": M3, "M2": M2, "T": T, "V2": V2, "V3": V3}, c)
    for k, ks in (("Pc", "Pc_c"), ("Pt", "Pc_t"), ("Mcx", "Mcx"), ("Mcy", "Mcy"), ("Vc2", "Vc2"), ("Vc3", "Vc3")):
        assert c[ks] == pytest.approx(x[k], rel=5e-4), k
    assert r == pytest.approx(x["razao_pmm"], rel=5e-4)
    assert eq in x["eq"]


@pytest.mark.parametrize("caso,met", sorted({(c, m) for c, m, _ in BARRAS}))
def test_razoes_do_programa_iguais_ao_sap2000(tmp_path, caso, met):
    """Análise + verificação do programa inteiras (lote, cortante): razão da barra ≤ 0,5 % do SAP2000."""
    m = CASOS[caso]()
    m.preferencias_aco = dict(m.preferencias_aco or {}, Provision=met)
    of = BU.razoes_of(m, tmp_path)
    for f, x in SAP[caso][met].items():
        assert of[f] == pytest.approx(x["razao"], rel=5e-3), f"barra {f}"


def test_regras_do_sap2000():
    """b = B − 2t; mesa não compacta até 1,49·√(E/Fy) (F7-2); E7 com λr 1,49; torção só acima de 0,2·Tc."""
    s = _sec("mistos", "K0")                                    # 150 × 150 × 3,5: λ = 40,86
    assert BX.esbeltez(s)[0] == pytest.approx((150 - 7) / 3.5)
    assert BX.flexao(s, 200000.0, 248.21)[1]["eq"] == "F7-2"
    assert BX.compressao(s, 200000.0, 248.21, 200.0)[1]["modo"] == "E3"      # λ < 1,49·√(E/Fy): sem área efetiva
    c = BX.capacidades(s, 200000.0, 248.21, 1000.0, _fator("ASD", None))
    p = {"P": 0.0, "M3": 0.0, "M2": 0.0, "V2": 0.0, "V3": 0.0}
    assert BX.razao_estacao(dict(p, T=0.19 * c["Tc"]), c)[1] == "H1-1b"
    assert BX.razao_estacao(dict(p, T=0.21 * c["Tc"]), c)[1] == "H3-6"


def test_verificar_barra_e_detalhes():
    """verificar_barra da AISC 360 manda o Box/Tube para aisc_tubo_ret; os detalhes trazem torção e classes."""
    s = _sec("torcao", "R")
    est = {"C1": [{"x": 0.0, "P": 0.0, "V2": -15000.0, "V3": 0.0, "T": 15e6, "M2": 0.0, "M3": -30e6}]}
    r = verificar_barra(s, 200000.0, 0.3, 248.21, 2000.0, est, "ASD")
    assert isinstance(r, Resultado) and r.tipo == "H3-6"
    assert r.razao == pytest.approx(SAP["torcao"]["ASD"]["1"]["razao_pmm"], rel=5e-4)
    assert r.detalhes["classe"]["mesa"] == "não compacta" and r.detalhes["Tc"] > 0
    rl = verificar_barra(s, 200000.0, 0.3, 248.21, 2000.0, est, "LRFD")
    assert rl.razao < r.razao


def test_de_projeto_canto_vivo_no_catalogo():
    """Tubo do catálogo (com raio): o SAP2000 dimensiona com A, I, S e Z de canto vivo pelas dimensões."""
    s = _modelo("mistos").secoes["RHS_140_x_80_x_5,4"]
    p = de_projeto(s)
    assert p["Area"] > s["Area"] and p["Z33"] > s["Z33"]
    assert p["Area"] == pytest.approx(140 * 80 - (140 - 10.8) * (80 - 10.8))
