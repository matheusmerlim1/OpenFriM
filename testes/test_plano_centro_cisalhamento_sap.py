"""Pórtico plano com U (24/dez, campanha OpenFriM × SAP2000 r24): o atalho do pórtico plano (trava UZ, RX, RY do
MASTAN2) valia também com U, cujo centro de cisalhamento fica fora do centroide — a força no plano torce o perfil
(RX acoplado ao deslocamento no plano), e o atalho tirava a torção. Balanço de U 76,2 × 38,1 × 3,175 de 1 000 mm
(2 barras) com 1 kN para baixo na ponta: giro 0 e flecha −4,090 mm contra o SAP2000 26 (R1 = 0,19840 rad,
U3 = −8,61428 mm — a flecha do centroide soma e·θ). Valores do SAP2000 26 (instância própria oculta, OAPI)."""
import numpy as np
import pytest

from nucleo import opensees as O
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.edicao.secoes import secao_parametrica
from nucleo.modelo import Barra, Modelo, No, Secao
from nucleo.projeto import Projeto
from nucleo.sap.modelo_sap import Padrao
from nucleo.solver_lote import plano_geometrico

MOTORES = ["interno", pytest.param("opensees", marks=pytest.mark.skipif(not O.OPENSEES.exists(),
                                                                       reason="OpenSees.exe não instalado"))]
# nó: (U3, R1, R2) do SAP2000 26
SAP = {2: (-3.550317825885935, 0.09920092212240497, 0.004540920542663187),
       3: (-8.614275832659617, 0.19840184424481067, 0.00605456072355092)}


def _balanco(tmp_path):
    m = NB.novo_modelo()
    m.materiais["A36"]["E"] = 200000.0
    m.padroes.clear()
    m.secoes["S"] = secao_parametrica("S", "C", "A36", 76.2, 38.1, 3.175, 3.175)
    ns = [NB.adicionar_no(m, k * 500.0, 0, 0) for k in range(3)]
    for a, b in zip(ns, ns[1:]):
        NB.adicionar_barra(m, a, b, "S")
    m.restricoes[ns[0]] = (True,) * 6
    p = Padrao("P", 0.0)
    p.nos.append((ns[-1], np.array([0, 0, -1000.0, 0, 0, 0])))
    m.padroes["P"] = p
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("P", 1.0)]}
    return Projeto.abrir(escrever_s2k(m, tmp_path / "u.$2k"), tmp_path / "t")


@pytest.mark.parametrize("motor", MOTORES)
def test_u_com_forca_so_no_plano_torce_como_o_sap2000(tmp_path, motor):
    pj = _balanco(tmp_path)
    rod = pj.rodar("C1", "1a", motor)
    d = {int(r["Joint"]): r for r in pj.deslocamentos_juntas(rod)}
    for j, v in SAP.items():
        assert (d[j]["U3"], d[j]["R1"], d[j]["R2"]) == pytest.approx(v, rel=1e-4)


def _mod(zsc=0.0, z=0.0):
    mod = Modelo()
    mod.nos = [No(1, 0.0, 0.0, 0.0), No(2, 1000.0, 0.0, z)]
    mod.secoes = [Secao(1, "S", 100.0, 1e4, 1e4, 1e3, 0.0, 1.0, 1.0, zsc=zsc)]
    mod.barras = [Barra(1, 1, 2, 1, 1)]
    return mod


def test_plano_geometrico_sem_centro_de_cisalhamento_fora():
    assert plano_geometrico(_mod())
    assert not plano_geometrico(_mod(zsc=-22.8))
    assert not plano_geometrico(_mod(z=5.0))
