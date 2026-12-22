"""Concreto armado no núcleo (22/dez): materiais (NBR 6118 8.2.8), seção e propriedades como o SAP2000, arranjo da
armadura (faces, cantos, camadas, extras/removidas), diagrama N–M por compatibilidade conferido à mão (compressão e
tração puras, flexão simples), cortante NBR/ACI, avisos de detalhamento, verificação de um pórtico, lajes
(Wood–Armer), exportação/leitura .$2k (round trip) e as tabelas/memória."""
import math

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.concreto import armadura as AR, interacao as I, lajes as LJ, materiais as MA, secoes as SC
from nucleo.concreto.detalhamento import avisos
from nucleo.concreto.normas import aci318, definir, nbr6118, norma_do_modelo


def test_modulo_de_elasticidade_nbr():
    assert MA.eci(30) == pytest.approx(5600 * math.sqrt(30))
    assert MA.ecs(30) == pytest.approx((0.8 + 0.2 * 30 / 80) * 5600 * math.sqrt(30))
    assert MA.eci(30, 1.2) == pytest.approx(1.2 * 5600 * math.sqrt(30))
    assert MA.eci(60) == pytest.approx(21500 * (60 / 10 + 1.25) ** (1 / 3))
    assert MA.ecs(90) == pytest.approx(MA.eci(90))                   # αi ≤ 1
    c = MA.concreto(30)
    assert c["gama"] == pytest.approx(2.5e-5) and c["nu"] == 0.2
    assert MA.armadura("CA-50")["E"] == 210000 and MA.armadura("CA-60")["Fy"] == 600
    with pytest.raises(ValueError):
        MA.concreto(15)


def test_secao_propriedades_como_o_sap():
    s = SC.montar("V", "Rectangular", 300, 500, "C30", AR.padrao("viga"))
    assert s["Area"] == pytest.approx(150000) and s["I33"] == pytest.approx(300 * 500 ** 3 / 12)
    assert s["I22"] == pytest.approx(500 * 300 ** 3 / 12) and s["AS2"] == pytest.approx(5 / 6 * 150000)
    c = SC.montar("P", "Circle", 0, 400, "C30", AR.padrao("pilar"))
    assert c["Area"] == pytest.approx(math.pi * 200 ** 2) and c["I33"] == pytest.approx(math.pi * 400 ** 4 / 64)
    f = SC.montar("V", "Rectangular", 300, 500, "C30", AR.padrao("viga"), "NBR 6118 15.7.3 (pilar 0,8 / viga 0,4)")
    assert f["I3Mod"] == 0.4 and "I3Mod" not in s                        # padrão 1,0 (sem modificador)


def test_arranjo_pilar_faces_cantos_e_clique():
    c = AR.padrao("pilar")
    c["pilar"].update(n_b=3, n_h=4, d_canto=20, d_face=12.5)
    bs = AR.barras(c, "Rectangular", 300, 500)
    assert len(bs) == 4 + 2 * 1 + 2 * 2
    assert sorted(d for *_, d in bs).count(20) == 4
    y, z, d = max((q for q in bs if q[2] == 20), key=lambda q: (q[0], q[1]))        # canto de cima à direita
    assert z == pytest.approx(150 - 30 - 6.3 - 10) and y == pytest.approx(250 - 30 - 6.3 - 10)
    assert AR.legenda(c, "Rectangular", 300, 500).startswith("4Ø20 + 6Ø12,5")
    c2 = AR.alternar_barra(c, "Rectangular", 300, 500, 0, 0, 16)           # vazio: põe
    assert len(AR.barras(c2, "Rectangular", 300, 500)) == 11
    c3 = AR.alternar_barra(c2, "Rectangular", 300, 500, y, z, 16)          # canto: tira
    assert len(AR.barras(c3, "Rectangular", 300, 500)) == 10 and c3["removidas"]
    c4 = AR.alternar_barra(c3, "Rectangular", 300, 500, y, z, 16)          # de novo: volta
    assert not c4["removidas"]


def test_viga_camadas_bitolas_misturadas_e_segunda_camada():
    c = AR.padrao("viga")
    c["camadas"] = [{"face": "sup", "barras": [[2, 10]]}, {"face": "inf", "barras": [[2, 16], [1, 12.5]]}]
    bs = AR.barras(c, "Rectangular", 200, 500)
    assert AR.legenda(c, "Rectangular", 200, 500).startswith("2Ø10 sup. / 2Ø16 + 1Ø12,5 inf.")
    inf = sorted((q for q in bs if q[0] < 0), key=lambda q: q[1])
    assert [q[2] for q in inf] == [16, 12.5, 16]                          # maiores nos cantos
    c["camadas"][1] = {"face": "inf", "barras": [[6, 20]]}
    sug = AR.sugerir_camadas(c, 200)
    assert sug and "2ª camada" in sug[0]
    d = AR.dividir_camadas(c, 200)
    assert len([k for k in d["camadas"] if k["face"] == "inf"]) >= 2 and not AR.sugerir_camadas(d, 200)
    ys = sorted({round(q[0], 3) for q in AR.barras(d, "Rectangular", 200, 500) if q[0] < 0})
    assert ys[-1] - ys[-2] >= 20 + 20 - 1e-9                              # folga vertical ≥ 20 mm entre camadas


