"""Regressão (24/dez): OpenSees com a barra rotulada num plano só — o elasticBeamColumn -release não tem deformação
por cortante e o I/(1 + φ/4) só corrige o plano COM rótula; o plano sem rótula ficava sem cortante (o solver interno
e o SAP2000 têm): no pórtico abaixo, deslocamento 2,2 % e esforços 0,6 % fora do interno. Agora a barra vira par
(nucleo/opensees_cisalhamento.linhas_plano): o plano sem rótula vai num ElasticTimoshenkoBeam só com essa flexão."""
import numpy as np
import pytest

from nucleo import opensees as O, opensees_cisalhamento as CC, solver as S
from nucleo.modelo import Barra, Ligacao, Material, Modelo, No, Secao

sem_opensees = pytest.mark.skipif(not O.OPENSEES.exists(), reason="sem OpenSees.exe")
PRESO = (True,) * 6
CASOS = [(Ligacao(kz=0.0), Ligacao()), (Ligacao(), Ligacao(ky=0.0)), (Ligacao(kz=0.0), Ligacao(kz=0.0))]


def _portico(lig_i, lig_j):
    """Pórtico curto (φ grande) engastado, viga com rótula num plano só e carga uniforme nos dois planos."""
    s = Secao(1, "S", A=5000.0, Izz=3.0e7, Iyy=1.0e7, J=1.0e5, Cw=0.0, Zzz=0.0, Zyy=0.0, Ayy=1500.0, Azz=3500.0)
    m = Material(1, "A", E=200000.0, nu=0.3, Fy=250.0)
    nos = [No(1, 0, 0, 0, restricao=PRESO), No(2, 0, 0, 1200.0), No(3, 900.0, 0, 1200.0),
           No(4, 900.0, 0, 0, restricao=PRESO)]
    nos[1].carga = (8000.0, 5000.0, -3000.0, 0.0, 0.0, 0.0)
    bs = [Barra(1, 1, 2, 1, 1), Barra(2, 2, 3, 1, 1, lig_i=lig_i, lig_j=lig_j), Barra(3, 3, 4, 1, 1)]
    bs[1].carga_unif = (0.0, -3.0, -2.0)
    return Modelo(nos=nos, barras=bs, secoes=[s], materiais=[m])


def test_par_so_com_rotula_num_plano():
    for (li, lj), par in zip(CASOS + [(Ligacao(kz=0.0, ky=0.0), Ligacao())], (True, True, True, False)):
        mod = _portico(li, lj)
        assert [b.id for b, _, _ in CC.acoplados(mod, "1a")] == ([2] if par else [])
        assert not CC.acoplados(mod, "inel2")


@sem_opensees
@pytest.mark.parametrize("ligs", CASOS)
def test_rotula_num_plano_igual_ao_interno(tmp_path, ligs):
    mod = _portico(*ligs)
    a, b = S.resolver_1a_ordem(mod), O.rodar(mod, "1a", tmp_path)[-1]
    assert np.abs(b.desloc - a.desloc).max() <= 1e-9 * np.abs(a.desloc[:, :3]).max()     # antes 2,2e-2
    assert np.abs(b.esforcos - a.esforcos).max() <= 1e-9 * np.abs(a.esforcos).max()       # antes 5,8e-3
    assert np.allclose(b.reacoes, a.reacoes, atol=1e-9 * np.abs(a.reacoes).max())


@sem_opensees
def test_segunda_ordem_como_o_plano_sem_cortante_a_corrigir(tmp_path):
    """2ª ordem: a diferença para o interno fica a mesma de uma barra sem esse problema (~7e-5, a P-Δ do PDelta),
    antes 2,2e-2."""
    mod = _portico(*CASOS[0])
    a, b = S.resolver_2a_ordem(mod), O.rodar(mod, "2a", tmp_path)[-1]
    assert np.abs(b.desloc - a.desloc).max() <= 2e-4 * np.abs(a.desloc[:, :3]).max()
