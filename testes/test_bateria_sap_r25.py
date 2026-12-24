"""Bateria OpenFriM × SAP2000, casos novos da r25 (testes/bateria_sap_modelos_r25.py: pórtico com flambagem lateral
da viga, balanço e pórtico espacial de tubo retangular, viga W com flexão biaxial e compressão, balanço de tubo
circular com flexão biaxial, compressão e torção) — reações, deslocamentos, esforços nas pontas, λ1–3 e razões AISC
360-16 ASD contra os valores gravados do SAP2000 26 (bateria_sap_valores.json; o SAP2000 não é preciso para rodar)."""
import json
from pathlib import Path

import pytest

from testes import bateria_sap_modelos_r25 as B
from testes import bateria_sap_util as BU

SAP = json.loads((Path(__file__).with_name("bateria_sap_valores.json")).read_text(encoding="utf-8"))


@pytest.mark.parametrize("nome", list(B.CASOS))
def test_igual_ao_sap2000(tmp_path, nome):
    of = BU.resultados_of(B.CASOS[nome](), tmp_path, nome in B.FLAMB)
    chave, dif, onde = BU.pior(of, SAP[nome])
    assert dif < 0.005, f"{nome}: {chave} {dif:.3%} em {onde}"


def test_todos_os_casos_tem_valores_do_sap2000():
    assert set(B.CASOS) <= set(SAP)
    assert all("lambda" in SAP[c] for c in B.FLAMB) and all("razoes" in SAP[c] for c in B.RAZOES)


@pytest.mark.parametrize("nome", list(B.RAZOES))
def test_razoes_iguais_ao_sap2000(tmp_path, nome):
    of = {"razoes": BU.razoes_of(B.CASOS[nome](), tmp_path)}
    dif, onde = BU.diferencas(of, SAP[nome])["razao"]
    assert dif < 0.005, f"{nome}: razão {dif:.3%} na barra {onde}"