def _bars(c, b, h):
    return [(y, d) for y, _, d in AR.barras(c, "Rectangular", b, h)]


def test_diagrama_nm_conferido_a_mao():
    c = AR.padrao("pilar")
    c["pilar"].update(d_canto=20, d_face=20)
    As = 4 * AR.area(20)
    P = nbr6118.parametros(30, 500)
    cv = I.curva(P, "Rectangular", 300, 300, _bars(c, 300, 300), 1)
    # compressão pura: 0,85·fcd·(Ac − As) + σs(εc2 = 2‰)·As, σs = 420 MPa (210 000 × 0,002)
    assert cv["Nmax"] == pytest.approx(0.85 * 30 / 1.4 * (90000 - As) + 420 * As, rel=1e-3)
    assert cv["Nmin"] == pytest.approx(-500 / 1.15 * As, rel=1e-6)
    m0 = float(I.momento_resistente(cv, [0.0])[0])
    d, d2, As1 = 300 - 30 - 6.3 - 10, 30 + 6.3 + 10, 2 * AR.area(20)
    # flexão simples com armadura simétrica: entre o binário só das barras (d − d') e o braço d inteiro
    assert As1 * 500 / 1.15 * (d - d2) < m0 < As1 * 500 / 1.15 * d
    Pa = aci318.parametros(30, 500)
    ca = I.curva(Pa, "Rectangular", 300, 300, _bars(c, 300, 300), 1)
    Po = 0.85 * 30 * (90000 - As) + 500 * As
    assert ca["Nmax"] == pytest.approx(0.80 * 0.65 * Po, rel=1e-3)
    assert ca["Nmin"] == pytest.approx(-0.9 * 500 * As, rel=1e-6)
    r = I.razao_radial([(cv, I.curva(P, "Rectangular", 300, 300, _bars(c, 300, 300), -1))] * 2,
                       np.array([cv["Nmax"] / 2]), [np.zeros(1), np.zeros(1)])
    assert r[0] == pytest.approx(0.5, rel=1e-3)


def test_cortante_nbr_e_aci():
    c = nbr6118.cortante(30, 500, 200, 450, 2 * AR.area(6.3) / 150, 0.0)
    assert c["VRd_max"] == pytest.approx(0.27 * (1 - 30 / 250) * 30 / 1.4 * 200 * 450)
    assert c["Vs"] == pytest.approx(2 * AR.area(6.3) / 150 * 0.9 * 450 * 500 / 1.15)
    a = aci318.cortante(30, 500, 200, 450, 2 * AR.area(6.3) / 150, 0.0)
    assert a["Vc"] == pytest.approx(0.75 * 0.17 * math.sqrt(30) * 200 * 450)


def test_avisos_detalhamento():
    c = AR.padrao("pilar")
    c["pilar"].update(d_canto=8, d_face=8)
    s = SC.montar("P", "Rectangular", 150, 300, "C30", c)
    itens = {a["item"] for a in avisos(s, None, nbr6118.NOME)}
    assert {"13.2.3", "18.4.2.1"} <= itens
    ok = AR.padrao("pilar")
    ok["pilar"].update(d_canto=16, d_face=16)
    s2 = SC.montar("P", "Rectangular", 300, 300, "C30", ok)
    assert not [a for a in avisos(s2, None, nbr6118.NOME) if a["nivel"] == "erro"]


def _portico():
    m = M.novo_modelo()
    mat = MA.garantir_concreto(m, 30)
    cp = AR.padrao("pilar")
    cp["pilar"].update(n_b=3, n_h=3, d_canto=16, d_face=12.5)
    SC.criar(m, "P30X50", "Rectangular", 300, 500, mat, cp)
    SC.criar(m, "V20X50", "Rectangular", 200, 500, mat, AR.padrao("viga"))
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    c, d = M.adicionar_no(m, 5000, 0, 3000), M.adicionar_no(m, 5000, 0, 0)
    fs = [M.adicionar_barra(m, a, b, "P30X50"), M.adicionar_barra(m, b, c, "V20X50"), M.adicionar_barra(m, d, c, "P30X50")]
    for n in (a, d):
        M.definir_apoio(m, n, M.APOIOS["Engaste"])
    M.carga_distribuida(m, "DEAD", fs[1], "Gravity", 20.0)
    M.definir_combinacao(m, "C1", [("DEAD", 1.4)])
    return m, fs


def test_verificacao_do_portico_e_tabelas(tmp_path):
    from nucleo.concreto.tabelas import separar, todas
    from nucleo.projeto import Projeto
    m, fs = _portico()
    p = Projeto(tmp_path / "c.$2k", tmp_path / "t", m)
    r = p.verificar_aisc("1a", motor="interno")
    assert set(r) == set(fs) and all(r[f]["detalhes"]["concreto"] for f in fs)
    viga = r[fs[1]]["detalhes"]
    assert viga["elemento"] == "viga" and viga["As_nec_sup"] > 0 and r[fs[1]]["razao"] > 1    # 2Ø10 em cima: pouco
    assert 0 < r[fs[0]]["razao"] < 1
    aco, conc = separar(r)
    assert not aco and set(conc) == set(fs)
    nomes = [t[0] if isinstance(t, tuple) else t["titulo"] if isinstance(t, dict) else str(t) for t in todas(conc)]
    assert any("Column" in str(n) for n in nomes) and any("Beam" in str(n) for n in nomes)


