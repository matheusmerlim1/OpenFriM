"""Barras → cascas automático (27/dez, nucleo/casca_perfil e nucleo/casca_conversao), conferido com o PRÓPRIO
programa em barras (beam). Diferenças esperadas e tolerâncias:
- I, caixão, tubo (seções duplamente simétricas, carga pelo centro de cisalhamento): só discretização e a seção
  rígida nas pontas — medido ≤ 0,4 % (L = 6 m, L/d ≈ 30); tolerância 1 %;
- U (carga na mesa de cima, fora do centro de cisalhamento): a casca torce como o perfil real; a barra U do programa
  também torce pelo centro de cisalhamento, mas a carga fica no centroide — medido +4,8 % na flecha média da seção
  (biapoiada) e +0,3 % no balanço com carga na junta; tolerâncias 6 % e 1 %;
- pórtico: deslocamento do topo +0,02 %; tolerância 1 %.
Em BARRAS a análise é a de antes, bit a bit."""
import math

import numpy as np
import pytest

from nucleo import casca_config as CC
from nucleo import casca_conversao as CV
from nucleo import casca_perfil as CP
from nucleo import modelador as MD
from nucleo.conversor_sap import montar_mastan
from nucleo.edicao.secoes import secao_para, secao_parametrica
from nucleo.saida_sap import mastan_para_sap6 as S6
from nucleo.solver import resolver_1a_ordem


def _area(g):
    P = g["pts"]
    return sum(np.linalg.norm(P[j] - P[i]) * t for _, ids, t in g["linhas"] for i, j in zip(ids, ids[1:]))


@pytest.mark.parametrize("perfil", ["W200X26.6", "C200X17.1", "HSS168.3X6.4", "BOX"])
def test_paredes_area_e_centroide(perfil):
    m = MD.novo_modelo()
    if perfil == "BOX":
        s = secao_parametrica("BOX", "Box", "A36", 150.0, 100.0, 6.4, 6.4)
    else:
        s = m.secoes[secao_para(m, perfil, "A36")]
    g = CP.secao(s, 30.0)
    assert _area(g) == pytest.approx(s["Area"], rel=0.05)
    P = g["pts"]
    c = sum(np.linalg.norm(P[j] - P[i]) * t * (P[i] + P[j]) / 2
            for _, ids, t in g["linhas"] for i, j in zip(ids, ids[1:])) / _area(g)
    assert np.allclose(c, 0.0, atol=1e-6)


def test_tubo_facetado_mesma_inercia():
    s = {"Shape": "Pipe", "t3": 168.0, "t2": 168.0, "tw": 6.0}
    g = CP.secao(s, 1e3)                                       # 12 lados (o mínimo)
    P = g["pts"]
    I = sum(np.linalg.norm(P[j] - P[i]) * t * (((P[i][0] + P[j][0]) / 2) ** 2 + (P[j][0] - P[i][0]) ** 2 / 12)
            for _, ids, t in g["linhas"] for i, j in zip(ids, ids[1:]))
    r = (168.0 - 6.0) / 2
    assert I == pytest.approx(math.pi * r ** 3 * 6.0, rel=1e-9)
    assert _area(g) == pytest.approx(2 * math.pi * r * 6.0, rel=1e-9)


def test_secao_sem_paredes_continua_barra():
    assert CP.secao({"Shape": "Rectangular", "t3": 50, "t2": 20}, 10) is None


def _viga(perfil, caso, L=6000.0):
    m = MD.novo_modelo()
    if perfil == "BOX":
        m.secoes["BOX"] = secao_parametrica("BOX", "Box", "A36", 150.0, 100.0, 6.4, 6.4)
        sec = "BOX"
    else:
        sec = secao_para(m, perfil, "A36")
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, L, 0, 0)
    f = MD.adicionar_barra(m, a, b, sec)
    m.padroes["DEAD"].peso_proprio = 0.0
    if caso == "bi":
        MD.definir_apoio(m, a, (True, True, True, True, False, False))
        MD.definir_apoio(m, b, (False, True, True, True, False, False))
        MD.carga_distribuida(m, "DEAD", f, "Gravity", 5.0)
    else:
        MD.definir_apoio(m, a, (True,) * 6)
        MD.carga_nodal(m, "DEAD", b, [0, 0, -1000.0, 0, 0, 0])
    return m, f, b


