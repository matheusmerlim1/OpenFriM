"""Flambagem com pouca memória (23/dez, nucleo/flambagem_esparsa): o mesmo λ do caminho denso, sem as cópias das
matrizes; o OpenSees não tira mais K0/KT densas pelo printA (passava de 5 GB no galpão)."""
import numpy as np
import pytest

from nucleo import flambagem_esparsa as FE, opensees as O, solver_lote as SL
from nucleo.projeto import Projeto
from nucleo.solver import resolver_1a_ordem
from nucleo.solver_rapido import matrizes_flambagem
from testes import modelos_grandes as MG


@pytest.fixture(scope="module")
def andaime(tmp_path_factory):
    d = tmp_path_factory.mktemp("fe")
    p = Projeto(d / "m.$2k", d / "t", MG.andaime_grande(3, 1, 2, 2))
    return p, p.malha(p.combos[0])[0]


def test_esparso_igual_ao_denso(andaime):
    _, mod = andaime
    assert SL.pode(mod)
    N = -resolver_1a_ordem(mod).esforcos[:, 0]
    K, KG, livre = matrizes_flambagem(mod, N)
    assert livre.sum() > 600
    lam_e, phi_e = FE.autovalores(K, KG, livre, 3, gdl_esparso=0)
    lam_d, phi_d = FE.autovalores(K, KG, livre, 3, gdl_esparso=10 ** 9)
    np.testing.assert_allclose(lam_e, lam_d, rtol=1e-8)
    for k in range(3):                                         # mesmo modo (a menos do sinal)
        a, b = phi_e[:, k] / np.abs(phi_e[:, k]).max(), phi_d[:, k] / np.abs(phi_d[:, k]).max()
        assert min(np.abs(a - b).max(), np.abs(a + b).max()) < 1e-5


@pytest.mark.skipif(not O.OPENSEES.exists(), reason="sem OpenSees.exe")
def test_opensees_sem_printa_e_igual_ao_interno(andaime, tmp_path):
    p, mod = andaime
    assert "printA" not in O.tcl(mod, "1a", tmp_path / "x.out")
    c = p.combos[0]
    li, lo = p.rodar(c, "flamb", "interno"), p.rodar(c, "flamb", "opensees")
    assert lo.final.fator_carga == pytest.approx(li.final.fator_carga, rel=1e-5)
    assert len(lo.modos) == 5 and lo.modos[0][1].shape == (len(mod.nos), 6)
    assert np.abs(lo.modos[0][1][:, :3]).max() == pytest.approx(1.0)
    assert not list(p.pasta_calculo.glob("*.K"))
