"""Áreas como no SAP2000 (09/dez): só carga (None), diafragma rígido, corpo rígido, membrana, placa e casca.
Elemento de casca conferido contra soluções clássicas (patch test, placa de Navier/Timoshenko, viga em balanço)."""
import math

import numpy as np
import pytest

from nucleo import areas as AR
from nucleo import modelador as MD
from nucleo.conversor_sap import expandir, montar_mastan
from nucleo.saida_sap import mastan_para_sap6
from nucleo.solver import resolver_1a_ordem

E, NU = 200000.0, 0.3


def _rodar(m, combo="DEAD"):
    mod, mapa = montar_mastan(m, combo)
    r = resolver_1a_ordem(mod)
    d = {j: mastan_para_sap6(r.desloc[n - 1]) for j, n in mapa["juntas"].items()}
    R = {j: mastan_para_sap6(r.reacoes[n - 1]) for j, n in mapa["juntas"].items()}
    return mod, mapa, r, d, R


def _placa(a=1000.0, t=10.0, n=8, apoio="simples", tipo="placa"):
    """Placa quadrada a × a no plano XY, malha n × n de áreas, bordas apoiadas (w = 0) ou engastadas."""
    m = MD.novo_modelo()
    m.materiais["A36"]["E"], m.materiais["A36"]["nu"] = E, NU
    MD.definir_secao_area(m, "CH", tipo, "A36", t)
    m.malha_area = a / n
    ids = {}
    for i in range(n + 1):
        for j in range(n + 1):
            ids[i, j] = MD.adicionar_no(m, a * i / n, a * j / n, 0.0)
    for i in range(n):
        for j in range(n):
            MD.adicionar_area(m, [ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1]], "CH")
    for (i, j), k in ids.items():
        if i in (0, n) or j in (0, n):
            r = (True, True, True, False, False, False) if apoio == "simples" else (True,) * 6
            MD.definir_apoio(m, k, r)
    m.padroes["DEAD"].peso_proprio = 0.0
    return m, ids


def test_placa_apoiada_navier():
    """Placa quadrada apoiada, carga uniforme: w centro = 0,00406 q a⁴ / D (Timoshenko, Tab. 8)."""
    q, a, t = 0.01, 1000.0, 10.0
    m, ids = _placa(a, t, 8)
    for k in m.areas:
        MD.carga_area(m, "DEAD", k, "Gravidade (−Z)", q)
    _, _, _, d, R = _rodar(m)
    D = E * t ** 3 / (12 * (1 - NU ** 2))
    w = -d[ids[4, 4]][2]
    assert w == pytest.approx(0.00406 * q * a ** 4 / D, rel=0.03)
    assert sum(r[2] for r in R.values()) == pytest.approx(q * a * a, rel=1e-6)      # equilíbrio


def test_placa_engastada():
    """Engastada: w centro = 0,00126 q a⁴ / D."""
    q, a, t = 0.01, 1000.0, 10.0
    m, ids = _placa(a, t, 8, "engaste", "casca")
    for k in m.areas:
        MD.carga_area(m, "DEAD", k, "Gravidade (−Z)", q)
    _, _, _, d, _ = _rodar(m)
    D = E * t ** 3 / (12 * (1 - NU ** 2))
    assert -d[ids[4, 4]][2] == pytest.approx(0.00126 * q * a ** 4 / D, rel=0.05)


def test_patch_membrana_tensao_uniforme():
    """Malha distorcida sob tração uniforme: tensão igual em todos os elementos (patch test)."""
    m = MD.novo_modelo()
    m.materiais["A36"]["E"], m.materiais["A36"]["nu"] = E, NU
    MD.definir_secao_area(m, "M", "membrana", "A36", 5.0)
    m.malha_area = 1e6
    P = {(0, 0): (0, 0), (1, 0): (400, 0), (2, 0): (1000, 0), (0, 1): (0, 300), (1, 1): (550, 380),
         (2, 1): (1000, 500), (0, 2): (0, 1000), (1, 2): (450, 1000), (2, 2): (1000, 1000)}
    ids = {k: MD.adicionar_no(m, x, y, 0.0) for k, (x, y) in P.items()}
    for i in range(2):
        for j in range(2):
            MD.adicionar_area(m, [ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1]], "M")
    for j in range(3):
        MD.definir_apoio(m, ids[0, j], (True, j == 0, True, True, True, True))
    for j in range(3):
        MD.definir_apoio(m, ids[1, j], (False, False, True, True, True, True))
        MD.definir_apoio(m, ids[2, j], (False, False, True, True, True, True))
    sx, t, H = 100.0, 5.0, 1000.0
    for j, f in ((0, 0.25), (1, 0.5), (2, 0.25)):
        MD.carga_nodal(m, "DEAD", ids[2, j], [sx * t * H * f, 0, 0, 0, 0, 0])
    m.padroes["DEAD"].peso_proprio = 0.0
    mod, mapa, r, _, _ = _rodar(m)
    for c in mod.cascas:
        xyz = np.array([[mod.no(n).x, mod.no(n).y, mod.no(n).z] for n in c["nos"]])
        ts = AR.tensoes(xyz, r.desloc[[n - 1 for n in c["nos"]]], E, NU, t, "membrana")
        # eixos locais de cada elemento giram com ele: confere os invariantes (tração simples σx = 100)
        assert ts["vm"] == pytest.approx(sx, rel=1e-3)
        assert ts["s11"] + ts["s22"] == pytest.approx(sx, rel=1e-3)


