"""Regressão (24/dez): no OpenSees a barra com rótula ia como elasticBeamColumn -release, que NÃO tem deformação por
cortante (o solver interno e o SAP2000 têm): na plataforma pronta (vigas rotuladas) o deslocamento máximo saía 0,6 %
menor que o do solver interno com as mesmas reações e esforços. Agora, no plano com rótula numa ponta só, o I do
elasticBeamColumn é I/(1 + φ/4) — a flexibilidade da barra de Timoshenko condensada, exata para forças nas pontas
(opensees._ebc_rotula_cortante). Resta a carga distribuída no próprio elemento rotulado: o OpenSees condensa as
forças de engastamento pela barra sem cortante (~2e-4 no deslocamento da plataforma; pendência registrada).
Tentativa descartada: nó auxiliar + zeroLength (penalidade) — exata na plataforma, mas mal condicionada no andaime
com rótulas (1,2 % nos esforços com o fator 1e7)."""
import numpy as np
import pytest

from nucleo import modelos_prontos as MP
from nucleo import opensees as O
from nucleo import solver as S
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.modelo import Secao, Material
from nucleo.projeto import Projeto
from nucleo.sap.mastan import montar_mastan
from testes.modelos_grandes import andaime_grande

sem_opensees = pytest.mark.skipif(not O.OPENSEES.exists(), reason="sem OpenSees.exe")


def test_flexibilidade_igual_a_de_timoshenko():
    """Balanço (rótula na outra ponta): L³/(3·E·I') = L³/(3·E·I) + L/(G·Av)."""
    s = Secao(1, "S", A=5000.0, Izz=3.0e7, Iyy=1.0e7, J=1.0e5, Cw=0.0, Zzz=0.0, Zyy=0.0, Ayy=1500.0, Azz=3500.0)
    m = Material(1, "A", E=200000.0, nu=0.3, Fy=250.0)
    L = 500.0
    for rz, ry in ((1, 0), (0, 2), (2, 1)):
        _, _, _, _, iyy, izz = map(float, O._ebc_rotula_cortante(s, m, L, rz, ry).split())
        if rz:
            assert L ** 3 / (3 * m.E * izz) == pytest.approx(L ** 3 / (3 * m.E * s.Izz) + L / (m.G * s.Ayy))
        if ry:
            assert L ** 3 / (3 * m.E * iyy) == pytest.approx(L ** 3 / (3 * m.E * s.Iyy) + L / (m.G * s.Azz))


@sem_opensees
def test_andaime_com_rotulas_igual_ao_interno(tmp_path):
    mod, _ = montar_mastan(andaime_grande(3, 1, 2, n_combos=1, rotulas=True), "C1")
    assert any(O._liberada(b) for b in mod.barras)
    a, b = S.resolver_1a_ordem(mod), O.rodar(mod, "1a", tmp_path)[-1]
    assert np.abs(b.desloc - a.desloc).max() <= 1e-6 * np.abs(a.desloc[:, :3]).max()
    assert np.abs(b.esforcos - a.esforcos).max() <= 1e-6 * np.abs(a.esforcos).max()


@sem_opensees
@pytest.mark.parametrize("combo", ["COMB1", "COMB2"])
def test_plataforma_deslocamento_como_o_interno(tmp_path, combo):
    pj = Projeto.abrir(escrever_s2k(MP.gerar("plataforma"), tmp_path / "p.$2k"), tmp_path / "t")
    a = pj.rodar(combo, "1a", "interno").passos[-1]
    b = pj.rodar(combo, "1a", "opensees").passos[-1]
    ref = np.abs(a.desloc[:, :3]).max()
    assert np.abs(b.desloc[:, :3] - a.desloc[:, :3]).max() <= 5e-4 * ref      # antes: 6,3e-3 no COMB1
    assert np.allclose(b.reacoes, a.reacoes, atol=1e-9 * np.abs(a.reacoes).max())
