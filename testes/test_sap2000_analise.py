"""SAP2000 (continuação): cantoneira nos eixos principais, joint offset, recalque/deformação imposta,
referência quebrada e barra sem seção."""

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.conversor_sap import ler_sap


CANTONEIRA = '''TABLE:  "PROGRAM CONTROL"
   ProgramName=SAP2000   Version=26.3.0   CurrUnits="N, mm, C"
TABLE:  "JOINT COORDINATES"
   Joint=1   CoordSys=GLOBAL   CoordType=Cartesian   XorR=0   Y=0   Z=0
   Joint=2   CoordSys=GLOBAL   CoordType=Cartesian   XorR=1000   Y=0   Z=0
TABLE:  "JOINT RESTRAINT ASSIGNMENTS"
   Joint=1   U1=Yes   U2=Yes   U3=Yes   R1=Yes   R2=Yes   R3=Yes
TABLE:  "MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES"
   Material=A36   UnitWeight=0   UnitMass=0   E1=200000   G12=76923,08   U12=0,3   A1=1,17E-05
TABLE:  "MATERIAL PROPERTIES 03A - STEEL DATA"
   Material=A36   Fy=250   Fu=400   EffFy=275   EffFu=440
TABLE:  "FRAME SECTION PROPERTIES 01 - GENERAL"
   SectionName=L76   Material=A36   Shape=Angle   t3=76,2   t2=76,2   tf=6,35   tw=6,35   Area=929   TorsConst=13000 _
        I33=512000   I22=512000   I23=304389,385   Z33=16700   Z22=16700   CGOffset3=16,9   CGOffset2=-16,9
TABLE:  "CONNECTIVITY - FRAME"
   Frame=1   JointI=1   JointJ=2   IsCurved=No
TABLE:  "FRAME SECTION ASSIGNMENTS"
   Frame=1   AnalSect=L76   MatProp=Default
TABLE:  "FRAME INSERTION POINT ASSIGNMENTS"
   Frame=1   CardinalPt=%s   CoordSys=Local   JtOffsetXI=0   JtOffsetYI=%s   JtOffsetZI=0   JtOffsetXJ=0   JtOffsetYJ=%s _
        JtOffsetZJ=0   Mirror2=No   Mirror3=No   Transform=Yes
TABLE:  "LOAD PATTERN DEFINITIONS"
   LoadPat=P   DesignType=Other   SelfWtMult=0
TABLE:  "JOINT LOADS - FORCE"
   Joint=2   LoadPat=P   CoordSys=GLOBAL   F1=0   F2=0   F3=-1000   M1=0   M2=0   M3=0
END TABLE DATA
'''


def test_cantoneira_flexiona_nos_eixos_principais_como_o_sap2000(tmp_path):
    """Regressão (modelo real, dez): o SAP2000 usa o produto de inércia I23 da cantoneira — balanço de L76X76X6.4
    com carga vertical dá flecha lateral (SAP2000 26: U2 = −2,83 mm para U3 = −4,87 mm); o programa ignorava I23
    (U2 = 0). Resultado conferido com a flexão oblíqua: δ = PL³/3E · (I22, −I23)/(I22·I33 − I23²)."""
    from nucleo.projeto import Projeto
    arq = tmp_path / "l.$2k"
    arq.write_text(CANTONEIRA % (10, 0, 0), encoding="utf-8")
    pj = Projeto.abrir(arq, tmp_path / "t")
    rod = pj.rodar("P", "1a", motor="interno")
    u = {r["Joint"]: r for r in pj.deslocamentos_juntas(rod)}[2]
    I, I23, c = 512000.0, 304389.385, 1000.0 * 1000.0 ** 3 / (3 * 200000.0)
    D = I * I - I23 ** 2
    assert u["U3"] == pytest.approx(-c * I / D, rel=1e-3)
    assert u["U2"] == pytest.approx(-c * I23 / D, rel=1e-3)        # local 3 = −Y global
    # esforços de volta nos eixos 2-3 do SAP2000: só M3 (carga em −2), M2 = 0
    e = [r for r in pj.esforcos(rod) if r["Frame"] == 1 and r["Station"] == 0][0]
    assert e["M2"] == pytest.approx(0, abs=1e-6) and abs(e["M3"]) == pytest.approx(1.0, rel=1e-6)


