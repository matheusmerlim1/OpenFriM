"""Testes unitários do solver interno (nucleo/solver.py) contra soluções fechadas de resistência dos materiais.

Unidades: N, mm. Seção retangular fictícia, só para ter números redondos.
"""
import math

import numpy as np
import pytest

from nucleo.modelo import Barra, Ligacao, Material, Modelo, No, Secao
from nucleo.solver import eixos_locais, resolver_1a_ordem, resolver_2a_ordem

E, NU = 200_000.0, 0.3
A, IZ, IY, J = 5_000.0, 4.0e7, 1.0e7, 2.0e5
L = 3_000.0
ENGASTE = (True,) * 6


def _modelo(n_el=1, comprimento=L, apoio_i=ENGASTE, apoio_j=(False,) * 6, eixo="X"):
    """Barra reta de n_el elementos ao longo de X (ou Y), nó 1 = início."""
    v = np.array({"X": [1, 0, 0], "Y": [0, 1, 0], "Z": [0, 0, 1]}[eixo], float)
    nos = []
    for k in range(n_el + 1):
        p = v * comprimento * k / n_el
        r = apoio_i if k == 0 else (apoio_j if k == n_el else (False,) * 6)
        nos.append(No(k + 1, *p, restricao=r))
    m = Modelo(nos=nos, secoes=[Secao(1, "R", A, IZ, IY, J, 0.0, 0.0, 0.0)], materiais=[Material(1, "aço", E, NU, 250.0)])
    m.barras = [Barra(k + 1, k + 1, k + 2, 1, 1) for k in range(n_el)]
    return m


def _carga(m, no, **f):
    idx = dict(Fx=0, Fy=1, Fz=2, Mx=3, My=4, Mz=5)
    c = list(m.no(no).carga)
    for k, v in f.items():
        c[idx[k]] = v
    m.no(no).carga = tuple(c)


# ---------------------------------------------------------------- eixos locais

def test_eixos_locais_ortonormais_e_beta():
    T = eixos_locais(np.zeros(3), np.array([1.0, 2.0, 3.0]), beta=0.4)
    assert np.allclose(T @ T.T, np.eye(3))
    assert np.allclose(np.cross(T[0], T[1]), T[2])


def test_eixos_locais_barra_vertical_usa_menos_x_subindo_e_descendo():
    for sinal in (1, -1):
        T = eixos_locais(np.zeros(3), np.array([0.0, sinal * 5.0, 0.0]))
        assert np.allclose(T[1], [-1, 0, 0])


# ---------------------------------------------------------------- 1ª ordem

def test_balanco_carga_na_ponta_flecha_pl3_3ei():
    m = _modelo()
    P = -10_000.0
    _carga(m, 2, Fy=P)
    r = resolver_1a_ordem(m)
    assert r.desloc[1, 1] == pytest.approx(P * L**3 / (3 * E * IZ), rel=1e-9)
    assert r.desloc[1, 5] == pytest.approx(P * L**2 / (2 * E * IZ), rel=1e-9)
    assert r.reacoes[0, 1] == pytest.approx(-P)                     # equilíbrio vertical
    assert r.reacoes[0, 5] == pytest.approx(-P * L)                 # momento no engaste


def test_balanco_eixo_fraco_usa_iy():
    m = _modelo()
    _carga(m, 2, Fz=1_000.0)
    r = resolver_1a_ordem(m)
    assert r.desloc[1, 2] == pytest.approx(1_000.0 * L**3 / (3 * E * IY), rel=1e-9)


def test_axial_pl_ea():
    m = _modelo()
    _carga(m, 2, Fx=50_000.0)
    r = resolver_1a_ordem(m)
    assert r.desloc[1, 0] == pytest.approx(50_000.0 * L / (E * A), rel=1e-12)


def test_torcao_tl_gj():
    m = _modelo()
    _carga(m, 2, Mx=1.0e6)
    r = resolver_1a_ordem(m)
    G = E / (2 * (1 + NU))
    assert r.desloc[1, 3] == pytest.approx(1.0e6 * L / (G * J), rel=1e-9)


