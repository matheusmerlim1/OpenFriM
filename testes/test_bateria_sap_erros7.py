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
# U (Channel) de catálogo fora da biblioteca do SAP2000 (aqui com o nome "U"): análise igual desde a erros-8
# (acoplamento com JMod, test_erro_acoplamento_u_jmod); a RAZÃO não — o SAP2000 dimensiona pelas dimensões (I22
# +23 %) e o programa pelo catálogo (props_sap.de_projeto; U de mesa inclinada → decisão do usuário): 1,375 × 1,245
PENDENTE = {"portico_u"}


def _caso(nome, pend=()):
    return pytest.param(nome, marks=pytest.mark.xfail(reason="U fora da biblioteca: dimensionado pelo catálogo",
                                                       strict=True)) if nome in pend else nome


@pytest.mark.parametrize("nome", list(B.CASOS))
def test_igual_ao_sap2000(tmp_path, nome):
    of = BU.resultados_of(B.CASOS[nome](), tmp_path, nome in B.FLAMB)
    chave, dif, onde = BU.pior(of, SAP[nome])
    assert dif < 0.005, f"{nome}: {chave} {dif:.3%} em {onde}"


@pytest.mark.parametrize("nome", [_caso(n, PENDENTE) for n in B.RAZOES])
def test_razoes_iguais_ao_sap2000(tmp_path, nome):
    of = {"razoes": BU.razoes_of(B.CASOS[nome](), tmp_path)}
    dif, onde = BU.diferencas(of, SAP[nome])["razao"]
    assert dif < 0.005, f"{nome}: razão {dif:.3%} na barra {onde}"


def test_todos_os_casos_tem_valores_do_sap2000():
    assert set(B.CASOS) <= set(SAP)
    assert all(SAP[c]["lambda"] for c in B.FLAMB) and all(SAP[c]["razoes"] for c in B.RAZOES)
