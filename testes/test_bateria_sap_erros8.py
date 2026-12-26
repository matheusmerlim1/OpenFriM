"""Bateria OpenFriM × SAP2000 da caça de erros 8 (testes/bateria_sap_erros8.py: pórtico de UPE200 fora da biblioteca,
treliça de dupla cantoneira, pórtico de tubo circular) — reações, deslocamentos, esforços nas pontas, λ1–3 e razões
AISC 360-16 ASD contra os valores gravados do SAP2000 26 (bateria_sap_erros8.json; o SAP2000 não é preciso).

A treliça de 2L só passou a bater depois de o .$2k levar a largura de uma cantoneira (SngAngWid): sem ela o SAP2000
26 lia t2 = dis e a 2L ficava com metade da área (deslocamentos 52 %, λ ÷ 3, razões × 8)."""
import json
from pathlib import Path

import pytest

from testes import bateria_sap_erros8 as B
from testes import bateria_sap_util as BU

SAP = json.loads((Path(__file__).with_name("bateria_sap_erros8.json")).read_text(encoding="utf-8"))
# (portico_upe passou na erros-10: U fora da biblioteca com as propriedades das dimensões, como o SAP2000 —
#  props_sap.u_pelas_dimensoes; valores do SAP2000 refeitos sem modificadores; trelica_2l passou na erros-10: 2L com
#  as abas horizontais em cima como o SAP2000 — test_erro_2l_como_sap)
PENDENTE: dict = {}


def _razao(nome):
    return pytest.param(nome, marks=pytest.mark.xfail(reason=PENDENTE[nome], strict=True)) if nome in PENDENTE \
        else nome


@pytest.mark.parametrize("nome", list(B.CASOS))
def test_igual_ao_sap2000(tmp_path, nome):
    of = BU.resultados_of(B.CASOS[nome](), tmp_path, nome in B.FLAMB)
    chave, dif, onde = BU.pior(of, SAP[nome])
    assert dif < 0.005, f"{nome}: {chave} {dif:.3%} em {onde}"


@pytest.mark.parametrize("nome", [_razao(n) for n in B.RAZOES])
def test_razoes_iguais_ao_sap2000(tmp_path, nome):
    of = {"razoes": BU.razoes_of(B.CASOS[nome](), tmp_path)}
    dif, onde = BU.diferencas(of, SAP[nome])["razao"]
    assert dif < 0.005, f"{nome}: razão {dif:.3%} na barra {onde}"


def test_2l_leva_a_largura_de_uma_cantoneira():
    from nucleo.edicao.exportar_sap import secao_para_sap
    s = B.trelica_2l().secoes["BS"]
    assert secao_para_sap("BS", s)["SngAngWid"] == pytest.approx((s["t2"] - s["dis"]) / 2)
    assert secao_para_sap("BS", s)["SngAngWid"] == pytest.approx(50.8)


def test_todos_os_casos_tem_valores_do_sap2000():
    assert set(B.CASOS) <= set(SAP)
    assert all(SAP[c]["lambda"] for c in B.FLAMB) and all(SAP[c]["razoes"] for c in B.RAZOES)
