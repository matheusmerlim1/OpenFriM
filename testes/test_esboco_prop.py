"""Propriedades da entidade do esboço (PropertyManager "Propriedades da linha" do SOLIDWORKS) e os planos na vista
(retângulo do plano e o plano que o raio do cursor acerta) — núcleo, sem Qt."""
import numpy as np
import pytest

from nucleo import arvore_modelo as A
from nucleo import esboco as S
from nucleo import esboco_geo as G
from nucleo import esboco_prop as P
from nucleo import esboco_rel as R
from nucleo import modelador as M

XY = S.plano_base("XY")
XZ = S.plano_base("XZ")


def _linha(m, a=(0, 0), b=(1000, 0), pl=XY):
    S.adicionar_linha(m, pl.para_3d(a), pl.para_3d(b), plano=pl.nome)
    return f"L{S.esboco_do_modelo(m)['linhas'][-1]['id']}"


def test_propriedades_da_linha():
    m = M.novo_modelo()
    ref = _linha(m, (0, 0), (300, 400))
    p = P.propriedades(m, XY, ref)
    assert p["tipo"] == "linha" and p["titulo"] == "Propriedades da linha" and p["ref"] == ref
    assert p["comprimento"] == pytest.approx(500) and p["angulo"] == pytest.approx(53.130102, abs=1e-5)
    assert np.allclose(p["a"], (0, 0)) and np.allclose(p["b"], (300, 400))
    assert p["relacoes"] == [] and p["estado"] == "sub" and p["estado_txt"] == "Subdefinida"
    assert not p["construcao"] and p["perfil"] == "" and p["plano"] == XY.nome


def test_linha_da_origem_horizontal_com_cota_fica_preta():
    """Como no SOLIDWORKS: ponta na origem + Horizontal + comprimento = totalmente definida (preta)."""
    m = M.novo_modelo()
    ref = _linha(m)
    R.adicionar_relacao(m, "horizontal", [ref])
    assert P.estado_de(m, ref) == "sub"
    R.adicionar_cota(m, "comprimento", [ref], 1000)
    p = P.propriedades(m, XY, ref)
    assert p["estado"] == "def" and p["estado_txt"] == "Totalmente definida"
    assert [t for t, _, _ in p["relacoes"]] == ["rel", "cota"] and "Horizontal" in p["relacoes"][0][2]


def test_relacoes_de_inclui_as_das_pontas_e_nao_as_de_outras():
    m = M.novo_modelo()
    l1 = _linha(m, (0, 0), (1000, 0))
    l2 = _linha(m, (0, 500), (1000, 800))
    R.adicionar_relacao(m, "paralela", [l1, l2])
    R.adicionar_cota(m, "comprimento", [l1], 1000)
    assert len(P.relacoes_de(m, l1)) == 2 and len(P.relacoes_de(m, l2)) == 1
    assert len(P.relacoes_de(m, l1 + ".a")) == 2                                 # a ponta mostra as da linha


def test_propriedades_do_arco_e_do_ponto():
    m = M.novo_modelo()
    o = G.circulo(m, XZ, (1000, 500), (1250, 500))
    p = P.propriedades(m, XZ, f"A{o['id']}")
    assert p["tipo"] == "arco" and p["titulo"] == "Propriedades do círculo" and p["raio"] == pytest.approx(250)
    assert np.allclose(p["c"], (1000, 500))
    q = G.ponto(m, XZ, (200, 300))
    p = P.propriedades(m, XZ, f"P{q['id']}")
    assert p["tipo"] == "ponto" and np.allclose(p["p"], (200, 300))
    assert P.propriedades(m, XZ, "L999") is None