def test_viga_parede_membrana_em_balanco():
    """Chapa em balanço (membrana, modos incompatíveis): flecha ≈ PL³/3EI + PL/(κGA) (≤ 5 %)."""
    L, h, t, P = 2000.0, 200.0, 10.0, 1000.0
    m = MD.novo_modelo()
    m.materiais["A36"]["E"], m.materiais["A36"]["nu"] = E, NU
    MD.definir_secao_area(m, "M", "membrana", "A36", t)
    m.malha_area = 1e6
    n = 10
    ids = {(i, j): MD.adicionar_no(m, L * i / n, h * j, 0.0) for i in range(n + 1) for j in range(2)}
    for i in range(n):
        MD.adicionar_area(m, [ids[i, 0], ids[i + 1, 0], ids[i + 1, 1], ids[i, 1]], "M")
    MD.definir_apoio(m, ids[0, 0], (True,) * 6)
    MD.definir_apoio(m, ids[0, 1], (True, False, True, True, True, True))
    for i in range(1, n + 1):
        for j in range(2):
            MD.definir_apoio(m, ids[i, j], (False, False, True, True, True, False))
    for j in range(2):
        MD.carga_nodal(m, "DEAD", ids[n, j], [0, P / 2, 0, 0, 0, 0])
    m.padroes["DEAD"].peso_proprio = 0.0
    _, _, _, d, _ = _rodar(m)
    I = t * h ** 3 / 12
    ref = P * L ** 3 / (3 * E * I) + P * L / (5 / 6 * E / (2 * (1 + NU)) * t * h)
    assert d[ids[n, 0]][1] == pytest.approx(ref, rel=0.05)


def _portico_duplo():
    """Dois pórticos paralelos (Y = 0 e Y = 3000) de rigidez diferente, ligados só pela laje no topo."""
    m = MD.novo_modelo()
    sec = MD.secao_para(m, "W200X35.9")
    sec2 = MD.secao_para(m, "W310X52")
    n = {}
    for y in (0.0, 3000.0):
        for x in (0.0, 4000.0):
            n[x, y, 0] = MD.adicionar_no(m, x, y, 0.0)
            n[x, y, 1] = MD.adicionar_no(m, x, y, 3000.0)
            MD.definir_apoio(m, n[x, y, 0], (True,) * 6)
            MD.adicionar_barra(m, n[x, y, 0], n[x, y, 1], sec if y == 0 else sec2)
        MD.adicionar_barra(m, n[0.0, y, 1], n[4000.0, y, 1], sec)
    for x in (0.0, 4000.0):
        MD.adicionar_barra(m, n[x, 0.0, 1], n[x, 3000.0, 1], sec)
    topo = [n[0.0, 0.0, 1], n[4000.0, 0.0, 1], n[4000.0, 3000.0, 1], n[0.0, 3000.0, 1]]
    m.padroes["DEAD"].peso_proprio = 0.0
    MD.carga_nodal(m, "DEAD", n[0.0, 0.0, 1], [10000.0, 0, 0, 0, 0, 0])   # empurra só o pórtico fraco
    return m, n, topo


