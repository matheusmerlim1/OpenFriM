"""Regressão (24/dez): duas combinações do OpenSees fora do solver interno.
- U (centro de cisalhamento fora do centroide) com rótula no plano acoplado à torção: o -release do elemento de
  flexão com -jntOffset dava 0,2–0,3 % no deslocamento (mesmo sem cortante; a rótula feita por link nulo batia com o
  interno nos dois motores). Agora a rótula do U vai num zeroLength de rigidez nula (opensees_molas, rotulas=True);
- barra com mola num plano e rótula no outro: o plano da mola ficava sem deformação por cortante (2,2 %); agora vai
  no par de opensees_cisalhamento.linhas_plano entre os nós do zeroLength. Mola muito rígida = ligação rígida."""
import numpy as np
import pytest

from nucleo import opensees as O, solver as S
from nucleo.modelo import Barra, Ligacao, Material, Modelo, No, Secao

pytestmark = pytest.mark.skipif(not O.OPENSEES.exists(), reason="sem OpenSees.exe")
PRESO = (True,) * 6
K = 1e16
ROTULAS = [(Ligacao(kz=0.0), Ligacao()), (Ligacao(), Ligacao(ky=0.0)), (Ligacao(kz=0.0), Ligacao(kz=0.0)),
           (Ligacao(kz=0.0, ky=0.0), Ligacao())]


def _portico(lig_i, lig_j, u):
    kw = {"zsc": -25.0} if u else {}
    s = Secao(1, "S", A=5000.0, Izz=3.0e7, Iyy=1.0e7, J=1.0e5, Cw=0.0, Zzz=0.0, Zyy=0.0, Ayy=1500.0, Azz=3500.0,
              **kw)
    m = Material(1, "A", E=200000.0, nu=0.3, Fy=250.0)
    nos = [No(1, 0, 0, 0, restricao=PRESO), No(2, 0, 0, 1200.0), No(3, 900.0, 0, 1200.0),
           No(4, 900.0, 0, 0, restricao=PRESO)]
    nos[1].carga = (8000.0, 5000.0, -3000.0, 0.0, 0.0, 0.0)
    bs = [Barra(1, 1, 2, 1, 1), Barra(2, 2, 3, 1, 1, lig_i=lig_i, lig_j=lig_j), Barra(3, 3, 4, 1, 1)]
    bs[1].carga_unif = (0.0, -3.0, -2.0)
    return Modelo(nos=nos, barras=bs, secoes=[s], materiais=[m])


def _dif(a, b):
    return (np.abs(b.desloc - a.desloc).max() / np.abs(a.desloc[:, :3]).max(),
            np.abs(b.esforcos - a.esforcos).max() / np.abs(a.esforcos).max())


@pytest.mark.parametrize("ligs", ROTULAS)
def test_u_rotulado_igual_ao_interno(tmp_path, ligs):
    a, b = S.resolver_1a_ordem(_portico(*ligs, True)), O.rodar(_portico(*ligs, True), "1a", tmp_path)[-1]
    d, e = _dif(a, b)
    assert d < 2e-5 and e < 2e-6                       # antes até 3,8e-3 e 4,1e-4 (o resto é o EPS do par)
    assert np.allclose(b.reacoes, a.reacoes, atol=1e-5 * np.abs(a.reacoes).max())


@pytest.mark.parametrize("u", [False, True])
@pytest.mark.parametrize("ref,mola", [((Ligacao(kz=0.0), Ligacao()), (Ligacao(kz=0.0, ky=K), Ligacao(ky=K))),
                                      ((Ligacao(), Ligacao(ky=0.0)), (Ligacao(kz=K), Ligacao(kz=K, ky=0.0)))])
def test_mola_num_plano_rotula_no_outro(tmp_path, u, ref, mola):
    a, b = S.resolver_1a_ordem(_portico(*ref, u)), O.rodar(_portico(*mola, u), "1a", tmp_path)[-1]
    d, e = _dif(a, b)
    assert d < 2e-5 and e < 2e-6                       # antes 2,2e-2 (sem U) e 0,98 (U)


def test_u_rotulado_segunda_ordem(tmp_path):
    """2ª ordem: a mesma diferença de uma barra sem rótula (~7e-5, P-Δ do OpenSees × KG do interno)."""
    mod = _portico(*ROTULAS[0], True)
    a, b = S.resolver_2a_ordem(mod), O.rodar(_portico(*ROTULAS[0], True), "2a", tmp_path)[-1]
    assert _dif(a, b)[0] < 2e-4
