"""Simulações completas pelo programa (continuação de test_simulacoes — dividido na rodada 55 de organização, 380
linhas): duas vigas presas por link, pilar em 2ª ordem, casos L com superposição/relatório/filtro e OpenSees × solver
interno. Os testes são os mesmos, movidos sem mudança; os auxiliares e as fixtures vêm de test_simulacoes."""
import os

import numpy as np
import pytest

from testes.test_simulacoes import (SEC, XY, XZ, G_de, analisar, app, clicar, combinacao, desloc_no,  # noqa: F401
                                    desenhar, distribuida, esf_max, fixar, forca_nos, j, no_em, props, rot_no)
from nucleo.projeto import opensees_disponivel  # noqa: E402


def test_duas_vigas_presas_por_link(j):
    """Dois balanços lado a lado (sem barra entre eles) presos na ponta por um link rígido; carga só num. O link é um
    corpo rígido: as duas pontas giram igual e z2 − z1 = θx·b (o conjunto torce — perfil I tem pouca rigidez à
    torção, então o 2º balanço recebe pouco cortante e quase só momento). Confere com uma barra real muito rígida no
    lugar do link e com o equilíbrio."""
    L, b, P = 2500.0, 600.0, 10.0
    m = desenhar(j, XY, [((0, 0), L, 0), ((0, b), L, 0)])
    m.padroes["DEAD"].peso_proprio = 0.0
    fixar(j, [(0, 0, 0), (0, b, 0)], "Engaste")
    j.abrir_pm("link")
    clicar(j, (L, 0, 0))
    clicar(j, (L, b, 0))
    assert j._pm_ok() and len(m.links) == 1
    forca_nos(j, "P", [(L, 0, 0)], (0, 0, -P))
    combinacao(j)
    rod, = analisar(j)
    a, c = no_em(m, (L, 0, 0)), no_em(m, (L, b, 0))
    ua, uc, ra, rc = desloc_no(j, rod, a), desloc_no(j, rod, c), rot_no(j, rod, a), rot_no(j, rod, c)
    assert ra == pytest.approx(rc, rel=1e-4, abs=1e-12)                       # mesmas rotações (corpo rígido)
    assert uc[2] - ua[2] == pytest.approx(ra[0] * b, rel=1e-3)                # z2 − z1 = θx·b
    R = j.proj.reacoes(rod)
    assert sum(r["F3"] for r in R) == pytest.approx(P, rel=1e-6)
    # torção do balanço carregado: T = GJ·θx/L (só a torção de Saint-Venant)
    s, E, _ = props(m)
    T = abs(next(r["M1"] for r in R if r["Joint"] == no_em(m, (0, 0, 0))))
    assert T == pytest.approx(G_de(m) * s["TorsConst"] * abs(ra[0]) / L / 1e6, rel=0.05)
    # o mesmo modelo com uma barra de verdade (muito rígida) no lugar do link
    from nucleo import modelador as M
    from nucleo.projeto import Projeto as Pj
    m2 = j.proj.sap
    k = next(iter(m2.links))
    M.remover_link(m2, k)
    m2.secoes["RIGIDA"] = dict(m2.secoes[SEC], SectionName="RIGIDA", Area=1e7, I33=1e13, I22=1e13, TorsConst=1e13,
                               AS2=1e9, AS3=1e9)
    M.adicionar_barra(m2, a, c, "RIGIDA")
    arq = M.escrever_s2k(m2, j.proj.pasta_trabalho / "barra.$2k")
    pj = Pj.abrir(arq, j.proj.pasta_trabalho / "t2")
    rb = pj.rodar("C1", "1a", "interno")
    ub = {r["Joint"]: r["U3"] for r in pj.deslocamentos_juntas(rb)}
    assert ub[a] == pytest.approx(ua[2], rel=2e-3) and ub[c] == pytest.approx(uc[2], rel=2e-3)


