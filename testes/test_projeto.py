"""Núcleo da interface: modelo SAP2000 pequeno gravado no teste → OpenSees / solver interno → AISC."""
from pathlib import Path

import numpy as np
import pytest

from nucleo.projeto import Projeto, opensees_disponivel

S2K = """File test.$2k

TABLE:  "PROGRAM CONTROL"
   ProgramName=SAP2000   Version=24.0.0   CurrUnits="N, mm, C"

TABLE:  "JOINT COORDINATES"
   Joint=1   CoordSys=GLOBAL   CoordType=Cartesian   XorR=0   Y=0   Z=0
   Joint=2   CoordSys=GLOBAL   CoordType=Cartesian   XorR=0   Y=0   Z=3000
   Joint=3   CoordSys=GLOBAL   CoordType=Cartesian   XorR=2000   Y=0   Z=3000

TABLE:  "JOINT RESTRAINT ASSIGNMENTS"
   Joint=1   U1=Yes   U2=Yes   U3=Yes   R1=Yes   R2=Yes   R3=Yes

TABLE:  "MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES"
   Material=A36   UnitWeight=7.849E-05   E1=200000   U12=0.3

TABLE:  "MATERIAL PROPERTIES 03A - STEEL DATA"
   Material=A36   Fy=250   Fu=400

TABLE:  "FRAME SECTION PROPERTIES 01 - GENERAL"
   SectionName=W150X29.8   Material=A36   Shape="I/Wide Flange"   t3=157   t2=153   tf=9.3   tw=6.6   t2b=153   tfb=9.3   Area=3790   TorsConst=91767   I33=17200000   I22=5560000   AS2=1036   AS3=2372   S33Top=216548   S33Bot=216548   S22Left=72611   S22Right=72611   Cw=30276592103   Z33=248000   Z22=111000   R33=67.4   R22=38.3

TABLE:  "CONNECTIVITY - FRAME"
   Frame=1   JointI=1   JointJ=2   IsCurved=No
   Frame=2   JointI=2   JointJ=3   IsCurved=No

TABLE:  "FRAME SECTION ASSIGNMENTS"
   Frame=1   AutoSelect=N.A.   AnalSect=W150X29.8   MatProp=Default
   Frame=2   AutoSelect=N.A.   AnalSect=W150X29.8   MatProp=Default

TABLE:  "LOAD PATTERN DEFINITIONS"
   LoadPat=DEAD   DesignType=Dead   SelfWtMult=0
   LoadPat=LIVE   DesignType=Live   SelfWtMult=0

TABLE:  "JOINT LOADS - FORCE"
   Joint=3   LoadPat=LIVE   CoordSys=GLOBAL   F1=0   F2=0   F3=-5000   M1=0   M2=0   M3=0

TABLE:  "FRAME LOADS - DISTRIBUTED"
   Frame=2   LoadPat=DEAD   CoordSys=GLOBAL   Type=Force   Dir=Gravity   DistType=RelDist   RelDistA=0   RelDistB=1   AbsDistA=0   AbsDistB=2000   FOverLA=1   FOverLB=1

TABLE:  "COMBINATION DEFINITIONS"
   ComboName=C1   ComboType="Linear Add"   AutoDesign=No   CaseType="Linear Static"   CaseName=DEAD   ScaleFactor=1   SteelDesign=Strength
   ComboName=C1   CaseType="Linear Static"   CaseName=LIVE   ScaleFactor=1

END TABLE DATA
"""


@pytest.fixture
def proj(tmp_path):
    arq = tmp_path / "portico.$2k"
    arq.write_text(S2K, encoding="utf-8")
    return Projeto.abrir(arq, tmp_path / "trab")


def test_geometria_em_eixos_sap(proj):
    g = proj.geometria()
    assert g["pontos"][:, 2].max() == pytest.approx(3000.0)        # Z vertical, como no SAP2000
    assert g["pontos"][:, 0].max() == pytest.approx(2000.0)
    assert set(g["barra"]) == {1, 2}
    assert len(g["apoios"]) == 1


