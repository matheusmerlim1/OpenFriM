"""Carga distribuída LINEAR (triangular) num elemento: antes o OpenFriM trocava a carga de cada elemento da malha
(500 mm) pela média uniforme — resultante certa, ponto de aplicação errado: biengastada de 3 m dava 30,41/44,59 com
V = 4,60/10,40 (×0,1 kN·m/kN). Agora cada elemento leva w̄ + Δw·(ξ − ½) (nucleo.carga_linear) com o engaste exato
de Timoshenko. Referência: SAP2000 26 (20/dez) com a mesma seção, com e sem deformação por cortante (AS2), viga
biengastada e apoiada-engastada; sem cortante = fórmula fechada (q·L²/30, q·L²/20, 3qL/20, 7qL/20)."""
import numpy as np
import pytest

from nucleo import carga_linear as CL
from nucleo.projeto import Projeto

S2K = """File tri.$2k

TABLE:  "PROGRAM CONTROL"
   ProgramName=SAP2000   Version=24.0.0   CurrUnits="N, mm, C"

TABLE:  "JOINT COORDINATES"
   Joint=1   CoordSys=GLOBAL   CoordType=Cartesian   XorR=0   Y=0   Z=0
   Joint=2   CoordSys=GLOBAL   CoordType=Cartesian   XorR=3000   Y=0   Z=0

TABLE:  "JOINT RESTRAINT ASSIGNMENTS"
   Joint=1   U1=Yes   U2=Yes   U3=Yes   R1=Yes   R2=Yes   R3=Yes
   Joint=2   U1=Yes   U2=Yes   U3=Yes   R1=Yes   R2=Yes   R3=Yes

TABLE:  "MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES"
   Material=A36   UnitWeight=7.849E-05   E1=200000   U12=0.3

TABLE:  "MATERIAL PROPERTIES 03A - STEEL DATA"
   Material=A36   Fy=250   Fu=400

TABLE:  "FRAME SECTION PROPERTIES 01 - GENERAL"
     SectionName=W150X29.8   Material=A36   Shape="I/Wide Flange"   t3=157   t2=153   tf=9.3   tw=6.6 _
     t2b=153   tfb=9.3   Area=3790   TorsConst=91767   I33=17200000   I22=5560000   AS2=1036   AS3=2372 _
     S33Top=216548   S33Bot=216548   S22Left=72611   S22Right=72611   Cw=30276592103   Z33=248000   Z22=111000 _
     R33=67.4   R22=38.3

TABLE:  "CONNECTIVITY - FRAME"
   Frame=1   JointI=1   JointJ=2   IsCurved=No

TABLE:  "FRAME SECTION ASSIGNMENTS"
   Frame=1   AutoSelect=N.A.   AnalSect=W150X29.8   MatProp=Default

TABLE:  "LOAD PATTERN DEFINITIONS"
   LoadPat=TRI   DesignType=Dead   SelfWtMult=0

TABLE:  "FRAME LOADS - DISTRIBUTED"
     Frame=1   LoadPat=TRI   CoordSys=GLOBAL   Type=Force   Dir=Gravity   DistType=RelDist   RelDistA=0 _
     RelDistB=1   AbsDistA=0   AbsDistB=3000   FOverLA=0   FOverLB=10

TABLE:  "COMBINATION DEFINITIONS"
     ComboName=C1   ComboType="Linear Add"   AutoDesign=No   CaseType="Linear Static"   CaseName=TRI _
     ScaleFactor=1   SteelDesign=None
"""

ROTULA = ("Joint=1   U1=Yes   U2=Yes   U3=Yes   R1=Yes   R2=Yes   R3=Yes",
          "Joint=1   U1=Yes   U2=Yes   U3=Yes   R1=Yes   R2=No   R3=No")
# (V2, M3) nas estações 0, 500, …, 3000 mm — SAP2000 26, kN e kN·m
SAP = {"fix_as": [(-4.52721, -3.04082), (-4.11054, -0.84666), (-2.86054, 0.93084), (-0.77721, 1.875),
                  (2.13946, 1.56916), (5.88946, -0.40334), (10.47279, -4.45918)],
       "fix_noas": [(-4.5, -3.0), (-4.08333, -0.81944), (-2.83333, 0.94444), (-0.75, 1.875), (2.16667, 1.55556),
                    (5.91667, -0.43056), (10.5, -4.5)],
       "prop_as": [(-3.02837, 0.0), (-2.6117, 1.44474), (-1.3617, 2.47281), (0.72163, 2.66755), (3.6383, 1.61229),
                   (7.3883, -1.10963), (11.97163, -5.91489)],
       "prop_noas": [(-3.0, 0.0), (-2.58333, 1.43056), (-1.33333, 2.44444), (0.75, 2.625), (3.66667, 1.55556),
                     (7.41667, -1.18056), (12.0, -6.0)]}


def _projeto(tmp_path, caso: str):
    txt = S2K if caso.endswith("_as") else S2K.replace("AS2=1036", "AS2=1E12")
    if caso.startswith("prop"):
        txt = txt.replace(*ROTULA)
    arq = tmp_path / f"{caso}.$2k"
    arq.write_text(txt, encoding="utf-8")
    return Projeto.abrir(str(arq))


