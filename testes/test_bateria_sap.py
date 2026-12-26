"""Bateria OpenFriM × SAP2000 (r24): modelos pequenos e genéricos de testes/bateria_sap_modelos.py (viga, pórticos
plano e espacial, treliças de U e de cantoneira com pontos de inserção variados, tubos, rótulas e mola de ligação,
barra inclinada, apoio elástico por link, combinação com peso próprio) — reações, deslocamentos, esforços nas pontas
e λ1–3 contra os valores gravados do SAP2000 26 (bateria_sap_valores.json; o SAP2000 não é preciso para rodar).
Diferença de cada grandeza relativa ao maior valor absoluto dela no modelo (bateria_sap_util.diferencas).

Pendentes (decisão do usuário), marcados aqui:
- U do catálogo (JMod ≈ 1,31): acoplamento cortante × torção como o SAP2000 desde a erros-8
  (test_erro_acoplamento_u_jmod); com ponto de inserção fora do centroide (1_7, 2_8) sobra até 0,86 % na torção
  e no V2 — a tolerância de 1 % é a do trecho rígido abaixo;
- trecho rígido do ponto de inserção com 30 × (decisão pendente desde a r23): cantoneira no ponto 1 até 0,74 %;
- razões (todas as de BM.RAZOES): iguais ao SAP2000 desde a r24 — perfil fora da biblioteca AISC dimensionado com as
  propriedades recalculadas pelas dimensões, Cb/H1.2/H1.3 como o SAP2000 (testes/test_razoes_sap.py) e cantoneira
  simples sem a E5, com flexo-torção, eixos w/z do SAP2000 e H2-1; resta na cantoneira o Mc do eixo maior (FLT),
  até 2 % abaixo do SAP2000 (o SAP2000 relata Cb = 1 e usa outro Mcr — pendente)."""
import json
from pathlib import Path

import pytest

from testes import bateria_sap_modelos as BM
from testes import bateria_sap_util as BU

SAP = json.loads((Path(__file__).with_name("bateria_sap_valores.json")).read_text(encoding="utf-8"))
# trelica_u_*: C100X10.8/C75X6.1 com outro nome (fora da biblioteca) — desde a erros-10 pelas dimensões, como o SAP2000;
# valores do SAP2000 refeitos sem modificadores (25/dez)
TOL = {"trelica_l_1": 0.01, "releases_mola": 0.006, "trelica_u_1_7": 0.01, "trelica_u_2_8": 0.01}


def _casos():
    for nome in BM.CASOS:
        marcas = []
        if BM.MOTOR.get(nome) == "opensees":
            from nucleo import opensees as O
            marcas.append(pytest.mark.skipif(not O.OPENSEES.exists(), reason="OpenSees.exe não instalado"))
        yield pytest.param(nome, marks=marcas)


@pytest.mark.parametrize("nome", list(_casos()))
def test_igual_ao_sap2000(tmp_path, nome):
    of = BU.resultados_of(BM.CASOS[nome](), tmp_path, nome in BM.FLAMB, BM.MOTOR.get(nome, "interno"))
    chave, dif, onde = BU.pior(of, SAP[nome])
    assert dif < TOL.get(nome, 0.005), f"{nome}: {chave} {dif:.3%} em {onde}"


def test_releases_mola_no_solver_interno(tmp_path):
    """erros-16: a mola na ponta da barra também no solver interno (nucleo/solver_molas_ponta) — antes só OpenSees."""
    of = BU.resultados_of(BM.CASOS["releases_mola"](), tmp_path, "releases_mola" in BM.FLAMB, "interno")
    chave, dif, onde = BU.pior(of, SAP["releases_mola"])
    assert dif < TOL["releases_mola"], f"releases_mola (interno): {chave} {dif:.3%} em {onde}"


def test_todos_os_casos_tem_valores_do_sap2000():
    assert set(BM.CASOS) <= set(SAP)
    assert all("lambda" in SAP[c] for c in BM.FLAMB)


@pytest.mark.parametrize("nome", list(BM.RAZOES))
def test_razoes_iguais_ao_sap2000(tmp_path, nome):
    of = {"razoes": BU.razoes_of(BM.CASOS[nome](), tmp_path)}
    dif, onde = BU.diferencas(of, SAP[nome])["razao"]
    assert dif < 0.005, f"{nome}: razão {dif:.3%} na barra {onde}"