def test_mudar_comprimento_e_angulo_respeita_relacoes():
    m = M.novo_modelo()
    ref = _linha(m)
    R.adicionar_relacao(m, "horizontal", [ref])
    P.mudar_linha(m, XY, ref, comprimento=2500)
    p = P.propriedades(m, XY, ref)
    assert p["comprimento"] == pytest.approx(2500, abs=1e-3) and np.allclose(p["a"], (0, 0), atol=1e-3)
    with pytest.raises(ValueError):                                             # ângulo contra a relação Horizontal
        P.mudar_linha(m, XY, ref, angulo=30)


def test_mudar_pontas_sem_relacao_e_recusa_quando_definida():
    m = M.novo_modelo()
    ref = _linha(m)
    P.mudar_linha(m, XY, ref, a=(100, 100), b=(600, 100))
    p = P.propriedades(m, XY, ref)
    assert np.allclose(p["a"], (100, 100)) and np.allclose(p["b"], (600, 100))
    m2 = M.novo_modelo()
    r2 = _linha(m2)
    R.adicionar_relacao(m2, "horizontal", [r2])
    R.adicionar_cota(m2, "comprimento", [r2], 1000)
    with pytest.raises(ValueError):
        P.mudar_linha(m2, XY, r2, comprimento=10)
    with pytest.raises(ValueError):
        P.mudar_linha(m2, XY, r2, comprimento=0)


def test_mudar_linha_membro_recusa():
    m = M.novo_modelo()
    ref = _linha(m)
    S.membro_estrutural(m, [0], "W250X32.7")
    with pytest.raises(ValueError, match="membro"):
        P.mudar_linha(m, XY, ref, comprimento=50)


def test_angulo_no_plano():
    assert P.angulo_no_plano(XY, (0, 0, 0), (0, 10, 0)) == pytest.approx(90)
    assert P.angulo_no_plano(XY, (0, 0, 0), (-10, 0, 0)) == pytest.approx(180)
    assert P.angulo_no_plano(XY, (0, 0, 0), (0, -10, 0)) == pytest.approx(270)


def test_retangulo_do_plano_cobre_o_modelo():
    m = M.novo_modelo()
    C4 = A.retangulo_plano(m, XY)
    assert C4.shape == (4, 3) and np.allclose(C4[:, 2], 0) and np.allclose(np.abs(C4[:, :2]), 1000)  # mínimo
    _linha(m, (0, 0), (8000, 0))
    C4 = A.retangulo_plano(m, XY)
    assert np.allclose(np.abs(C4[:, :2]), 8000 * 1.15)
    assert np.allclose([XZ.distancia(c) for c in A.retangulo_plano(m, XZ)], 0)


def test_plano_no_raio():
    m = M.novo_modelo()
    planos = S.planos_do_modelo(m)
    # olhando de cima (Z+ para baixo) perto da origem: acerta o XY (os outros dois ficam de lado)
    assert A.plano_no_raio(m, (300, 200, 10000), (300, 200, -10000), planos) == XY.nome
    # olhando de frente (Y): acerta o XZ
    assert A.plano_no_raio(m, (300, -10000, 200), (300, 10000, 200), planos) == XZ.nome
    # fora de todos os retângulos: nada
    assert A.plano_no_raio(m, (90000, 90000, 10000), (90000, 90000, -10000), planos) is None
    # o mais perto da câmera ganha: raio inclinado que atravessa XY e YZ
    assert A.plano_no_raio(m, (1500, 300, 1000), (-1500, 300, -2000), planos) == XY.nome
    assert A.plano_no_raio(m, (-1500, 300, -2000), (1500, 300, 1000), planos) == "Plano YZ (X = 0)"


def test_nomes_e_estado_da_selecao_multipla():
    from nucleo import esboco_prop as PR
    assert PR.nome_ref("L3") == "Linha3" and PR.nome_ref("L3.b") == "Ponto (L3 fim)"
    assert PR.nome_ref("A2") == "Arco2" and PR.nome_ref("P4") == "Ponto4" and PR.nome_ref("O") == "Origem"
    assert PR.nome_ref("A2.c") == "Ponto (A2 centro)"