def _conferir(p, motor, ref):
    rod = p.rodar("C1", "1a", motor=motor)
    est = p.esforcos_barra(rod, next(iter(p.sap.barras)))
    assert [round(float(e["Station"])) for e in est] == list(range(0, 3001, 500))
    for e, (v2, m3) in zip(est, ref):
        assert float(e["V2"]) == pytest.approx(v2, abs=2e-4 * 10.5)
        assert float(e["M3"]) == pytest.approx(m3, abs=2e-4 * 6.0)


@pytest.mark.parametrize("motor", ["interno", "opensees"])
@pytest.mark.parametrize("caso", sorted(SAP))
def test_carga_triangular_igual_sap(tmp_path, motor, caso):
    """Esforços em todas as estações iguais aos do SAP2000 (com e sem cortante, biengastada e apoiada)."""
    _conferir(_projeto(tmp_path, caso), motor, SAP[caso])


def test_engaste_formula_fechada(tmp_path):
    """Sem deformação por cortante: engaste q·L²/30 e q·L²/20, cortante 3qL/20 e 7qL/20."""
    p = _projeto(tmp_path, "fix_noas")
    est = p.esforcos_barra(p.rodar("C1", "1a", motor="interno"), next(iter(p.sap.barras)))
    q, L = 10.0, 3000.0
    assert abs(float(est[0]["M3"])) * 1e6 == pytest.approx(q * L ** 2 / 30, rel=1e-6)
    assert abs(float(est[-1]["M3"])) * 1e6 == pytest.approx(q * L ** 2 / 20, rel=1e-6)
    assert abs(float(est[0]["V2"])) * 1e3 == pytest.approx(3 * q * L / 20, rel=1e-6)
    assert abs(float(est[-1]["V2"])) * 1e3 == pytest.approx(7 * q * L / 20, rel=1e-6)


@pytest.mark.parametrize("motor", ["pynite", "code_aster"])
def test_outros_motores(tmp_path, motor):
    """PyNite (Euler: sem cortante) e Code_Aster (Timoshenko) com a carga linear."""
    from nucleo.projeto import motor_disponivel
    if not motor_disponivel(motor):
        pytest.skip(f"{motor} não instalado")
    caso = "fix_noas" if motor == "pynite" else "fix_as"
    _conferir(_projeto(tmp_path, caso), motor, SAP[caso])


def test_malha_tem_carga_linear(tmp_path):
    """A malha guarda a variação Δw (carga_var) e a média; a soma das médias × L = resultante q·L/2."""
    p = _projeto(tmp_path, "fix_as")
    from nucleo.sap.malha_leve import completo
    mod = completo(p.malha("C1")[0])
    dw = CL.matriz(mod)
    assert dw.any()
    w = np.array([b.carga_unif for b in mod.barras])
    assert np.abs(w).sum(axis=0).max() * 500 == pytest.approx(10.0 * 3000 / 2)
    assert np.abs(dw).sum(axis=0).max() == pytest.approx(10.0 * 500 / 3000 * 6)


def test_variacao_trapezios():
    """Δ da reta de mesmo 1º momento: trecho linear → q(c) − q(a); constante → 0 exato; trecho parcial."""
    assert CL.variacao_trapezios([(0.0, 3000.0, 0.0, 10.0)], 500.0, 1000.0) == pytest.approx(10 / 6)
    assert CL.variacao_trapezios([(0.0, 3000.0, 7.3, 7.3)], 500.0, 1000.0) == 0.0
    # metade do elemento carregada com q constante: média q/2, Δ = 12·∫ q(ξ−½) = 12·q·(1/8) = 1,5·q
    assert CL.variacao_trapezios([(500.0, 1000.0, 4.0, 4.0)], 0.0, 1000.0) == pytest.approx(6.0)
    a, c = np.array([500.0, 0.0]), np.array([1000.0, 1000.0])
    tr = np.array([[[0.0, 3000.0, 0.0, 10.0]], [[500.0, 1000.0, 4.0, 4.0]]])
    assert CL.variacoes_lote(a, c, tr, np.array([1, 1])) == pytest.approx([10 / 6, 6.0])


def test_malha_leve_igual_montagem_densa(tmp_path):
    """Malha leve (arrays, solver_lote) = Modelo completo no solver denso barra a barra (solver.dados_barra), na 1ª
    combinação (listas por barra) e na 2ª com os mesmos casos (cargas direto dos padrões, estrutura_casos)."""
    from nucleo.sap.malha_leve import MalhaLeve
    from nucleo.solver import resolver_1a_ordem
    arq = tmp_path / "c2.$2k"
    arq.write_text(S2K.replace(*ROTULA) + '   ComboName=C2   ComboType="Linear Add"   AutoDesign=No   '
                   'CaseType="Linear Static"   CaseName=TRI   ScaleFactor=2   SteelDesign=None\n', encoding="utf-8")
    p = Projeto.abrir(str(arq))
    res = {}
    for c in ("C1", "C2"):
        lv = p._entrada(c)[0]
        assert isinstance(lv, MalhaLeve) and lv.dw.any()
        a, b = lv.resolver_1a(), resolver_1a_ordem(lv.modelo(), lote=False)
        assert np.allclose(a.esforcos, b.esforcos, rtol=1e-9, atol=1e-6)
        assert np.allclose(a.reacoes, b.reacoes, rtol=1e-9, atol=1e-6)
        res[c] = a.esforcos
    assert np.allclose(res["C2"], 2 * res["C1"], rtol=1e-9, atol=1e-6)