def test_biapoiada_carga_uniforme_flecha_5ql4():
    m = _modelo(n_el=2, apoio_i=(True, True, True, True, False, False), apoio_j=(False, True, True, False, False, False))
    q = -2.0                                                         # N/mm em y' (= −Y global)
    for b in m.barras:
        b.carga_unif = (0.0, q, 0.0)
    r = resolver_1a_ordem(m)
    assert r.desloc[1, 1] == pytest.approx(5 * q * L**4 / (384 * E * IZ), rel=1e-9)
    assert r.reacoes[0, 1] + r.reacoes[2, 1] == pytest.approx(-q * L)
    assert r.esforcos[0, 11] == pytest.approx(-q * L**2 / 8, rel=1e-9) or \
        abs(r.esforcos[0, 11]) == pytest.approx(abs(q) * L**2 / 8, rel=1e-9)


def test_rotula_na_ponta_vira_biapoiada():
    """Ligação rotulada em j: o momento lá é zero."""
    m = _modelo(apoio_j=(True, True, True, False, False, False))
    m.barras[0].lig_j = Ligacao(kz=0.0, ky=0.0)
    m.barras[0].carga_unif = (0.0, -1.0, 0.0)
    r = resolver_1a_ordem(m)
    assert abs(r.esforcos[0, 11]) < 1e-6
    assert abs(r.esforcos[0, 5]) == pytest.approx(1.0 * L**2 / 8, rel=1e-9)   # engastada-apoiada: qL²/8 no engaste


def test_recalque_biengastada_reacao_12ei_delta_l3():
    m = _modelo(apoio_j=ENGASTE)
    delta = -10.0
    m.no(2).recalque = (0.0, delta, 0.0, 0.0, 0.0, 0.0)
    r = resolver_1a_ordem(m)
    assert r.desloc[1, 1] == pytest.approx(delta)
    assert r.reacoes[1, 1] == pytest.approx(12 * E * IZ * delta / L**3, rel=1e-9)
    assert r.reacoes[0, 1] == pytest.approx(-r.reacoes[1, 1])


def test_deformacao_axial_imposta_biengastada_da_ea_epsilon():
    m = _modelo(apoio_j=ENGASTE)
    eps = 5e-4
    m.barras[0].temperatura = (eps, 0.0, 0.0, 1.0)
    r = resolver_1a_ordem(m)
    assert np.allclose(r.desloc, 0.0)
    assert abs(r.reacoes[0, 0]) == pytest.approx(E * A * eps, rel=1e-9)
    assert r.reacoes[0, 0] == pytest.approx(-r.reacoes[1, 0])


def test_deformacao_axial_livre_alonga_epsilon_l():
    m = _modelo()
    m.barras[0].temperatura = (5e-4, 0.0, 0.0, 1.0)
    r = resolver_1a_ordem(m)
    assert r.desloc[1, 0] == pytest.approx(5e-4 * L, rel=1e-9)
    assert np.allclose(r.reacoes, 0.0, atol=1e-6)


def test_pilar_vertical_equilibrio_global():
    m = _modelo(n_el=3, eixo="Y")
    _carga(m, 4, Fx=1_000.0, Fy=-20_000.0, Fz=500.0)
    r = resolver_1a_ordem(m)
    F = np.array([no.carga for no in m.nos]).sum(axis=0)
    assert np.allclose(r.reacoes[:, :3].sum(axis=0), -F[:3])


def test_cantoneira_beta_acopla_eixos():
    """Seção girada (β = 30°): carga em Y produz deslocamento fora do plano (não pode usar o atalho de pórtico plano)."""
    m = _modelo()
    m.barras[0].beta = math.radians(30)
    _carga(m, 2, Fy=-1_000.0)
    r = resolver_1a_ordem(m)
    assert abs(r.desloc[1, 2]) > 1e-6