def test_diafragma_rigido_iguala_o_deslocamento_no_plano():
    m, n, topo = _portico_duplo()
    _, _, _, d0, _ = _rodar(m)
    assert abs(d0[topo[0]][0] - d0[topo[3]][0]) > 0.1                    # sem laje: andam diferente
    MD.definir_secao_area(m, "LAJE", "diafragma")
    MD.adicionar_area(m, topo, "LAJE")
    _, _, _, d, R = _rodar(m)
    ux = [d[j][0] for j in topo]
    rz = d[topo[0]][5]
    for j in topo:                                    # corpo rígido no plano: u = u0 − rz·Δy
        dy = m.juntas[j][1] - m.juntas[topo[0]][1]
        assert d[j][0] == pytest.approx(ux[0] - rz * dy, abs=1e-4 * max(abs(v) for v in ux))
    assert sum(r[0] for r in R.values()) == pytest.approx(-10000.0, rel=1e-4)
    # fora do plano o diafragma não prende: o topo ainda pode ter Uz diferente
    assert max(abs(d[j][2]) for j in topo) < 1.0


def test_corpo_rigido_move_tudo_junto():
    m, n, topo = _portico_duplo()
    MD.definir_secao_area(m, "RIG", "corpo")
    MD.adicionar_area(m, topo, "RIG")
    _, _, _, d, _ = _rodar(m)
    u0, r0 = d[topo[0]][:3], d[topo[0]][3:]
    for j in topo:
        dx = m.juntas[j] - m.juntas[topo[0]]
        assert d[j][:3] == pytest.approx(u0 + np.cross(r0, dx), abs=1e-5 + 1e-4 * np.abs(u0).max())
        assert d[j][3:] == pytest.approx(r0, abs=1e-8)


def test_area_so_de_carga_vai_para_as_vigas():
    """Seção None: q·A vai às vigas das bordas (duas direções) e as reações somam q·A."""
    m, n, topo = _portico_duplo()
    m.padroes["DEAD"].nos.clear()
    MD.definir_secao_area(m, "PISO", "carga")
    k = MD.adicionar_area(m, topo, "PISO")
    MD.carga_area(m, "DEAD", k, "Gravidade (−Z)", 0.005)           # 5 kN/m²
    _, _, _, d, R = _rodar(m)
    assert sum(r[2] for r in R.values()) == pytest.approx(0.005 * 4000 * 3000, rel=1e-6)
    m.secoes_area["PISO"]["distribuicao"] = "One way"
    _, _, _, _, R1 = _rodar(m)
    assert sum(r[2] for r in R1.values()) == pytest.approx(0.005 * 4000 * 3000, rel=1e-6)


def test_casca_com_peso_proprio_e_combinacao():
    m, ids = _placa(1000.0, 10.0, 2, "simples", "casca")
    m.padroes["DEAD"].peso_proprio = 1.0
    _, _, _, _, R = _rodar(m)
    g = m.materiais["A36"]["gama"]
    assert sum(r[2] for r in R.values()) == pytest.approx(g * 10.0 * 1000 * 1000, rel=1e-6)


def test_paineis_fechados_acha_os_quadros_e_validacao():
    m, n, topo = _portico_duplo()
    p = MD.paineis_fechados(m)
    assert sorted(map(sorted, p)) == [sorted(topo)] or sorted(topo) in [sorted(x) for x in p]
    MD.definir_secao_area(m, "PISO", "carga")
    MD.adicionar_area(m, topo, "PISO")
    assert sorted(topo) not in [sorted(x) for x in MD.paineis_fechados(m)]
    with pytest.raises(ValueError):
        MD.adicionar_area(m, [topo[0], topo[1]], "PISO")
    with pytest.raises(ValueError):
        MD.definir_secao_area(m, "X", "casca", "A36", 0.0)
    MD.remover_no(m, topo[0])
    assert not m.areas