def test_s2k_ida_e_volta(tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sap.leitura import ler_sap
    m, _ = _portico()
    definir(m, "ACI 318-19")
    escrever_s2k(m, tmp_path / "c.$2k")
    txt = (tmp_path / "c.$2k").read_text(encoding="utf-8")
    for t in ("MATERIAL PROPERTIES 03B - CONCRETE DATA", "MATERIAL PROPERTIES 03E - REBAR DATA", "REBAR SIZES",
              "FRAME SECTION PROPERTIES 02 - CONCRETE COLUMN", "FRAME SECTION PROPERTIES 03 - CONCRETE BEAM"):
        assert t in txt
    m2 = ler_sap(tmp_path / "c.$2k")
    assert m2.secoes["P30X50"]["Concreto"] == m.secoes["P30X50"]["Concreto"]
    assert m2.materiais["C30"]["fck"] == 30 and m2.materiais["CA-50"]["Fy"] == 500
    assert norma_do_modelo(m2) == "ACI 318-19"
    escrever_s2k(m, tmp_path / "l.$2k", limpo=True)                       # só as tabelas do SAP2000
    m3 = ler_sap(tmp_path / "l.$2k")
    assert m3.secoes["P30X50"]["Concreto"]["pilar"]["n_b"] == 3
    assert m3.secoes["V20X50"]["Concreto"]["camadas"]


def test_wood_armer():
    md = LJ.momentos_projeto(np.array([10.0]), np.array([-4.0]), np.array([3.0]))
    assert md["1_sup"][0] == 13 and md["1_inf"][0] == 0 and md["2_inf"][0] == 7 and md["2_sup"][0] == 0


def _laje(tmp_path):
    from nucleo.projeto import Projeto
    m = M.novo_modelo()
    mat = MA.garantir_concreto(m, 30)
    nos = [M.adicionar_no(m, x, y, 0) for x, y in ((0, 0), (4000, 0), (4000, 4000), (0, 4000))]
    SC.criar(m, "V", "Rectangular", 200, 400, mat, AR.padrao("viga"))
    fs = [M.adicionar_barra(m, nos[k], nos[(k + 1) % 4], "V") for k in range(4)]
    for n in nos:
        M.definir_apoio(m, n, M.APOIOS["Engaste"])
    c = LJ.criar(m, 120, mat, barras=fs, malha=500)
    M.definir_combinacao(m, "C1", [("DEAD", 1.4)])
    return m, c, Projeto(tmp_path / "l.$2k", tmp_path / "t", m)


def test_laje_criada_exportada_e_verificada(tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sap.leitura import ler_sap
    m, c, p = _laje(tmp_path)
    assert c["laje"] and any(a.get("chapa") == c["nome"] for a in m.areas.values())
    escrever_s2k(m, tmp_path / "l.$2k")
    txt = (tmp_path / "l.$2k").read_text(encoding="utf-8")
    assert "Shell-Thick" in txt and "OPENSEES INTERFACE - LAJES" in txt
    m2 = ler_sap(tmp_path / "l.$2k")
    assert LJ.lista(m2) and LJ.lista(m2)[0]["laje"] == c["laje"]
    p.rodar("C1", "1a", motor="interno")
    res = LJ.verificar(p, ["C1"])
    r = res[c["nome"]]
    assert r["mrd"]["1_inf"] > 0 and r["combo"] == "C1" and r["Md"] > 0
    assert r["camada"].endswith("sup") and r["razao"] > 1               # engastada sem barras em cima: não passa
    c["laje"]["armadura"].update({"1_sup": [10.0, 100.0], "2_sup": [10.0, 100.0]})
    assert LJ.verificar(p, ["C1"])[c["nome"]]["razao"] < 1


def test_detalhes_e_diagnostico_da_barra_de_concreto(tmp_path):
    from nucleo import detalhes_barra as DB
    from nucleo import diagnostico_sugestoes as DS
    from nucleo.projeto import Projeto
    m, fs = _portico()
    p = Projeto(tmp_path / "c.$2k", tmp_path / "t", m)
    r = p.verificar_aisc("1a", motor="interno")
    d = DB.detalhes(p, fs[1], r)
    pc = d["norma"]["parcelas"]
    assert pc["total"] == pytest.approx(r[fs[1]]["razao"]) and len(pc["termos"]) == 2
    assert max(t["valor"] for t in pc["termos"]) == pytest.approx(pc["total"])
    assert any(n.startswith("As necessária") for n, *_ in pc["entradas"])
    assert DS.proximo_perfil(p, fs[1], r[fs[1]]) is None                  # não sugere perfil de aço p/ concreto
