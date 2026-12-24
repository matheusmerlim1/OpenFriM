"""Regressão (24/dez): no OpenSees a barra com rótula ia como elasticBeamColumn -release, que NÃO tem deformação por
cortante (o solver interno e o SAP2000 têm): na plataforma pronta (vigas rotuladas) o deslocamento máximo saía 0,6 %
menor que o do solver interno com as mesmas reações e esforços. Agora, no plano com rótula numa ponta só, o I do
elasticBeamColumn é I/(1 + φ/4) — a flexibilidade da barra de Timoshenko condensada, exata para forças nas pontas
(opensees._ebc_rotula_cortante), e a carga uniforme no próprio elemento rotulado ganha a diferença entre as forças
de engastamento condensadas com e sem cortante (nucleo/opensees_rotula; sem ela ficavam 2e-4 na plataforma).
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
    assert np.abs(b.desloc[:, :3] - a.desloc[:, :3]).max() <= 1e-9 * ref      # antes: 6,3e-3 no COMB1
    assert np.allclose(b.reacoes, a.reacoes, atol=1e-9 * np.abs(a.reacoes).max())
    assert np.abs(b.esforcos - a.esforcos).max() <= 1e-9 * np.abs(a.esforcos).max()


@sem_opensees
def test_plataforma_lote_de_combinacoes_como_o_interno(tmp_path):
    """O mesmo pelo lote de combinações do OpenSees (nucleo/opensees_lote: padrão de cargas dos arrays)."""
    pj = Projeto.abrir(escrever_s2k(MP.gerar("plataforma"), tmp_path / "p.$2k"), tmp_path / "t")
    combos = list(pj.sap.combos)[:3]
    rods = pj.rodar_varias(combos, "1a", "opensees")
    for c, rod in zip(combos, rods):
        assert not isinstance(rod, Exception), rod
        a, b = pj.rodar(c, "1a", "interno").passos[-1], rod.passos[-1]
        ref = np.abs(a.desloc[:, :3]).max()
        assert np.abs(b.desloc[:, :3] - a.desloc[:, :3]).max() <= 1e-9 * ref, c
        assert np.abs(b.esforcos - a.esforcos).max() <= 1e-9 * np.abs(a.esforcos).max(), c


def test_correcao_reacao_da_rotula():
    """Elemento engastado–rotulado com carga uniforme: a reação na rótula passa de 3/8·q·L (sem cortante, a do
    OpenSees) a q·L·(3 + φ)/(8 + 2φ) (Timoshenko, a do interno e do SAP2000)."""
    from nucleo import opensees_rotula as OR
    from nucleo.modelo import Barra, Ligacao, Modelo, No
    s = Secao(1, "S", A=5000.0, Izz=3.0e7, Iyy=1.0e7, J=1.0e5, Cw=0.0, Zzz=0.0, Zyy=0.0, Ayy=1500.0, Azz=3500.0)
    m = Material(1, "A", E=200000.0, nu=0.3, Fy=250.0)
    L, q = 500.0, -2.0
    mod = Modelo(nos=[No(1, 0, 0, 0), No(2, L, 0, 0)], barras=[Barra(1, 1, 2, 1, 1, lig_j=Ligacao(kz=0.0, ky=0.0))],
                 secoes=[s], materiais=[m])
    F, df = OR.correcao(mod, np.array([[0.0, q, 0.0]]))
    phi = 12 * m.E * s.Izz / (m.G * s.Ayy * L * L)
    assert df[0, 7] == pytest.approx(-q * L * ((3 + phi) / (8 + 2 * phi) - 3 / 8))    # f = −reação
    assert F.sum(axis=0)[:3] == pytest.approx(np.zeros(3), abs=1e-9)          # autoequilibrada


@sem_opensees
def test_galpao_terca_u_rotulada_como_o_interno(tmp_path):
    """Galpão pronto: terças em U (centro de cisalhamento fora do centroide, nucleo/opensees_cisalhamento) rotuladas
    nas pontas e com carga distribuída. A carga vai no elemento axial (sem rótula) do par: ele levava o momento de
    engastamento q·L²/12 à ponta rotulada (esforços 9e-5 e deslocamento 2,7e-4 fora do interno); agora a diferença
    para a condensação do interno é corrigida (nucleo/opensees_rotula) e sobra só o EPS do par de elementos."""
    pj = Projeto.abrir(escrever_s2k(MP.gerar("galpao"), tmp_path / "g.$2k"), tmp_path / "t")
    mod = pj.malha("COMB1")[0]
    assert any((s.ysc or s.zsc) for s in mod.secoes)
    a = pj.rodar("COMB1", "1a", "interno").passos[-1]
    b = pj.rodar("COMB1", "1a", "opensees").passos[-1]
    assert np.abs(b.desloc[:, :3] - a.desloc[:, :3]).max() <= 2e-5 * np.abs(a.desloc[:, :3]).max()
    assert np.abs(b.esforcos - a.esforcos).max() <= 1e-5 * np.abs(a.esforcos).max()
