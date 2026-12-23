"""Equilíbrio global (23/dez): soma das reações = soma das cargas em toda rodada de 1ª/2ª ordem.

Andaime genérico (torre 2 × 2 m, 2 níveis, tubo 48,3 × 3,2) com as diagonais presas por PINO (link de comprimento
nulo, U1 U2 U3 fixos) no pé de cada montante: 4 × 10 kN para baixo no topo e 0,3 N/mm em X nos montantes (8 ×
600 N = 4,8 kN). No OpenSees a força das diagonais chegava ao nó do link e não entrava na reação do apoio: ΣF1 =
0,9 kN de 4,8 kN, sem aviso. SAP2000 26.3 (1ª ordem): F1 = −2,1681 / −0,2319 / −2,1714 / −0,2286 kN nas juntas
0 / 10 / 20 / 30 (Σ = −4,8 kN). Agora a reação chega ao apoio e uma rodada que não fecha leva o aviso
"Equilíbrio: …" (log, Verificar modelo, Diagnóstico)."""
import pytest

from nucleo import equilibrio as EQ, opensees as O, opensees_saida as OS, verificar_modelo as VM
from nucleo.projeto import Projeto

sem_opensees = pytest.mark.skipif(not O.OPENSEES.exists(), reason="sem OpenSees.exe")
TUBO = ('   SectionName=TUBO   Material=A36   Shape="Pipe"   t3=48,3   tw=3,2   Area=453,394651766   '
        'TorsConst=231713,004218   I33=115856,502109   I22=115856,502109   AS2=227,456906405   AS3=227,456906405')
F1_SAP = {"0": -2.1681, "10": -0.2319, "20": -2.1714, "30": -0.2286}


def andaime() -> str:
    xy = [(0, 0), (2000, 0), (2000, 2000), (0, 2000)]
    J = {10 * k + n: (x, y, 2000 * n) for k, (x, y) in enumerate(xy) for n in range(3)}
    J |= {500 + 10 * k + n: (x, y, 2000 * n) for k, (x, y) in enumerate(xy) for n in range(2)}
    F = {f"M{k}{c}": (10 * k + n, 10 * k + n + 1) for k in range(4) for n, c in enumerate("ab")}
    F |= {f"T{n}{k}": (10 * k + n, 10 * ((k + 1) % 4) + n) for n in (1, 2) for k in range(4)}
    F |= {f"D{k}{n}": (500 + 10 * k + n, 10 * ((k + 1) % 4) + n + 1) for k in range(4) for n in range(2)}
    links = [(10 * k + n, 500 + 10 * k + n) for k in range(4) for n in range(2)]
    o = ['TABLE:  "PROGRAM CONTROL"', '   ProgramName=SAP2000   Version=26.3.0   CurrUnits="N, mm, C"',
         'TABLE:  "JOINT COORDINATES"']
    o += [f"   Joint={n}   CoordSys=GLOBAL   CoordType=Cartesian   XorR={x}   Y={y}   Z={z}"
          for n, (x, y, z) in J.items()]
    o += ['TABLE:  "JOINT RESTRAINT ASSIGNMENTS"']
    o += [f"   Joint={10 * k}   U1=Yes   U2=Yes   U3=Yes   R1=No   R2=No   R3=No" for k in range(4)]
    o += ['TABLE:  "MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES"',
          "   Material=A36   UnitWeight=0   UnitMass=0   E1=200000   G12=76923,0769230769   U12=0,3   A1=1,17E-05",
          'TABLE:  "MATERIAL PROPERTIES 03A - STEEL DATA"', "   Material=A36   Fy=250   Fu=400   EffFy=275   EffFu=440",
          'TABLE:  "FRAME SECTION PROPERTIES 01 - GENERAL"', TUBO, 'TABLE:  "CONNECTIVITY - FRAME"']
    o += [f"   Frame={f}   JointI={i}   JointJ={j}" for f, (i, j) in F.items()]
    o += ['TABLE:  "FRAME SECTION ASSIGNMENTS"'] + [f"   Frame={f}   AnalSect=TUBO" for f in F]
    o += ['TABLE:  "CONNECTIVITY - LINK"'] + [f"   Link={k + 1}   JointI={i}   JointJ={j}" for k, (i, j) in
                                              enumerate(links)]
    o += ['TABLE:  "LINK PROPERTY DEFINITIONS 01 - GENERAL"', "   Link=PINO   LinkType=Linear   Mass=0   Weight=0",
          'TABLE:  "LINK PROPERTY DEFINITIONS 02 - LINEAR"'] + [f"   Link=PINO   DOF={g}   Fixed=Yes" for g in
                                                                 ("U1", "U2", "U3")]
    o += ['TABLE:  "LINK PROPERTY ASSIGNMENTS"'] + [f"   Link={k + 1}   LinkProp=PINO" for k in range(len(links))]
    o += ['TABLE:  "LOAD PATTERN DEFINITIONS"', "   LoadPat=CARGA   DesignType=Dead   SelfWtMult=0",
          'TABLE:  "LOAD CASE DEFINITIONS"', "   Case=CARGA   Type=LinStatic",
          'TABLE:  "CASE - STATIC 1 - LOAD ASSIGNMENTS"', '   Case=CARGA   LoadType="Load pattern"   LoadName=CARGA'
          '   LoadSF=1', 'TABLE:  "JOINT LOADS - FORCE"']
    o += [f"   Joint={10 * k + 2}   LoadPat=CARGA   CoordSys=GLOBAL   F1=0   F2=0   F3=-10000   M1=0   M2=0   M3=0"
          for k in range(4)]
    o += ['TABLE:  "FRAME LOADS - DISTRIBUTED"']
    o += [f"   Frame=M{k}{c}   LoadPat=CARGA   CoordSys=GLOBAL   Type=Force   Dir=X   DistType=RelDist   RelDistA=0"
          "   RelDistB=1   FOverLA=0,3   FOverLB=0,3" for k in range(4) for c in "ab"]
    o += ['TABLE:  "COMBINATION DEFINITIONS"', '   ComboName=C1   ComboType="Linear Add"   CaseName=CARGA'
          '   ScaleFactor=1   SteelDesign=Strength', "END TABLE DATA", ""]
    return "\n".join(o)


