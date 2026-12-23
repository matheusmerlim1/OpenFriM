"""U (Channel) igual ao SAP2000 26 (20/dez, conferência de uma treliça: M3 da alma ±20 % barra a barra, V2/V3/M2/M3
com sinal trocado). Medido no SAP2000 26 com este mesmo modelo (balanços U 3" × 1/8", L = 500, ângulo interno 0 e 90):
- com deformação por cortante (AS2 > 0) o cortante na direção 2 passa pelo centro de cisalhamento: a carga no centroide
  torce o perfil (o programa não torcia — a alma da treliça saía com outro M3 fora do plano);
- V2, V3, M2, M3 nos eixos 2 e 3 do SAP2000, que no U são os daqui girados 180° (convenção do OpenFriM, 19/dez);
- T no centro de cisalhamento (T do centroide + e·V2);
- carga de barra em eixo local (Dir=2) nos eixos do SAP2000."""
import numpy as np
import pytest

from nucleo import opensees as O
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.edicao.secoes import secao_parametrica
from nucleo.projeto import Projeto
from nucleo.sap.geometria import centro_cisalhamento_u
from nucleo.sap.modelo_sap import Padrao

MOTORES = ["interno", pytest.param("opensees", marks=pytest.mark.skipif(not O.OPENSEES.exists(),
                                                                       reason="OpenSees.exe não instalado"))]
DIST = ('TABLE:  "FRAME LOADS - DISTRIBUTED"\n' + "".join(
    f"   Frame={f}   LoadPat=Q   CoordSys=Local   Type=Force   Dir=2   DistType=RelDist   RelDistA=0   RelDistB=1"
    f"   AbsDistA=0   AbsDistB=500   FOverLA=1   FOverLB=1\n" for f in (1, 2)) + "\n")


def _projeto(tmp_path, a2mod=None):
    m = NB.novo_modelo()
    m.materiais["A36"]["E"] = 200000.0            # o modelo medido no SAP2000 tinha E = 200 GPa (não o A36 padrão)
    m.padroes.clear()
    m.secoes["U3"] = secao_parametrica("U3", "C", "A36", 76.2, 38.1, 3.175, 3.175)
    if a2mod is not None:
        m.secoes["U3"]["A2Mod"] = a2mod
    p = Padrao("P", 0.0)
    for k, ang in enumerate((0.0, 90.0)):
        i, j = NB.adicionar_no(m, 0, 1000 * k, 0), NB.adicionar_no(m, 500, 1000 * k, 0)
        f = NB.adicionar_barra(m, i, j, "U3")
        m.barras[f]["ang"] = ang
        m.restricoes[i] = (True,) * 6
        p.nos.append((j, np.array([0, 300.0, -1000.0, 0, 0, 0])))
    m.padroes["P"], m.padroes["Q"] = p, Padrao("Q", 0.0)
    arq = tmp_path / "u.$2k"
    texto = escrever_s2k(m, arq, limpo=True).read_text(encoding="utf-8")
    arq.write_text(texto.replace("END TABLE DATA", DIST + "END TABLE DATA"), encoding="utf-8")
    return Projeto.abrir(arq, tmp_path / "t")


def _ponta(pj, rod, j):
    return {int(r["Joint"]): r for r in pj.deslocamentos_juntas(rod)}[j]


def _base(pj, rod, f):
    return next(r for r in pj.esforcos(rod) if r["Frame"] == f and r["Station"] == 0)


@pytest.mark.parametrize("dims, e", [((76.2, 38.1, 3.175, 3.175), 22.8031), ((101.6, 38.1, 3.175, 3.175), 20.3579),
                                     ((152.0, 50.0, 6.0, 4.0), 29.8343)])
def test_centro_de_cisalhamento_do_u_como_o_sap2000(dims, e):
    assert centro_cisalhamento_u(secao_parametrica("U", "C", "A36", *dims)) == pytest.approx(e, abs=1e-4)
    assert centro_cisalhamento_u(secao_parametrica("I", "I", "A36", *dims)) == 0.0


