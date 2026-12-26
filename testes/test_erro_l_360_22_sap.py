"""Erros-12 (25/dez): cantoneira simples pela AISC 360-22 como o SAP2000 26 — a razão da treliça de L da bateria
erros-11 saía 7,4 % ABAIXO da do SAP2000 (contra a segurança): o momento resistente no eixo principal maior do
SAP2000 na 360-22 é ≈ 0,65–0,70 × o da 360-16. Medido (erro_l_360_22_sap.json; Mc de 6 barras com Cb diferentes):
abas iguais, F10-2/F10-3 com Mcr = 0,46·E·b²·t²·Cb/Lb e My = Fy × o módulo elástico do eixo GEOMÉTRICO (S33); a
F10-1 continua 1,5·My principal; Cb ≤ 1,5. A 360-16 não muda (o SAP2000 usa a F10-4 e 1,5·My principal).
O Cb do SAP2000 (antes diferente em ~1/3 das barras) sai do M3 do eixo geométrico: erros-18, test_erro_cb_cantoneira_360_22."""
import json
from pathlib import Path

import pytest

from testes import bateria_sap_erros11 as B

SAP = json.loads(Path(__file__).with_name("erro_l_360_22_sap.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def res(tmp_path_factory):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    t = tmp_path_factory.mktemp("l22")
    pj = Projeto.abrir(escrever_s2k(B.CASOS["trelica_l"](), t / "m.$2k"), t / "p")
    out = {}
    for norma in ("AISC 360-22", "AISC 360-16"):
        r = pj.verificar_aisc("1a", motor="interno", norma=norma, metodo="ASD", combos=["C1"])
        out[norma] = {pj.sap.nome_barra(f): x for f, x in r.items() if x.get("razao") is not None}
    return out


def test_mc_eixo_maior_igual_ao_sap2000_com_o_mesmo_cb(res):
    n = 0
    for b, s in SAP["AISC 360-22"].items():
        d = res["AISC 360-22"][b]["detalhes"]
        if abs(d["Cb"] - s["Cb"]) < 1e-3:                       # mesmo Cb: o mesmo Mc
            assert d["Mcx"] == pytest.approx(s["Mc"], rel=2e-3), b
            n += 1
    assert n >= 20


@pytest.mark.parametrize("norma,tol", [("AISC 360-22", 0.004), ("AISC 360-16", 0.006)])
def test_razoes_iguais_ao_sap2000(res, norma, tol):
    sap = {b: v["razao"] for b, v in SAP[norma].items()}
    dif, onde = B.pior({b: float(x["razao"]) for b, x in res[norma].items()}, sap)
    assert dif < tol, f"{norma}: {dif:.3%} na barra {onde}"


def test_360_22_menor_que_360_16_no_eixo_maior(res):
    for b in ("1", "4"):
        r = res["AISC 360-22"][b]["detalhes"]["Mcx"] / res["AISC 360-16"][b]["detalhes"]["Mcx"]
        assert 0.6 < r < 0.72, (b, r)
