"""Links do SAP2000 (09/dez): prender uma peça a outra por nós não conectados — leitura, gravação e análise."""
import math

import numpy as np
import pytest

from nucleo import conversor_sap as C
from nucleo import modelador as M
from nucleo import opensees as O
from nucleo import solver as S
from nucleo.leitor_s2k import ler_tabelas

P = 10_000.0          # N
L = 2000.0            # mm
SEC = "W150X29.8"


def _no(m, x, y, z):
    """Nó novo mesmo no lugar de outro (adicionar_no reaproveita o nó coincidente)."""
    j = M._proximo(m.juntas)
    m.juntas[j] = np.array([x, y, z], float)
    return j


def _base(peso=0.0):
    m = M.novo_modelo()
    m.padroes["DEAD"].peso_proprio = peso
    m.secoes[SEC] = M.secao_catalogo(SEC, "A36")
    m.padroes["P"] = M.Padrao("P")
    m.combos["C1"] = {"tipo": "Linear Add", "aco": None, "casos": [("P", 1.0)]}
    return m


def _rodar(m):
    mod, mapa = C.montar_mastan(m, "C1")
    return S.resolver_1a_ordem(mod), mod, mapa


def _reacao(r, mapa, j):
    return r.reacoes[mapa["juntas"][j] - 1]


def _EI(m):
    s = m.secoes[SEC]
    return m.materiais["A36"]["E"] * s["I33"]


def test_link_rigido_com_comprimento_prende_a_peca_solta():
    """Balanço A (engastado) + peça B sem nó em comum, presa por link rígido de 100 mm: a carga em B chega ao apoio."""
    m = _base()
    a1, a2 = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, L, 0, 0)
    b1, b2 = M.adicionar_no(m, L, 0, 100), M.adicionar_no(m, 2 * L, 0, 100)
    M.adicionar_barra(m, a1, a2, SEC)
    M.adicionar_barra(m, b1, b2, SEC)
    M.definir_apoio(m, a1, M.APOIOS["Engaste"])
    k = M.adicionar_link(m, a2, b1, M.prop_link_para(m, M.TIPOS_LINK["Rígido"]))
    M.carga_nodal(m, "P", b2, [0, 0, -P, 0, 0, 0])
    assert M.validar(m) == []
    r, mod, mapa = _rodar(m)
    R = _reacao(r, mapa, a1)
    assert R[1] == pytest.approx(P, rel=1e-6)                            # MASTAN2: Y = Z do SAP2000
    assert abs(R[5]) == pytest.approx(P * 2 * L, rel=1e-6)               # momento do balanço todo
    assert mapa["links"] == {k: mod.barras[-1].id}
    assert mapa["inativos"] == [] and mapa["avisos"] == []


def test_sem_link_a_peca_solta_nao_se_liga():
    """Regressão: antes o link era ignorado (só um aviso) e a peça presa por ele ficava solta."""
    m = _base()
    a1, a2 = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, L, 0, 0)
    b1 = M.adicionar_no(m, L, 0, 100)
    M.adicionar_barra(m, a1, a2, SEC)
    M.definir_apoio(m, a1, M.APOIOS["Engaste"])
    M.carga_nodal(m, "P", b1, [0, 0, -P, 0, 0, 0])
    r, _, mapa = _rodar(m)
    assert b1 in mapa["inativos"] and _reacao(r, mapa, a1)[1] == pytest.approx(0.0)
    M.adicionar_link(m, a2, b1, M.prop_link_para(m, [True] * 6))
    r, _, mapa = _rodar(m)
    assert mapa["inativos"] == [] and _reacao(r, mapa, a1)[1] == pytest.approx(P, rel=1e-6)