def test_interno_reacao_e_momento(proj):
    rod = proj.rodar("C1", "1a", "interno")
    reac = proj.reacoes(rod)[0]
    assert reac["F3"] == pytest.approx(5.0 + 2.0, rel=1e-6)             # kN: 5 kN + 1 N/mm × 2 m
    base = proj.esforcos_barra(rod, 1)[0]
    assert abs(base["M3"]) + abs(base["M2"]) == pytest.approx(5.0 * 2.0 + 2.0 * 1.0, rel=1e-3)


@pytest.mark.skipif(not opensees_disponivel(), reason="OpenSees.exe não instalado")
def test_opensees_igual_ao_interno(proj):
    a = proj.rodar("C1", "1a", "opensees")
    b = proj.rodar("C1", "1a", "interno")
    assert np.allclose(a.final.desloc, b.final.desloc, rtol=1e-5, atol=1e-8)


def test_interno_flambagem_no_formato_do_opensees(proj):
    rod = proj.rodar("C1", "flamb", "interno")
    lam, phi = rod.modos[0]
    assert lam == rod.final.fator_carga > 1 and phi.shape == (len(proj.malha("C1")[0].nos), 6)


def test_interno_recusa_inelastica(proj):
    with pytest.raises(ValueError):
        proj.rodar("C1", "inel2", "interno")


@pytest.mark.skipif(not opensees_disponivel(), reason="OpenSees.exe não instalado")
def test_flambagem_opensees_pilar_eixo_fraco(proj):
    """Pilar engastado e livre (K = 2), eixo fraco: Pcr = π²·E·I22/(2L)² = 305 kN; compressão 7 kN → λ = 43,6."""
    pcr = np.pi ** 2 * 200000.0 * 5560000.0 / (2 * 3000.0) ** 2
    lam = proj.rodar("C1", "flamb", "opensees").modos[0][0]
    assert lam == pytest.approx(pcr / 7000.0, rel=0.02)


@pytest.mark.skipif(not opensees_disponivel(), reason="OpenSees.exe não instalado")
def test_flambagem_opensees_modos_por_no(proj):
    rod = proj.rodar("C1", "flamb", "opensees")
    lam, phi = rod.modos[0]
    assert lam > 1 and phi.shape == (len(proj.malha("C1")[0].nos), 6)
    assert not (proj.pasta_trabalho / "trabalho" / "C1 - flamb.out.K").exists()     # apagado depois de lido


def test_aisc(proj):
    r = proj.verificar_aisc("1a", motor="interno")
    assert set(r) == {1, 2} and 0 < r[1]["razao"] < 1 and r[1]["metodo"] in ("ASD", "LRFD")


def test_secao_sem_cw_nem_top_bot():
    """.$2k de outras versões do SAP: S33 único e sem Cw (KeyError / divisão por zero, 08/dez)."""
    from nucleo.normas.aisc360_16 import Secao
    s = {"SectionName": "W", "Shape": "I/Wide Flange", "t3": 157.0, "t2": 153.0, "tf": 9.3, "tw": 6.6,
         "Area": 3759.0, "I33": 1.7e7, "I22": 5.55e6, "TorsConst": 91767.0, "S33": 216548.0, "S22": 72611.0,
         "Z33": 241767.0, "Z22": 110359.0}
    sec = Secao.do_sap(s)
    assert sec.Sx == 216548.0 and sec.Cw == pytest.approx(3.03e10, rel=0.01)


def test_flambagem_solver_interno_pilar(proj):
    from nucleo.solver import flambagem_elastica
    lam, _ = flambagem_elastica(proj.malha("C1")[0])
    pcr = np.pi ** 2 * 200000.0 * 5560000.0 / (2 * 3000.0) ** 2
    assert lam[0] == pytest.approx(pcr / 7000.0, rel=0.02)


def test_caminho_relativo_vira_absoluto(tmp_path, monkeypatch):
    """Regressão (08/dez): exe chamado com caminho relativo → o .tcl gravava a saída num caminho relativo à pasta de
    trabalho do OpenSees ('couldn't open ... .out'). Arquivo e pasta de trabalho têm de ser absolutos."""
    (tmp_path / "m.$2k").write_text(S2K, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    p = Projeto.abrir("m.$2k", "trab")
    assert p.arquivo.is_absolute() and p.pasta_trabalho.is_absolute()
    assert p.pasta_trabalho == tmp_path / "trab"
