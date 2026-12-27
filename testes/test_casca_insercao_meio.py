"""Casca-2 (4): ponto de inserção (cardinal), deslocamentos de nó e junta no meio do vão na barra convertida em
cascas (nucleo/casca_conversao).

- cardinal 8 (topo): a casca fica com o centroide d/2 abaixo das juntas, como a barra na análise em barras; balanço
  com carga na ponta: flecha da junta e momento no engaste iguais aos das barras;
- joint offset (Local, 2): o eixo da casca sai deslocado;
- junta no meio do vão (sem partir a barra) com carga nodal: uma estação da malha passa por ela, a seção fica presa
  à junta por corpo rígido e a carga chega à viga (reações P·b/L e P·a/L, flecha perto da das barras)."""
import numpy as np


def _w(m):
    from nucleo.edicao.secoes import secao_para
    return secao_para(m, "W200X26.6", "A36")


def _proj(m, tmp, nome="m"):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    return Projeto.abrir(escrever_s2k(m, tmp / f"{nome}.$2k"), tmp / f"t_{nome}")


def _dois_modos(m, tmp):
    """{modo: (projeto, rodada)} em BARRAS e em CASCAS do mesmo modelo."""
    from nucleo import casca_config as CC
    out = {}
    for modo in ("barras", "cascas"):
        CC.definir_modelo(m, modo)
        pj = _proj(m, tmp, modo)
        out[modo] = (pj, pj.rodar("DEAD", "1a", "interno"))
    return out


def _u3(pj, rod, j):
    from nucleo.saida_sap import tabela_deslocamentos
    return {x["Joint"]: x["U3"] for x in tabela_deslocamentos(pj.sap, pj.mapa("DEAD"), rod.final, "DEAD")}[j]


def _reacoes(pj, rod):
    from nucleo.saida_sap import tabela_reacoes
    return {x["Joint"]: (x["F3"], x["M2"]) for x in tabela_reacoes(pj.sap, pj.mapa("DEAD"), rod.final, "DEAD")}


def test_cardinal_topo_desce_a_casca():
    from nucleo import casca_conversao as CV
    from nucleo import modelador as MD
    m = MD.novo_modelo()
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, 3000, 0, 0)
    f = MD.adicionar_barra(m, a, b, _w(m))
    m.barras[f]["cardinal"] = 8
    mc = CV.converter(m)
    d = m.secoes[m.barras[f]["secao"]]["t3"]
    C = mc.casca_mapa[f]["c"]
    assert np.allclose(C[:, 2], -d / 2) and np.allclose(C[[0, -1], 0], [0.0, 3000.0])
    Z = np.array([mc.juntas[j][2] for j in mc.casca_mapa[f]["juntas"][0]])
    assert abs(Z.max()) < 7.0 and Z.min() < -d + 7.0           # mesa de cima no nível da junta (superfície média)


def test_joint_offset_local_desloca_o_eixo():
    from nucleo import casca_conversao as CV
    from nucleo import modelador as MD
    m = MD.novo_modelo()
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, 3000, 0, 0)
    f = MD.adicionar_barra(m, a, b, _w(m))
    m.barras[f]["jt_off"] = {"sis": "Local", "i": [0.0, 50.0, 0.0], "j": [0.0, 50.0, 0.0]}
    C = CV.converter(m).casca_mapa[f]["c"]
    assert np.allclose(C[:, 2], 50.0)


def test_cardinal_topo_balanco_igual_as_barras(tmp_path):
    from nucleo import modelador as MD
    m = MD.novo_modelo()
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, 3000, 0, 0)
    f = MD.adicionar_barra(m, a, b, _w(m))
    m.barras[f]["cardinal"] = 8
    m.padroes["DEAD"].peso_proprio = 0.0
    MD.definir_apoio(m, a, (True,) * 6)
    MD.carga_nodal(m, "DEAD", b, [0, 0, -1000.0, 0, 0, 0])
    r = _dois_modos(m, tmp_path)
    ub, uc = (_u3(*r[k], b) for k in ("barras", "cascas"))
    assert abs(uc - ub) / abs(ub) < 0.03                        # casca × barra (cortante, empenamento): ~1–2 %
    for k in r:
        F3, M2 = _reacoes(*r[k])[a]
        assert abs(F3 - 1.0) < 1e-6 and abs(M2 + 3.0) < 1e-5     # kN, kN·m: P·L no engaste


def test_junta_no_meio_do_vao_recebe_a_carga(tmp_path):
    from nucleo import casca_conversao as CV
    from nucleo import modelador as MD
    m = MD.novo_modelo()
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, 6000, 0, 0)
    c = MD.adicionar_no(m, 2000, 0, 0)                          # sobre a barra, sem partir
    f = MD.adicionar_barra(m, a, b, _w(m))
    m.padroes["DEAD"].peso_proprio = 0.0
    MD.definir_apoio(m, a, (True, True, True, True, False, False))
    MD.definir_apoio(m, b, (False, True, True, True, False, False))
    MD.carga_nodal(m, "DEAD", c, [0, 0, -10000.0, 0, 0, 0])
    mc = CV.converter(m)
    x = mc.casca_mapa[f]["x"]
    assert np.min(np.abs(x - 2000.0)) < 1e-9 and np.min(np.abs(x - 3000.0)) < 1e-9
    corpos = [q["nos"][0] for q in mc.areas.values() if q["secao"] == "CORPO_CASCA"]
    assert sorted(corpos) == sorted([a, b, c])
    r = _dois_modos(m, tmp_path)
    for k in r:
        R = _reacoes(*r[k])
        assert abs(R[a][0] - 10.0 * 4 / 6) < 1e-5 and abs(R[b][0] - 10.0 * 2 / 6) < 1e-5
    ub, uc = (_u3(*r[k], c) for k in ("barras", "cascas"))
    assert abs(uc - ub) / abs(ub) < 0.03
