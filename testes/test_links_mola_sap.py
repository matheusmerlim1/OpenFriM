"""Link de comprimento nulo com rigidez até um apoio = apoio elástico (24/dez, campanha OpenFriM × SAP2000 r24):
antes virava rígido (pé parado, M2 da base −8,75 contra −6,12 kN·m). Pórtico de bateria_sap_modelos.apoio_elastico
(um pé em link de 5 000 N/mm e 2e10 N·mm/rad, outro rotulado, PP + carga distribuída + lateral). Valores do SAP2000 26
(instância própria oculta, OAPI)."""
import numpy as np
import pytest

from nucleo import links_mola as LM
from nucleo import opensees as O
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.edicao.links_cargas import adicionar_link, definir_prop_link
from nucleo.projeto import Projeto
from testes import bateria_sap_modelos as BM

MOTORES = ["interno", pytest.param("opensees", marks=pytest.mark.skipif(not O.OPENSEES.exists(),
                                                                       reason="OpenSees.exe não instalado"))]
D1 = [0.02011861853008949, 0.4001198607704281, -4.57202075290454, -0.0003000000000001375, 0.0003062360108691461]
D3 = [6.195671149181079, 28.446495061309207, -4.671439764228877, -0.013850155326635749, 0.00377939332440926,
      0.0016323321047493414]
R2 = [-7.899406907350511, 0.0005993038509907268, 30.010215677571395]
R5 = [-0.10059309265044745, -2.0005993038521406, 22.860103764522698, 6.00000000000275, -6.124720217382923,
      -0.0029965192608378986]


@pytest.mark.parametrize("motor", MOTORES)
def test_pe_em_mola_como_o_sap2000(tmp_path, motor):
    pj = Projeto.abrir(escrever_s2k(BM.apoio_elastico(), tmp_path / "m.$2k"), tmp_path / "t")
    rod = pj.rodar("C1", "1a", motor)
    d = {int(r["Joint"]): r for r in pj.deslocamentos_juntas(rod)}
    G = ("U1", "U2", "U3", "R1", "R2", "R3")
    assert [d[1][g] for g in G[:5]] == pytest.approx(D1, rel=1e-4, abs=1e-6)
    assert [d[3][g] for g in G] == pytest.approx(D3, rel=1e-4, abs=1e-7)
    r = {int(x["Joint"]): x for x in pj.reacoes(rod)}
    assert [r[2][k] for k in ("F1", "F2", "F3")] == pytest.approx(R2, rel=1e-4, abs=1e-5)
    assert [r[5][k] for k in ("F1", "F2", "F3", "M1", "M2", "M3")] == pytest.approx(R5, rel=1e-4, abs=1e-5)


def test_so_link_ate_o_chao_vira_mola():
    m = BM.apoio_elastico()
    (k, par), = LM.links(m).items()
    assert par == (1, 5)
    m.restricoes[5] = (True, True, True, False, False, False)           # chão não preso nos 6 GDL: continua rígido
    assert LM.links(m) == {}
    m = BM.apoio_elastico()
    j = max(m.juntas) + 1
    m.juntas[j] = np.array(m.juntas[5])
    definir_prop_link(m, "R", [True] * 6)
    adicionar_link(m, 5, j, "R")                                          # mais alguma coisa no nó do chão
    assert LM.links(m) == {}
