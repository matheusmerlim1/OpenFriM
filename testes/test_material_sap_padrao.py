"""O aço padrão do programa é o do SAP2000 (decisão do usuário, 23/dez: "o SAP é sempre referência").

Valores do A36 como o SAP2000 grava no .$2k (testes/test_sap2000.py, unidades kN, m):
UnitWeight = 76,9729 kN/m³, UnitMass = 7,849 t/m³, E1 = 199 947 978,8 kN/m², U12 = 0,3, A1 = 1,17E-05,
Fy = 248 211,28 kN/m², Fu = 399 896 kN/m²."""
import pytest

from nucleo import materiais as MT
from nucleo import modelador as M
from nucleo.concreto import materiais as CM
from nucleo import guarda_corpo_peso as GCP
from nucleo.otimizacao import variaveis as VAR

SAP_A36 = dict(E=199947.9788, nu=0.3, Fy=248.21128, Fu=399.896)
G_SAP = 9806.65                                       # mm/s²


def test_a36_padrao_igual_ao_sap():
    d = M.MATERIAIS_PADRAO["A36"]
    assert d["gama"] == pytest.approx(7.69729e-5, rel=1e-6)          # N/mm³ = 76,9729 kN/m³
    assert d["gama"] / G_SAP * 1e12 == pytest.approx(7849.0, rel=1e-4)   # kg/m³ = UnitMass 7,849 t/m³
    for k in ("E", "nu", "Fy", "Fu"):
        assert d[k] == pytest.approx(SAP_A36[k], rel=1e-6), k


def test_outros_padroes_em_ksi_como_o_sap():
    ksi = 248.21128 / 36
    esperado = {"A572Gr50": (50, 65), "A992Fy50": (50, 65), "A53GrB": (35, 60), "A500GrB": (42, 58)}
    for nome, (fy, fu) in esperado.items():
        d = M.MATERIAIS_PADRAO[nome]
        assert d["Fy"] == pytest.approx(fy * ksi, rel=1e-6) and d["Fu"] == pytest.approx(fu * ksi, rel=1e-6), nome
        assert d["gama"] == pytest.approx(7.69729e-5) and d["E"] == pytest.approx(199947.9788), nome


def test_biblioteca_e_pesos_sem_material_usam_o_gama_do_sap():
    for nome in M.MATERIAIS_PADRAO:                                   # biblioteca própria = SAP nos nomes do SAP
        mt = MT.procurar(nome)
        assert mt.props()["Fy"] == M.MATERIAIS_PADRAO[nome]["Fy"] and mt.gama == pytest.approx(7.69729e-5)
    assert MT.procurar("A572Gr42").gama == pytest.approx(7.69729e-5)   # demais aços carbono: o mesmo γ
    for g in (MT.GAMA_ACO, GCP.GAMA_ACO, VAR.GAMA_ACO, CM.GAMA_ACO):
        assert g == pytest.approx(7.69729e-5)


def test_modelo_novo_usa_a36_do_sap():
    m = M.novo_modelo()
    assert m.materiais["A36"] == M.MATERIAIS_PADRAO["A36"]
    assert m.materiais["A36"]["gama"] * 1e9 == pytest.approx(76972.9, rel=1e-6)        # N/m³ = 76,9729 kN/m³