def test_joint_offset_e_centroide_da_cantoneira(tmp_path):
    """Regressão: o SAP2000 grava JtOffsetXI/YI/ZI (o programa procurava JtOffset1I e ignorava os −133,5 mm das
    cantoneiras do modelo real); ponto cardinal de cantoneira usa CGOffset2/3 (centroide fora do centro da caixa)."""
    from nucleo.conversor_sap import _offset_cardinal, deslocamentos_no
    arq = tmp_path / "l.$2k"
    arq.write_text(CANTONEIRA % (2, -133.5, -133.5), encoding="utf-8")
    m = ler_sap(arq)
    oi, oj = deslocamentos_no(m, 1)
    e1, e2, e3 = m.eixos(1)
    assert np.allclose(oi, -133.5 * e2) and np.allclose(oj, -133.5 * e2)
    card = _offset_cardinal(2, m.secoes["L76"], e2, e3)
    assert np.allclose(card, (76.2 / 2 - 16.9) * e2 + 16.9 * e3)      # nó no meio da base → centroide
    assert not any("joint offsets" in a for a in m.avisos)


BIENGASTADA = '''TABLE:  "PROGRAM CONTROL"
   ProgramName=SAP2000   Version=26.3.0   CurrUnits="N, mm, C"
TABLE:  "JOINT COORDINATES"
   Joint=1   CoordSys=GLOBAL   CoordType=Cartesian   XorR=0   Y=0   Z=0
   Joint=2   CoordSys=GLOBAL   CoordType=Cartesian   XorR=4000   Y=0   Z=0
   Joint=3   CoordSys=GLOBAL   CoordType=Cartesian   XorR=4000   Y=0   Z=0
TABLE:  "JOINT RESTRAINT ASSIGNMENTS"
   Joint=1   U1=Yes   U2=Yes   U3=Yes   R1=Yes   R2=Yes   R3=Yes
   Joint=2   U1=Yes   U2=Yes   U3=Yes   R1=Yes   R2=Yes   R3=Yes
TABLE:  "MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES"
   Material=AC   UnitWeight=0   UnitMass=0   E1=200000   G12=76923,08   U12=0,3   A1=1,17E-05
TABLE:  "MATERIAL PROPERTIES 03A - STEEL DATA"
   Material=AC   Fy=250   Fu=400   EffFy=275   EffFu=440
TABLE:  "FRAME SECTION PROPERTIES 01 - GENERAL"
   SectionName=T   Material=AC   Shape=Tee   t3=100   t2=100   tf=10   tw=10   Area=1900   TorsConst=60000 _
        I33=1800000   I22=850000   Z33=30000   Z22=20000
TABLE:  "CONNECTIVITY - FRAME"
   Frame=1   JointI=1   JointJ=2   IsCurved=No
TABLE:  "FRAME SECTION ASSIGNMENTS"
   Frame=1   AnalSect=T   MatProp=Default
TABLE:  "LOAD PATTERN DEFINITIONS"
   LoadPat=REC   DesignType=Other   SelfWtMult=0
   LoadPat=TEMP   DesignType=Temperature   SelfWtMult=0
TABLE:  "JOINT LOADS - GROUND DISPLACEMENT"
   Joint=2   LoadPat=REC   CoordSys=GLOBAL   U1=0   U2=0   U3=-10   R1=0   R2=0   R3=0
   Joint=3   LoadPat=REC   CoordSys=GLOBAL   U1=0   U2=0   U3=-5   R1=0   R2=0   R3=0
TABLE:  "FRAME LOADS - STRAIN"
   Frame=1   LoadPat=TEMP   Component=Strain11   Strain=0,0005   JtPattern=None
TABLE:  "FRAME TENSION AND COMPRESSION LIMITS"
   Frame=1   TensLimit=No   CompLimit=Yes   Compression=0
END TABLE DATA
'''


