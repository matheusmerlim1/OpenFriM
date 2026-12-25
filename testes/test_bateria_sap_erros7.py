"""Bateria OpenFriM × SAP2000 da caça de erros 7 (testes/bateria_sap_erros7.py: carga trapezoidal parcial e pontual
inclinada, pórtico de U girado com ponto de inserção, recalque e deformação imposta, modificadores de propriedade com
joint offset e liberação) — reações, deslocamentos, esforços nas pontas, λ1–3 e razões AISC 360-16 ASD contra os
valores gravados do SAP2000 26 (bateria_sap_erros7.json; o SAP2000 não é preciso para rodar)."""
import json
from pathlib import Path

import pytest

from testes import bateria_sap_erros7 as B
from testes import bateria_sap_util as BU

SAP = json.loads((Path(__file__).with_name("bateria_sap_erros7.json")).read_text(encoding="utf-8"))
# U (Channel) de catálogo: o acoplamento cortante–torção do SAP2000 26 com JMod ≠ 1 não é o de e nem o de e·√JMod
# (balanço C150X12.2: giro do SAP = e·√JMod, deslocamento = e; pórtico: 10 % na translação) — pendente (25/dez)
PENDENTE = {"portico_u"}


def _caso(nome):
    return pytest.param(nome, marks=pytest.mark.xfail(reason="U de catálogo: acoplamento × SAP2000 pendente",
                                                       strict=True)) if nome in PENDENTE else nome


@pytest.mark.parametrize("nome", [_caso(n) for n in B.CASOS])
def test_igual_ao_sap2000(tmp_path, nome):
    of = BU.resultados_of(B.CASOS[nome](), tmp_path, nome in B.FLAMB)
    chave, dif, onde = BU.pior(of, SAP[nome])
    assert dif < 0.005, f"{nome}: {chave} {dif:.3%} em {onde}"


@pytest.mark.parametrize("nome", [_caso(n) for n in B.RAZOES])
def test_razoes_iguais_ao_sap2000(tmp_path, nome):
    of = {"razoes": BU.razoes_of(B.CASOS[nome](), tmp_path)}
    dif, onde = BU.diferencas(of, SAP[nome])["razao"]
    assert dif < 0.005, f"{nome}: razão {dif:.3%} na barra {onde}"


def test_todos_os_casos_tem_valores_do_sap2000():
    assert set(B.CASOS) <= set(SAP)
    assert all(SAP[c]["lambda"] for c in B.FLAMB) and all(SAP[c]["razoes"] for c in B.RAZOES)
