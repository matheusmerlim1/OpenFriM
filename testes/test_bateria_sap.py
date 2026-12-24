"""Bateria OpenFriM × SAP2000 (r24): modelos pequenos e genéricos de testes/bateria_sap_modelos.py (viga, pórticos
plano e espacial, treliças de U e de cantoneira com pontos de inserção variados, tubos, rótulas e mola de ligação,
barra inclinada, apoio elástico por link, combinação com peso próprio) — reações, deslocamentos, esforços nas pontas
e λ1–3 contra os valores gravados do SAP2000 26 (bateria_sap_valores.json; o SAP2000 não é preciso para rodar).
Diferença de cada grandeza relativa ao maior valor absoluto dela no modelo (bateria_sap_util.diferencas).

Pendentes (decisão do usuário), marcados aqui:
- U do catálogo (o .$2k leva JMod ≈ 1,31 para o SAP2000 ter o J tabelado): o SAP2000 26 aplica os modificadores ao
  acoplamento cortante × torção do centro de cisalhamento de um jeito próprio (giro × √(JMod/A2Mod), flecha não) que
  o elemento do programa não reproduz sem área de cortante negativa → xfail. O mesmo modelo com U paramétrico bate;
- trecho rígido do ponto de inserção com 30 × (decisão pendente desde a r23): cantoneira no ponto 1 até 0,74 %;
- razões: tubo e U paramétrico iguais ao SAP2000; perfil I do catálogo 1–7 % abaixo (o SAP2000 dimensiona com as
  propriedades que recalcula pelas dimensões — J, Z, S sem raio —; os modificadores só valem na análise) e
  cantoneira simples com outra conta — fora deste teste até a decisão."""
import json
from pathlib import Path

import pytest

from testes import bateria_sap_modelos as BM
from testes import bateria_sap_util as BU

SAP = json.loads((Path(__file__).with_name("bateria_sap_valores.json")).read_text(encoding="utf-8"))
TOL = {"trelica_l_1": 0.01, "releases_mola": 0.006}
PENDENTE_U_CATALOGO = ("trelica_u_1_7", "trelica_u_10_10", "trelica_u_2_8")


def _casos():
    for nome in BM.CASOS:
        marcas = []
        if nome in PENDENTE_U_CATALOGO:
            marcas.append(pytest.mark.xfail(strict=True, reason="U com JMod: acoplamento do SAP2000 (pendente)"))
        if BM.MOTOR.get(nome) == "opensees":
            from nucleo import opensees as O
            marcas.append(pytest.mark.skipif(not O.OPENSEES.exists(), reason="OpenSees.exe não instalado"))
        yield pytest.param(nome, marks=marcas)


@pytest.mark.parametrize("nome", list(_casos()))
def test_igual_ao_sap2000(tmp_path, nome):
    of = BU.resultados_of(BM.CASOS[nome](), tmp_path, nome in BM.FLAMB, BM.MOTOR.get(nome, "interno"))
    chave, dif, onde = BU.pior(of, SAP[nome])
    assert dif < TOL.get(nome, 0.005), f"{nome}: {chave} {dif:.3%} em {onde}"


def test_todos_os_casos_tem_valores_do_sap2000():
    assert set(BM.CASOS) <= set(SAP)
    assert all("lambda" in SAP[c] for c in BM.FLAMB)


@pytest.mark.parametrize("nome", ["portico_tubos", "trelica_up_10_10"])
def test_razoes_iguais_ao_sap2000(tmp_path, nome):
    of = {"razoes": BU.razoes_of(BM.CASOS[nome](), tmp_path)}
    dif, onde = BU.diferencas(of, SAP[nome])["razao"]
    assert dif < 0.005, f"{nome}: razão {dif:.3%} na barra {onde}"