def test_link_rigido_de_comprimento_nulo_junta_os_nos():
    """Dois nós no mesmo lugar com link rígido = viga contínua: flecha PL³/3EI no balanço de 2L."""
    m = _base()
    a1, a2 = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, L, 0, 0)
    b1 = _no(m, L, 0, 0)
    b2 = M.adicionar_no(m, 2 * L, 0, 0)
    M.adicionar_barra(m, a1, a2, SEC)
    M.adicionar_barra(m, b1, b2, SEC)
    M.definir_apoio(m, a1, M.APOIOS["Engaste"])
    M.adicionar_link(m, a2, b1, M.prop_link_para(m, M.TIPOS_LINK["Rígido"]))
    M.carga_nodal(m, "P", b2, [0, 0, -P, 0, 0, 0])
    r, mod, mapa = _rodar(m)
    assert mapa["juntas"][a2] == mapa["juntas"][b1] and not mod.vinculos
    flecha = -r.desloc[mapa["juntas"][b2] - 1][1]
    s = m.secoes[SEC]
    G = m.materiais["A36"]["E"] / (2 * (1 + m.materiais["A36"]["nu"]))
    esperado = P * (2 * L) ** 3 / (3 * _EI(m)) + P * 2 * L / (G * s["AS2"])   # Timoshenko (cortante)
    assert flecha == pytest.approx(esperado, rel=1e-3)


def test_link_rotulado_de_comprimento_nulo_transmite_forca_e_nao_momento():
    """Dois balanços de comprimento L, um contra o outro, unidos por link rotulado (nulo), carga P na união:
    cada engaste leva P/2 e momento P·L/2 (rígido seria viga biengastada: P·2L/8)."""
    m = _base()
    a1, a2 = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, L, 0, 0)
    b1 = _no(m, L, 0, 0)
    b2 = M.adicionar_no(m, 2 * L, 0, 0)
    M.adicionar_barra(m, a1, a2, SEC)
    M.adicionar_barra(m, b1, b2, SEC)
    M.definir_apoio(m, a1, M.APOIOS["Engaste"])
    M.definir_apoio(m, b2, M.APOIOS["Engaste"])
    M.adicionar_link(m, a2, b1, M.prop_link_para(m, M.TIPOS_LINK["Rotulado"]))
    M.carga_nodal(m, "P", a2, [0, 0, -P, 0, 0, 0])
    r, mod, mapa = _rodar(m)
    assert len(mod.vinculos) == 1
    for j in (a1, b2):
        R = _reacao(r, mapa, j)
        assert R[1] == pytest.approx(P / 2, rel=1e-4)
        assert abs(R[5]) == pytest.approx(P * L / 2, rel=1e-4)
    # rígido, para comparar
    m.props_link[m.links[1]["prop"]]["gdl"] = [True] * 6
    r, _, mapa = _rodar(m)
    assert abs(_reacao(r, mapa, a1)[5]) == pytest.approx(P * 2 * L / 8, rel=1e-4)


def test_link_rotulado_com_comprimento_vira_rotula_na_ponta_j():
    m = _base()
    a1, a2, b1 = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, L, 0, 0), M.adicionar_no(m, L, 0, 100)
    M.adicionar_barra(m, a1, a2, SEC)
    M.definir_apoio(m, a1, M.APOIOS["Engaste"])
    M.adicionar_link(m, a2, b1, M.prop_link_para(m, M.TIPOS_LINK["Rotulado"]))
    mod, mapa = C.montar_mastan(m, "C1")
    b = mod.barras[mapa["links"][1] - 1]
    assert b.lig_j.kz == 0 and b.lig_j.ky == 0 and math.isinf(b.lig_i.kz)
    sl = mod.secoes[b.secao - 1]
    assert sl.nome == "RIGIDO_LINK"                           # mais rígido que o trecho rígido de barra
    sr = next(s for s in mod.secoes if s.nome == "RIGIDO")
    assert sl.Izz == pytest.approx(sr.Izz * C.LINK_FATOR) and sl.J == pytest.approx(sr.J * C.LINK_FATOR)


def test_mola_vira_mola_e_gap_rigido_com_aviso():
    m = _base()
    a1, a2, b1 = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, L, 0, 0), M.adicionar_no(m, L, 0, 100)
    M.adicionar_barra(m, a1, a2, SEC)
    M.definir_apoio(m, a1, M.APOIOS["Engaste"])
    M.definir_prop_link(m, "MOLA", [500.0, True, True, True, True, True])
    M.adicionar_link(m, a2, b1, "MOLA")
    _, mapa = C.montar_mastan(m, "C1")
    assert not any("rigidez finita" in a for a in mapa["avisos"])   # erros-26: mola de verdade (links_comprimento)
    m.props_link["MOLA"]["tipo"] = "Gap"
    _, mapa = C.montar_mastan(m, "C1")
    assert any("gap" in a for a in mapa["avisos"])