def _proj(tmp_path):
    arq = tmp_path / "andaime.$2k"
    arq.write_text(andaime(), encoding="utf-8")
    return Projeto.abrir(arq, tmp_path / "t")


def _somas(p, rod):
    R = p.reacoes(rod)
    return {str(p.sap.nome_junta(d["Joint"])): float(d["F1"]) for d in R}, sum(float(d["F3"]) for d in R)


@pytest.mark.parametrize("motor,analise", [("interno", "1a"), ("interno", "2a"),
                                           pytest.param("opensees", "1a", marks=sem_opensees),
                                           pytest.param("opensees", "2a", marks=sem_opensees)])
def test_pino_no_apoio_fecha_o_equilibrio(tmp_path, motor, analise):
    p = _proj(tmp_path)
    rod = p.rodar("C1", analise, motor)
    f1, f3 = _somas(p, rod)
    assert sum(f1.values()) == pytest.approx(-4.8, abs=1e-6)
    assert f3 == pytest.approx(40.0, abs=1e-6)
    if analise == "1a":                                   # SAP2000 linear, junta a junta
        assert f1 == pytest.approx(F1_SAP, abs=1e-4)
    assert not EQ.das_rodadas([rod]) and not VM.equilibrio(p)
    assert EQ.conferir(p.malha("C1")[0], rod.final, analise)["ok"]


@sem_opensees
def test_reacao_que_nao_fecha_avisa(tmp_path, monkeypatch):
    """Sem a passagem da força do vínculo para o apoio (o defeito de antes): a rodada leva o aviso, o Verificar
    modelo mostra erro e o Diagnóstico põe a frase nas observações gerais."""
    monkeypatch.setattr(OS, "transferir_vinculos", lambda rea, mod: rea)
    p = _proj(tmp_path)
    rod = p.rodar("C1", "1a", "opensees")
    assert sum(_somas(p, rod)[0].values()) == pytest.approx(-0.9, abs=0.05)
    av = EQ.das_rodadas([rod])
    assert len(av) == 1 and "C1" in av[0] and "reações" in av[0]
    it = VM.equilibrio(p)
    assert it and it[0]["nivel"] == "erro"
    from nucleo.diagnostico import diagnosticar
    assert diagnosticar(p, analise="1a", sugerir=False)["gerais"][0] == av[0]


def test_cargas_da_malha_leve_e_do_modelo_iguais(tmp_path):
    """ΣF pela malha leve (arrays) = pelo Modelo completo (barras e nós)."""
    p = _proj(tmp_path)
    mod = p._entrada("C1")[0]
    a, b = EQ.cargas(mod), EQ.cargas(mod.modelo() if hasattr(mod, "modelo") else mod)
    assert a[0] == pytest.approx(b[0]) and a[1] == pytest.approx(b[1])
    assert a[0][0] == pytest.approx(4800.0) and a[0][1] == pytest.approx(-40000.0)