def _flechas(m, f, b, caso):
    mod, mapa = montar_mastan(m, "DEAD")
    r = resolver_1a_ordem(mod)
    if caso == "bal":
        wb = S6(r.desloc[mapa["juntas"][b] - 1])[2]
    else:
        g = mapa["barras"][f]["elementos"]
        wb = S6(r.desloc[mod.barras[g[len(g) // 2] - 1].ni - 1])[2]
    mc = CV.converter(m)
    mod, mapa = montar_mastan(mc, "DEAD")
    r = resolver_1a_ordem(mod)
    assert sum(S6(x)[2] for x in r.reacoes) == pytest.approx(5.0 * 6000.0 if caso == "bi" else 1000.0, rel=1e-5)
    if caso == "bal":
        return wb, S6(r.desloc[mapa["juntas"][b] - 1])[2]
    J = mc.casca_mapa[f]["juntas"]
    k = (J.shape[0] - 1) // 2
    assert mc.casca_mapa[f]["x"][k] == pytest.approx(3000.0)
    return wb, float(np.mean([S6(r.desloc[mapa["juntas"][int(j)] - 1])[2] for j in J[k]]))


@pytest.mark.parametrize("perfil,caso,tol", [("W200X26.6", "bi", 0.01), ("W200X26.6", "bal", 0.01),
                                             ("BOX", "bi", 0.01), ("HSS168.3X6.4", "bal", 0.01),
                                             ("C200X17.1", "bi", 0.06), ("C200X17.1", "bal", 0.01)])
def test_casca_igual_a_barra(perfil, caso, tol):
    m, f, b = _viga(perfil, caso)
    wb, wc = _flechas(m, f, b, caso)
    assert wc == pytest.approx(wb, rel=tol)


def test_refinar_a_malha_converge():
    m, f, b = _viga("W200X26.6", "bal")
    erros = []
    for tam in (200.0, 100.0, 50.0):
        m.verificacao[CV.K_TAM] = tam
        wb, wc = _flechas(m, f, b, "bal")
        erros.append(abs(wc / wb - 1))
    assert erros[0] > erros[1] > erros[2] and erros[2] < 0.003


def test_portico_e_barras_identico(tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    m = MD.novo_modelo()
    sec = secao_para(m, "W200X26.6", "A36")
    p = [MD.adicionar_no(m, x, 0, z) for x, z in ((0, 0), (0, 3000), (4000, 3000), (4000, 0))]
    for i, j in zip(p, p[1:]):
        MD.adicionar_barra(m, i, j, sec)
    for k in (p[0], p[3]):
        MD.definir_apoio(m, k, (True,) * 6)
    m.padroes["DEAD"].peso_proprio = 0.0
    MD.carga_nodal(m, "DEAD", p[1], [5000.0, 0, 0, 0, 0, 0])
    MD.carga_distribuida(m, "DEAD", 2, "Gravity", 10.0)
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "p.$2k"), tmp_path / "t")
    c = pj.combos[0]

    def topo():
        r = pj.rodar(c, "1a", "interno")
        return S6(r.final.desloc[pj.mapa(c)["juntas"][p[1]] - 1]), r
    u0, _ = topo()
    CC.definir_modelo(pj.sap, "cascas")
    pj.atualizar()
    u1, r1 = topo()
    assert u1[0] == pytest.approx(u0[0], rel=0.01)
    assert len(pj.malha_geo(c).cascas) > 100 and not pj.malha_geo(c).barras
    CC.definir_modelo(pj.sap, "barras")
    pj.atualizar()
    u2, _ = topo()
    assert np.array_equal(u0, u2)


def test_tensao_de_flexao_na_mesa_igual_a_M_y_sobre_I(tmp_path):
    """Biapoiada I: σ de membrana da mesa no meio do vão = M·y/I (y = h/2 da linha média da mesa) — a tensão de
    flexão σ = M/W da barra lida na casca (a face externa da mesa dá M·(d/2)/I)."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    m, f, b = _viga("W200X26.6", "bi")
    CC.definir_modelo(m, "cascas")
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "v.$2k"), tmp_path / "t")
    c = pj.combos[0]
    rod = pj.rodar(c, "1a", "interno")
    cas = pj.cascas(c, rod)
    g = pj.geometria(c)
    P = g["pontos"][cas["quads"]].mean(axis=1)                 # centro de cada elemento (SAP)
    s = pj.sap.secoes[pj.sap.barras[f]["secao"]]
    ys = s["t3"] / 2 - s["tf"] / 2
    meio = (np.abs(P[:, 0] - 3000.0) < 60.0) & (np.abs(P[:, 2] - ys) < 1.0)
    M = 5.0 * 6000.0 ** 2 / 8
    sig = M * ys / s["I33"]
    assert meio.any()
    assert np.abs(cas["s11"][meio]).mean() == pytest.approx(sig, rel=0.03) or \
        np.abs(cas["s22"][meio]).mean() == pytest.approx(sig, rel=0.03)