def test_estrutura_plana_ignora_gdl_fora_do_plano():
    m = _modelo(apoio_i=(True, True, False, False, False, True))     # só restringe o plano XY
    _carga(m, 2, Fy=-1_000.0)
    r = resolver_1a_ordem(m)                                         # sem singularidade: trava UZ, RX, RY
    assert np.isfinite(r.desloc).all()


# ---------------------------------------------------------------- 2ª ordem

def _balanco_comprimido(P, n_el=8):
    m = _modelo(n_el=n_el, eixo="Y")
    _carga(m, n_el + 1, Fy=-P, Fx=100.0)
    return m


def test_2a_ordem_amplifica_como_1_sobre_1_menos_p_pcr():
    m1 = _balanco_comprimido(0.0)
    d0 = resolver_1a_ordem(m1).desloc[-1, 0]
    # descobre qual inércia governa a flecha em X (depende dos eixos da barra vertical)
    I = 100.0 * L**3 / (3 * E * d0)
    Pcr = math.pi**2 * E * I / (4 * L**2)
    P = 0.3 * Pcr
    d2 = resolver_2a_ordem(_balanco_comprimido(P)).desloc[-1, 0]
    assert d2 / d0 == pytest.approx(1 / (1 - P / Pcr), rel=0.03)


def test_2a_ordem_sem_axial_igual_1a():
    m = _modelo()
    _carga(m, 2, Fy=-1_000.0)
    assert np.allclose(resolver_2a_ordem(m).desloc, resolver_1a_ordem(m).desloc)


def test_2a_ordem_com_recalque():
    m = _modelo(apoio_j=ENGASTE)
    m.no(2).recalque = (0.0, -10.0, 0.0, 0.0, 0.0, 0.0)
    r = resolver_2a_ordem(m)
    assert r.desloc[1, 1] == pytest.approx(-10.0)
    assert r.reacoes[1, 1] == pytest.approx(12 * E * IZ * -10.0 / L**3, rel=1e-6)


def test_2a_ordem_com_barra_rotulada_sem_forca_normal():
    """Regressão (13/dez): K_G nula numa barra rotulada dava 'Singular matrix'."""
    m = _modelo(apoio_j=(True, True, True, False, False, False))
    m.barras[0].lig_j = Ligacao(kz=0.0, ky=0.0)
    m.barras[0].carga_unif = (0.0, -1.0, 0.0)
    assert np.allclose(resolver_2a_ordem(m).esforcos, resolver_1a_ordem(m).esforcos)


def test_sistema_grande_esparso_igual_ao_cheio(monkeypatch):
    from nucleo import solver as S
    m = _balanco_comprimido(50_000.0, n_el=20)
    cheio, lam = S.resolver_2a_ordem(m).desloc, S.flambagem_elastica(m)[0]
    monkeypatch.setattr(S, "GDL_ESPARSO", 10)
    assert np.allclose(S.resolver_2a_ordem(m).desloc, cheio) and np.allclose(S.flambagem_elastica(m)[0], lam)
    assert lam[0] == pytest.approx(math.pi**2 * E * IY / (4 * L**2) / 50_000.0, rel=0.01)


def test_matriz_esparsa_igual_a_cheia(monkeypatch):
    """Andaime com milhares de nós (andaime real, 15/dez): a matriz cheia pedia 22 GB; acima de GDL_ESPARSO a montagem é
    esparsa — o resultado tem de ser o mesmo da cheia."""
    from nucleo import solver as SV
    mod = _modelo(n_el=150)
    _carga(mod, len(mod.nos), Fy=-1000.0, Fz=500.0)
    assert 6 * len(mod.nos) > SV.GDL_ESPARSO
    esp = resolver_1a_ordem(mod)
    monkeypatch.setattr(SV, "GDL_ESPARSO", 10 ** 9)
    cheia = resolver_1a_ordem(mod)
    assert np.allclose(esp.desloc, cheia.desloc, rtol=1e-6, atol=1e-8)
    assert np.allclose(esp.reacoes, cheia.reacoes, atol=1e-3) and np.allclose(esp.esforcos, cheia.esforcos, atol=1e-2)