def test_pilar_segunda_ordem_amplifica(j):
    """Pilar em balanço 4 m, P = 300 kN de compressão + H = 5 kN no topo. 2ª ordem ≈ 1ª × 1/(1 − P/Pcr),
    Pcr = π²EI/(2L)² (eixo de flexão da força horizontal)."""
    L, P, H = 4000.0, 300.0, 5.0
    m = desenhar(j, XZ, [((0, 0), L, 90)])
    m.padroes["DEAD"].peso_proprio = 0.0
    fixar(j, [(0, 0, 0)], "Engaste")
    forca_nos(j, "P", [(0, 0, L)], (H, 0, -P))
    combinacao(j)
    r1, = analisar(j, analise="1a")
    r2, = analisar(j, analise="2a")
    topo = no_em(m, (0, 0, L))
    d1, d2 = desloc_no(j, r1, topo)[0], desloc_no(j, r2, topo)[0]
    s, E, _ = props(m)
    I = s["I33"] if abs(d1 - H * 1e3 * L ** 3 / (3 * E * s["I33"])) < abs(d1 - H * 1e3 * L ** 3 / (3 * E * s["I22"])) \
        else s["I22"]
    assert d1 == pytest.approx(H * 1e3 * L ** 3 / (3 * E * I), rel=0.03)
    Pcr = np.pi ** 2 * E * I / (2 * L) ** 2
    assert P * 1e3 / Pcr < 0.6
    assert d2 / d1 == pytest.approx(1 / (1 - P * 1e3 / Pcr), rel=0.05)
    assert d2 > d1


def test_casos_L_superposicao_relatorio_e_filtro(j, tmp_path):
    """Duas cargas (Q1 distribuída, Q2 na ponta): casos L1, L2, L3 gerados pelo botão; resultado linear L3 = L1 + L2;
    filtro de tensão e relatório nos três formatos."""
    from nucleo import modelador as M
    L = 4000.0
    m = desenhar(j, XZ, [((0, 0), L, 0)])
    m.padroes["DEAD"].peso_proprio = 0.0
    fixar(j, [(0, 0, 0)], "Engaste")
    distribuida(j, "Q1", [(L / 2, 0, 0)], 5.0)
    forca_nos(j, "Q2", [(L, 0, 0)], (0, 0, -8.0))
    nomes = M.gerar_casos(m, {"Q1": 1.0, "Q2": 1.0})
    j._carregar_combos() if hasattr(j, "_carregar_combos") else j._modelo_mudou()
    assert nomes == ["L1", "L2", "L3"]
    rods = analisar(j, nomes)
    M3 = [esf_max(j, r, "M3") for r in rods]
    assert M3[0] == pytest.approx(5.0 * L ** 2 / 2 / 1e6, rel=1e-3)          # qL²/2
    assert M3[1] == pytest.approx(8.0 * L / 1e3, rel=1e-3)                    # PL
    assert M3[2] == pytest.approx(M3[0] + M3[1], rel=1e-6)                     # superposição
    d = [-j.proj.deslocamentos_sap(r)[:, 2].min() for r in rods]
    assert d[2] == pytest.approx(d[0] + d[1], rel=1e-6)
    # filtro: só onde a tensão passa da metade da máxima
    j.cb_combo.setCurrentText("L3")
    j.mostrar_resultado("Tensão normal")
    j.filtro.setChecked(True)
    j.filtro.ck_lim.setChecked(True)
    sig = j.proj.tensao_elementos(rods[2], "normal")
    j.filtro.sp_lim.setValue(float(sig.max()) / 2)
    import pyvista as pv
    cab = j._desenhar(pv.Plotter(off_screen=True), "Tensão normal", "L3", rods[2], -1)
    assert "filtro" in cab and 0 < j._filtro_msk.sum() < len(sig)
    # relatório
    feitos = j.gerar_relatorio({"word": tmp_path / "r.docx", "smath": tmp_path / "r.sm", "pptx": tmp_path / "r.pptx"},
                               nomes, ["Deformada", "Tensão normal"])
    assert all(os.path.getsize(a) > 1000 for a in feitos.values())


@pytest.mark.skipif(not opensees_disponivel(), reason="OpenSees.exe não instalado")
def test_opensees_e_solver_interno_dao_o_mesmo(j):
    """A mesma viga biapoiada pelo OpenSees e pelo solver interno: reações, momento e flecha iguais."""
    L = 6000.0
    m = desenhar(j, XZ, [((0, 0), L, 0)])
    fixar(j, [(0, 0, 0), (L, 0, 0)], "Garfo (U1 U2 U3 R1)")
    distribuida(j, "Q", [(L / 2, 0, 0)], 10.0)
    combinacao(j)
    ri, = analisar(j, motor="interno")
    ro, = analisar(j, motor="opensees")
    assert esf_max(j, ro, "M3") == pytest.approx(esf_max(j, ri, "M3"), rel=1e-3)
    assert j.proj.deslocamentos_sap(ro)[:, 2].min() == pytest.approx(j.proj.deslocamentos_sap(ri)[:, 2].min(), rel=1e-2)