def test_s2k_ida_e_volta(tmp_path):
    m = _base()
    a1, a2, b1 = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, L, 0, 0), M.adicionar_no(m, L, 0, 100)
    c1 = _no(m, L, 0, 100)
    M.adicionar_barra(m, a1, a2, SEC)
    M.definir_apoio(m, a1, M.APOIOS["Engaste"])
    M.adicionar_link(m, a2, b1, M.prop_link_para(m, M.TIPOS_LINK["Rígido"]), ang=30.0)
    M.definir_prop_link(m, "MOLA", [250.0, None, True, 1.5e9, None, None])
    M.adicionar_link(m, b1, c1, "MOLA")
    M.definir_prop_link(m, "GAP1", [800.0, None, None, None, None, None], tipo="Gap")
    m.props_link["GAP1"]["abertura"] = [2.0, 0, 0, 0, 0, 0]
    M.adicionar_link(m, a1, c1, "GAP1")
    arq = M.escrever_s2k(m, tmp_path / "links.$2k")
    T = ler_tabelas(arq)
    assert len(T["CONNECTIVITY - LINK"]) == 3
    n = C.ler_sap(arq)
    assert n.links == m.links
    assert n.props_link["LINK_RIGIDO"]["gdl"] == [True] * 6
    assert n.props_link["MOLA"]["gdl"] == [250.0, None, True, 1.5e9, None, None]
    assert n.props_link["GAP1"]["tipo"] == "Gap" and n.props_link["GAP1"]["gdl"][0] == 800.0
    assert n.props_link["GAP1"]["abertura"][0] == pytest.approx(2.0)
    assert not any("link" in a for a in n.avisos)


def test_le_tabelas_do_sap_em_kN_m():
    """Formato do SAP2000 (MC IÇAMENTO, 09/dez): GDL ausente = livre; Fixed=Yes = rígido; TransKE/RotKE convertidos."""
    T = {"PROGRAM CONTROL": [{"CurrUnits": "KN, m, C"}],
         "JOINT COORDINATES": [{"Joint": 1, "GlobalX": 0, "GlobalY": 0, "GlobalZ": 0},
                               {"Joint": 2, "GlobalX": 0, "GlobalY": 0, "GlobalZ": 0.5}],
         "CONNECTIVITY - LINK": [{"Link": "L1", "JointI": 1, "JointJ": 2}],
         "LINK PROPERTY ASSIGNMENTS": [{"Link": "L1", "LinkProp": "LP"}],
         "LINK PROPERTY DEFINITIONS 01 - GENERAL": [{"Link": "LP", "LinkType": "Linear"}],
         "LINK PROPERTY DEFINITIONS 02 - LINEAR": [{"Link": "LP", "DOF": "U1", "Fixed": "Yes"},
                                                    {"Link": "LP", "DOF": "U2", "Fixed": "No", "TransKE": 3.0},
                                                    {"Link": "LP", "DOF": "R1", "Fixed": "No", "RotKE": 2.0}],
         "LINK LOCAL AXES ASSIGNMENTS 1 - TYPICAL": [{"Link": "L1", "Angle": 15.0}]}
    m = C.modelo_de_tabelas(T)
    assert m.links == {1: {"i": 1, "j": 2, "prop": "LP", "ang": 15.0}} and m.nome_link(1) == "L1"
    g = m.props_link["LP"]["gdl"]
    assert g[0] is True and g[2] is None and g[4] is None
    assert g[1] == pytest.approx(3.0)                         # 3 kN/m = 3 N/mm
    assert g[3] == pytest.approx(2.0e6)                       # 2 kN·m/rad = 2e6 N·mm/rad