def test_gravar_e_ler_mantem_as_areas(tmp_path):
    from nucleo.conversor_sap import ler_sap
    m, n, topo = _portico_duplo()
    MD.definir_secao_area(m, "LAJE", "diafragma")
    MD.definir_secao_area(m, "CH6", "casca", "A36", 6.0)
    MD.definir_secao_area(m, "PISO", "carga", distribuicao="One way")
    k1 = MD.adicionar_area(m, topo, "LAJE")
    k2 = MD.adicionar_area(m, topo[:3], "CH6")
    MD.carga_area(m, "DEAD", k1, "Gravidade (−Z)", 0.003)
    MD.carga_area(m, "DEAD", k2, "+X", 0.001)
    m.malha_area = 250.0
    arq = MD.escrever_s2k(m, tmp_path / "areas.$2k")
    txt = arq.read_text(encoding="utf-8")
    assert "CONNECTIVITY - AREA" in txt and "Shell-Thick" in txt and "CONSTRAINT DEFINITIONS - DIAPHRAGM" in txt
    m2 = ler_sap(arq)
    assert m2.secoes_area == m.secoes_area or all(m2.secoes_area[k]["tipo"] == v["tipo"] for k, v in m.secoes_area.items())
    assert {k: (a["nos"], a["secao"]) for k, a in m2.areas.items()} == {k: (a["nos"], a["secao"]) for k, a in m.areas.items()}
    assert m2.malha_area == 250.0
    c = sorted((x.area, round(x.q, 6), tuple(np.round(x.direcao, 6))) for x in m2.padroes["DEAD"].areas)
    assert c == sorted((x.area, round(x.q, 6), tuple(np.round(x.direcao, 6))) for x in m.padroes["DEAD"].areas)
    assert not any("constraint" in a for a in m2.avisos)
    _, _, _, d, _ = _rodar(m)
    _, _, _, d2, _ = _rodar(m2)
    assert d2[topo[0]] == pytest.approx(d[topo[0]], rel=1e-6, abs=1e-9)


def test_triangulo_de_casca_roda():
    """Regressão (09/dez): triângulo = quadrilátero com nó repetido; o ponto de amarração do MITC4 no lado
    degenerado invertia um jacobiano singular."""
    m = MD.novo_modelo()
    MD.definir_secao_area(m, "T", "casca", "A36", 8.0)
    a, b, c = (MD.adicionar_no(m, *p) for p in ((0, 0, 0), (1000, 0, 0), (0, 1000, 0)))
    k = MD.adicionar_area(m, [a, b, c], "T")
    for j in (a, b):
        MD.definir_apoio(m, j, (True,) * 6)
    MD.carga_area(m, "DEAD", k, "Gravidade (−Z)", 0.002)
    m.padroes["DEAD"].peso_proprio = 0.0
    _, _, _, d, R = _rodar(m)
    assert d[c][2] < 0 and sum(r[2] for r in R.values()) == pytest.approx(0.002 * 500e3, rel=1e-6)


# ---- interface ----------------------------------------------------------------------------------------------------
from testes.test_simulacoes import analisar, app, j  # noqa: F401,E402


def test_aba_areas_cria_secao_area_paineis_e_carga(j):
    j.novo("plataforma")
    ab = j.editor.aba_areas
    assert j.mostrar_aba("Áreas")
    ab.cb_tipo.setCurrentIndex(ab.cb_tipo.findData("diafragma"))
    ab.e_nome.setText("LAJE")
    ab._nova_secao()
    assert j.proj.sap.secoes_area["LAJE"]["tipo"] == "diafragma"
    novas = ab.criar_paineis()
    assert novas and ab.t_areas.rowCount() == len(j.proj.sap.areas)
    from nucleo import areas as AR                       # sem seleção: só pisos (regressão: pegava o contraventamento)
    assert all(abs(AR.plano(AR.cantos(j.proj.sap, k))[3][2]) > 0.99 for k in novas)
    ab.cb_pad.setCurrentText(next(iter(j.proj.sap.padroes)))
    ab.e_areas_carga.setText("todas")
    ab.sp_q.setValue(3.0)
    ab._nova_carga()
    pad = j.proj.sap.padroes[ab.cb_pad.currentText()]
    assert len(pad.areas) == len(novas) and pad.areas[0].q == pytest.approx(0.003)
    rod, = analisar(j, [next(iter(j.proj.sap.combos))])
    j.desenhar()
    j.cb_vista.setCurrentText("Modelo (seções)")
    j.desenhar()


def test_casca_aparece_colorida_no_resultado(j):
    j.novo("plataforma")
    m = j.proj.sap
    MD.definir_secao_area(m, "CH8", "casca", "A36", 8.0)
    for c in MD.paineis_fechados(m):
        MD.adicionar_area(m, c, "CH8")
    j.editor.recarregar()
    j._modelo_mudou()
    rod, = analisar(j, [next(iter(m.combos))])
    cas = j.proj.cascas(rod.combo, rod)
    assert cas is not None and len(cas["vm"]) and cas["vm"].max() > 0
    cab = j._desenhar(j.vista, "Tensão de von Mises", rod.combo, rod, -1)
    assert "von Mises" in cab
    lo, hi, _ = j._faixa_atual
    assert hi >= cas["vm"].max() - 1e-6                                   # a escala inclui a casca