@pytest.mark.parametrize("motor", MOTORES)
def test_balanco_u_igual_ao_sap2000(tmp_path, motor):
    pj = _projeto(tmp_path)
    rod = pj.rodar("P", "1a", motor=motor)
    sap = {2: (0.973513, -2.793498, 0.099201), 4: (0.838049, -3.245043, 0.029760)}    # U2, U3, R1 do SAP2000 26
    for j, (u2, u3, r1) in sap.items():
        d = _ponta(pj, rod, j)
        assert (d["U2"], d["U3"], d["R1"]) == pytest.approx((u2, u3, r1), rel=1e-4, abs=2e-6)
    esf = {1: (1.0, 0.3, 0.022803, 0.15, 0.5), 2: (0.3, -1.0, 0.006841, -0.5, 0.15)}    # V2 V3 T M2 M3 em x = 0
    for f, v in esf.items():
        r = _base(pj, rod, f)
        assert tuple(float(r[k]) for k in ("V2", "V3", "T", "M2", "M3")) == pytest.approx(v, rel=1e-4, abs=2e-6)


@pytest.mark.parametrize("motor", MOTORES)
def test_carga_em_eixo_local_do_u_nos_eixos_do_sap2000(tmp_path, motor):
    pj = _projeto(tmp_path)
    rod = pj.rodar("Q", "1a", motor=motor)
    assert (_ponta(pj, rod, 2)["U3"], _ponta(pj, rod, 4)["U2"]) == pytest.approx((-0.666840, 0.666840), rel=1e-4)
    for f in (1, 2):
        r = _base(pj, rod, f)
        assert (float(r["V2"]), float(r["T"]), float(r["M3"])) == pytest.approx((0.5, 0.011402, 0.125), rel=1e-4,
                                                                               abs=2e-6)


@pytest.mark.parametrize("motor", MOTORES)
def test_sem_cortante_na_direcao_2_nao_torce(tmp_path, motor):
    """A2Mod = 0 no SAP2000: sem deformação por cortante em 2 e sem o acoplamento com a torção (o programa lia 0 como
    1). Flecha de Euler-Bernoulli: P·L³/(3·E·I33)."""
    pj = _projeto(tmp_path, a2mod=0.0)
    rod = pj.rodar("P", "1a", motor=motor)
    d = _ponta(pj, rod, 2)
    assert d["R1"] == pytest.approx(0.0, abs=1e-9)
    assert abs(d["U3"]) == pytest.approx(1000.0 * 500 ** 3 / (3 * 200000.0 * 412911.8716), rel=1e-4)


@pytest.mark.parametrize("motor", MOTORES)
def test_flambagem_da_coluna_u_como_o_sap2000(tmp_path, motor):
    """Coluna U3 em balanço (2 000 mm, 4 barras), topo travado em Y, 10 kN no topo: SAP2000 26 (Buckling) = 4,1164;
    sem o centro de cisalhamento o programa dava 5,080 (+23 %)."""
    m = NB.novo_modelo()
    m.padroes.clear()
    m.secoes["U3"] = secao_parametrica("U3", "C", "A36", 76.2, 38.1, 3.175, 3.175)
    nos = [NB.adicionar_no(m, 0, 0, 500.0 * k) for k in range(5)]
    for a, b in zip(nos, nos[1:]):
        NB.adicionar_barra(m, a, b, "U3")
    m.restricoes[nos[0]] = (True,) * 6
    m.restricoes[nos[-1]] = (False, True, False, False, False, False)
    p = Padrao("P", 0.0)
    p.nos.append((nos[-1], np.array([0, 0, -10000.0, 0, 0, 0])))
    m.padroes["P"] = p
    m.combos["C"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("P", 1.0)]}
    arq = tmp_path / "col.$2k"
    escrever_s2k(m, arq, limpo=True)
    pj = Projeto.abrir(arq, tmp_path / "t")
    # OpenSees: PDelta sem P-δ no elemento (4 barras) — 1,4 % acima; sem o centro de cisalhamento dava ~5,1
    assert pj.rodar("C", "flamb", motor).final.fator_carga == pytest.approx(4.1164, rel=5e-3 if motor == "interno"
                                                                             else 1.5e-2)


def test_pynite_e_code_aster_vao_para_o_interno_com_u(tmp_path):
    """Os motores sem centro de cisalhamento não calculam o U com AS2 > 0: o programa troca para o interno e avisa."""
    from nucleo.opensees_cisalhamento import motor_para
    mod, _ = _projeto(tmp_path).malha("P")
    for motor in ("pynite", "code_aster"):
        novo, avisos = motor_para(mod, motor)
        assert novo == "interno" and "centro de cisalhamento" in avisos[0]
    assert motor_para(mod, "opensees") == ("opensees", [])
    (tmp_path / "b").mkdir()
    mod0, _ = _projeto(tmp_path / "b", a2mod=0.0).malha("P")
    assert motor_para(mod0, "pynite") == ("pynite", [])