def test_eixos_do_link_nulo_e_com_comprimento():
    m = _base()
    a, b = M.adicionar_no(m, 0, 0, 0), _no(m, 0, 0, 0)
    c = M.adicionar_no(m, 1000, 0, 0)
    pr = M.prop_link_para(m, [True] * 6)
    k0, k1 = M.adicionar_link(m, a, b, pr), M.adicionar_link(m, a, c, pr)
    e1, e2, e3 = m.eixos_link(k0)
    assert np.allclose(e1, [0, 0, 1]) and np.allclose(e2, [1, 0, 0]) and np.allclose(e3, [0, 1, 0])
    e1, e2, _ = m.eixos_link(k1)
    assert np.allclose(e1, [1, 0, 0]) and np.allclose(e2, [0, 0, 1])


def test_ligar_nos_pares_e_ao_primeiro_e_remocao():
    m = _base()
    n = [M.adicionar_no(m, 100 * k, 0, 0) for k in range(5)]
    pr = M.prop_link_para(m, M.TIPOS_LINK["Rígido"])
    assert len(M.ligar_nos(m, n[:4], pr, "pares")) == 2
    with pytest.raises(ValueError):
        M.ligar_nos(m, n[:3], pr, "pares")
    ks = M.ligar_nos(m, n, pr, "ao primeiro")
    assert len(ks) == 4 and all(m.links[k]["i"] == n[0] for k in ks)
    assert len(m.links) == 5                                    # n0–n1 já existia: não duplica
    M.remover_no(m, n[0])
    assert all(n[0] not in (lk["i"], lk["j"]) for lk in m.links.values()) and len(m.links) == 1
    with pytest.raises(ValueError):
        M.adicionar_link(m, n[1], n[1], pr)


def test_prop_link_reaproveita_e_valida():
    m = _base()
    assert M.prop_link_para(m, [True] * 6) == "LINK_RIGIDO" == M.prop_link_para(m, [True] * 6)
    assert M.prop_link_para(m, M.TIPOS_LINK["Rotulado"]) == "LINK_ROTULADO"
    assert M.prop_link_para(m, [True, None, None, None, None, None]) == "LINK1"
    assert M.tipo_link(M.TIPOS_LINK["Rotulado"]) == "Rotulado"
    assert M.tipo_link([True, None, None, None, None, None]) == "Personalizado"
    for ruim in ([None] * 6, [True] * 5, [-1.0] + [True] * 5):
        with pytest.raises(ValueError):
            M.definir_prop_link(m, "X", ruim)
    with pytest.raises(ValueError):
        M.definir_prop_link(m, "com espaço", [True] * 6)


def test_validar_aponta_link_com_propriedade_inexistente():
    m = _base()
    a1, a2 = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, L, 0, 0)
    b = M.adicionar_no(m, 0, 0, 500)
    M.adicionar_barra(m, a1, a2, SEC)
    M.definir_apoio(m, b, M.APOIOS["Engaste"])               # apoio só com link: vale
    M.adicionar_link(m, b, a1, M.prop_link_para(m, [True] * 6))
    assert M.validar(m) == []
    m.links[1]["prop"] = "NAO_EXISTE"
    assert any("propriedade 'NAO_EXISTE'" in e for e in M.validar(m))


def test_opensees_recebe_equaldof_do_link_nulo(tmp_path):
    m = _base()
    a1, a2 = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, L, 0, 0)
    b1 = _no(m, L, 0, 0)
    b2 = M.adicionar_no(m, 2 * L, 0, 0)
    M.adicionar_barra(m, a1, a2, SEC)
    M.adicionar_barra(m, b1, b2, SEC)
    M.definir_apoio(m, a1, M.APOIOS["Engaste"])
    M.definir_apoio(m, b2, M.APOIOS["Engaste"])
    M.adicionar_link(m, a2, b1, M.prop_link_para(m, M.TIPOS_LINK["Rotulado"]))
    mod, mapa = C.montar_mastan(m, "C1")
    txt = O.tcl(mod, "1a", tmp_path / "s.txt")
    assert f"equalDOF {mapa['juntas'][a2]} {mapa['juntas'][b1]} 1 2 3 5" in txt
    assert "constraints Transformation" in txt
