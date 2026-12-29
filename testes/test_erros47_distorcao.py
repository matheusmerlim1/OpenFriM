"""Regressão (erros-47): distorção e torção impostas de barra (FRAME LOADS - STRAIN Strain12/13 e Curvature1),
antes ignoradas com aviso, contra o SAP2000 26 (bateria_sap_erros46, valores em erros46_sap.json: barras 3, 4 e 5,
nós 5–10 — reações até 6,7 kN·m e o giro livre de torção κ1·L na ponta)."""
import numpy as np
import pytest

from testes import bateria_sap_erros46 as B
from testes.test_erros46_sap import SAP, _confere


@pytest.fixture(scope="module")
def of(tmp_path_factory):
    return B.resultados_of(tmp_path_factory.mktemp("e47"), SAP["tabelas"])


def test_distorcao_e_torcao_como_o_sap(of):
    assert not any("ignorada" in a for a in of["avisos"]), of["avisos"]
    assert abs(SAP["reacoes"]["CS|5"][4]) > 6 and abs(SAP["desloc"]["CS|10"][3]) > 3e-3
    _confere(of, "CS")                                  # todas as barras do padrão S (Strain12 … Curvature3)


def test_distorcoes_gravadas_e_reabertas(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m1 = ler_sap(B.s2k(tmp_path, SAP["tabelas"]))
    m2 = ler_sap(escrever_s2k(m1, tmp_path / "b.$2k"))
    d1, d2 = sorted(m1.padroes["S"].distorcoes), sorted(m2.padroes["S"].distorcoes)
    assert len(d1) == 3 and len(d2) == 3
    for a, b in zip(d1, d2):
        assert a[0] == b[0] and np.allclose(a[1:], b[1:], rtol=1e-9, atol=0.0)


def _viga(lig_j=None, imp=(0.0, 0.0, 0.0)):
    """Barra de 3 m em X, engastada em i e só com as translações presas em j (lig_j: ligação em j)."""
    from nucleo.modelo import Barra, Ligacao, Material, Modelo, No, Secao
    m = Modelo("v")
    m.materiais.append(Material(1, "aço", 200000.0, 0.3, 250.0))
    m.secoes.append(Secao(1, "S", 4570.0, 3.44e7, 7.6e6, 1.4e5, 0.0, 3.5e5, 1.1e5, Ayy=1300.0, Azz=3000.0))
    m.nos += [No(1, 0.0, 0.0, 0.0, restricao=(True,) * 6),
              No(2, 3000.0, 0.0, 0.0, restricao=(True,) * 3 + (False,) * 3)]
    m.barras.append(Barra(1, 1, 2, 1, 1, lig_j=lig_j or Ligacao(), temperatura=(0.0, 0.0, 0.0, 0.0) + tuple(imp)))
    return m


@pytest.mark.parametrize("imp", [(1e-3, 0.0, 0.0), (0.0, -1e-3, 0.0), (0.0, 0.0, 2e-6)])
def test_solvers_iguais_e_analitico(imp):
    """Em lote (solver_lote) = barra a barra (solver.dados_barra) = 2ª ordem sem normal = a conta à mão:
    γ: V = γ·L / (L³/3EI + L/GAs), M_i = V·L; κ1 com a torção presa nas duas pontas: T = G·J·κ1."""
    from nucleo import solver
    m = _viga(imp=imp)
    if imp[2]:
        m.nos[1].restricao = (True,) * 6
    e1 = np.asarray(solver.resolver_1a_ordem(m).esforcos, float)
    e2 = np.asarray(solver.resolver_1a_ordem(m, lote=False).esforcos, float)
    e3 = np.asarray(solver.resolver_2a_ordem(m).esforcos, float)
    for e in (e2, e3):
        assert np.allclose(e1, e, rtol=1e-6, atol=1e-6 * np.abs(e1).max())
    L, E, G = 3000.0, 200000.0, 200000.0 / 2.6
    if imp[2]:
        assert abs(abs(e1[0, 3]) - G * 1.4e5 * 2e-6) < 1e-6 * G * 1.4e5 * 2e-6
        return
    I, As, g = (3.44e7, 1300.0, imp[0]) if imp[0] else (7.6e6, 3000.0, imp[1])
    V = abs(g) * L / (L ** 3 / (3 * E * I) + L / (G * As))
    k = 1 if imp[0] else 2
    assert abs(abs(e1[0, k]) - V) < 1e-6 * V and abs(abs(e1[0, 5 if imp[0] else 4]) - V * L) < 1e-6 * V * L


def test_torcao_solta_sem_esforco():
    """Torção imposta com a torção solta em j: nenhum esforço (só o giro), como o SAP2000 na barra 5."""
    from nucleo import solver
    from nucleo.modelo import Ligacao
    m = _viga(lig_j=Ligacao(soltos=(3,)), imp=(0.0, 0.0, 2e-6))
    m.nos[1].restricao = (True,) * 6
    for lote in (True, False):
        r = solver.resolver_1a_ordem(m, lote=lote)
        assert np.abs(np.asarray(r.esforcos)).max() < 1e-6