def test_recalque_e_deformacao_imposta(tmp_path):
    """Verificação da leitura (09/dez): 8 arquivos reais têm recalque de apoio (JOINT LOADS - GROUND DISPLACEMENT) e 2
    têm deformação imposta (FRAME LOADS - STRAIN) — eram ignorados sem aviso. Biengastada: recalque δ no apoio J →
    V = 12EIδ/L³, M = 6EIδ/L²; ε imposta → N = −EAε."""
    from nucleo.projeto import Projeto
    arq = tmp_path / "b.$2k"
    arq.write_text(BIENGASTADA, encoding="utf-8")
    pj = Projeto.abrir(arq, tmp_path / "t")
    m = pj.sap
    assert any("coincidentes" in a and "2=3" in a for a in m.avisos)          # nó 3 em cima do 2, solto
    assert any("sem apoio ignorado" in a for a in m.avisos)                   # recalque no nó 3 (sem apoio)
    assert not any("SEM verificação" in a for a in m.avisos)      # erros-33: o T é verificado pela AISC 360
    assert [b.get("limite") for b in m.barras.values()] == [(None, 0.0)]     # erros-42: lido (era só aviso)
    E, I, A, L, d = 200000.0, 1800000.0, 1900.0, 4000.0, 10.0
    for motor in ("interno",):
        rod = pj.rodar("REC", "1a", motor=motor)
        R = {r["Joint"]: r for r in pj.reacoes(rod)}
        assert R[2]["F3"] * 1e3 == pytest.approx(-12 * E * I * d / L ** 3, rel=1e-6)    # apoio puxa a viga para baixo
        assert abs(R[1]["M2"]) * 1e6 == pytest.approx(6 * E * I * d / L ** 2, rel=1e-6)
        rod = pj.rodar("REC", "2a", motor=motor)                                       # 2ª ordem também
        assert {r["Joint"]: r for r in pj.reacoes(rod)}[2]["F3"] * 1e3 == pytest.approx(-12 * E * I * d / L ** 3, rel=1e-3)
        rod = pj.rodar("TEMP", "1a", motor=motor)
        P = [r["P"] for r in pj.esforcos(rod) if r["Frame"] == 1]
        assert P[0] * 1e3 == pytest.approx(-E * A * 0.0005, rel=1e-6) and P[-1] == pytest.approx(P[0])
    # volta ao arquivo sem perder
    m2 = ler_sap(M.escrever_s2k(m, tmp_path / "ida_volta.$2k"))
    assert [(j, U.tolist()) for j, U in m2.padroes["REC"].recalques] == [(2, [0, 0, -10, 0, 0, 0])]
    assert m2.padroes["TEMP"].deformacoes == [(1, 0.0005)]


def test_referencia_quebrada_da_erro_claro(tmp_path):
    arq = tmp_path / "x.$2k"
    arq.write_text(BIENGASTADA.replace("AnalSect=T ", "AnalSect=W999 "), encoding="utf-8")
    with pytest.raises(ValueError, match="W999"):
        ler_sap(arq)
    arq.write_text(BIENGASTADA.replace("JointJ=2", "JointJ=99"), encoding="utf-8")
    with pytest.raises(ValueError, match="99"):
        ler_sap(arq)


def test_recalque_no_opensees(tmp_path):
    """OpenSees: recalque por 'sp' no padrão (constraints Transformation — Plain só aceita restrição homogênea)."""
    from nucleo.projeto import Projeto, opensees_disponivel
    if not opensees_disponivel():
        pytest.skip("OpenSees.exe não instalado")
    arq = tmp_path / "b.$2k"
    arq.write_text(BIENGASTADA, encoding="utf-8")
    pj = Projeto.abrir(arq, tmp_path / "t")
    rod = pj.rodar("REC", "1a", motor="opensees")
    R = {r["Joint"]: r for r in pj.reacoes(rod)}
    assert R[2]["F3"] * 1e3 == pytest.approx(-12 * 200000.0 * 1800000.0 * 10 / 4000.0 ** 3, rel=1e-6)


def test_barra_com_secao_none_sai_da_analise(tmp_path):
    """Ida e volta dos 106 arquivos reais (09/dez): 9 têm barras com AnalSect=None (objeto sem propriedade, que o SAP2000
    não analisa) e a checagem nova de seção inexistente recusava o arquivo. Agora a barra sai do modelo com aviso,
    junto com as cargas, deformações e grupos dela."""
    txt = BIENGASTADA.replace(
        '   Frame=1   JointI=1   JointJ=2   IsCurved=No\n',
        '   Frame=1   JointI=1   JointJ=2   IsCurved=No\n   Frame=2   JointI=2   JointJ=3   IsCurved=No\n').replace(
        '   Frame=1   AnalSect=T   MatProp=Default\n',
        '   Frame=1   AnalSect=T   MatProp=Default\n   Frame=2   AnalSect=None   MatProp=Default\n').replace(
        '   Frame=1   LoadPat=TEMP   Component=Strain11   Strain=0,0005   JtPattern=None\n',
        '   Frame=1   LoadPat=TEMP   Component=Strain11   Strain=0,0005   JtPattern=None\n'
        '   Frame=2   LoadPat=TEMP   Component=Strain11   Strain=0,001   JtPattern=None\n')
    arq = tmp_path / "n.$2k"
    arq.write_text(txt, encoding="utf-8")
    m = ler_sap(arq)
    assert list(m.barras) == [1]
    assert any("seção None" in a and "2" in a for a in m.avisos)
    assert [f for f, _ in m.padroes["TEMP"].deformacoes] == [1]
    # e continua analisável
    from nucleo.projeto import Projeto
    pj = Projeto.abrir(arq, tmp_path / "t")
    assert pj.reacoes(pj.rodar("TEMP", "1a", motor="interno"))
