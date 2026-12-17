"""Detalhes da verificação (pedido de 17/dez, como o Steel Design Details do SAP2000): as parcelas de cada equação
somam a razão — H1-1a, H1-1b (AISC 360), ASD 89 H1-1, NBR 8800, EN 12811-1 eq. (9) e abraçadeira (escorregamento
e expressão (10)) — e a razão de cada combinação, refeita só para a barra, tem como máximo a razão da envoltória."""
import pytest

from nucleo import abracadeiras as AB
from nucleo import detalhes_barra as DB
from nucleo import detalhes_verificacao as DV
from nucleo import modelador as M
from nucleo.normas import en12811 as EN
from nucleo.projeto import Projeto


def _soma(pc):
    return sum(t["valor"] for t in pc["termos"])


def test_h1_1a_sintetico_tres_parcelas():
    r = {"razao": 0.4 + 8 / 9 * (0.25 + 5 / 30), "eq": "H1-1a", "norma": "AISC 360-16", "metodo": "ASD",
         "detalhes": {"Pr": -200e3, "Pc": -500e3, "Mrx": 20e6, "Mcx": 80e6, "Mry": 5e6, "Mcy": 30e6, "Cb": 1.14}}
    pc = DV.parcelas_norma(r)
    assert [t["expr"] for t in pc["termos"]] == ["Pr/Pc", "8/9·Mrx/Mcx", "8/9·Mry/Mcy"]
    assert [t["valor"] for t in pc["termos"]] == pytest.approx([0.4, 8 / 9 * 0.25, 8 / 9 * 5 / 30])
    assert _soma(pc) == pytest.approx(r["razao"], rel=1e-12)
    ent = dict((n.split(" — ")[0], v) for n, v, _ in pc["entradas"])
    assert ent["Pr"] == pytest.approx(200) and ent["Pc"] == pytest.approx(500) and ent["Cb"] == 1.14
    assert ent["Ω"] == "1,67" and "compressão" in pc["entradas"][0][0]


def test_h1_1b_sintetico():
    r = {"razao": 0.1 / 2 + 0.6, "eq": "H1-1b", "norma": "AISC 360-16", "metodo": "LRFD",
         "detalhes": {"Pr": 10e3, "Pc": 100e3, "Mrx": 6e6, "Mcx": 10e6, "Mry": 0.0, "Mcy": 5e6, "Cb": 1.0}}
    pc = DV.parcelas_norma(r)
    assert [t["valor"] for t in pc["termos"]] == pytest.approx([0.05, 0.6, 0.0])
    assert _soma(pc) == pytest.approx(r["razao"]) and "(2·Pc)" in pc["formula"]
    assert DV.fator_resistencia(r) == ("φ", "0,90")


def _portico(tmp_path):
    """Pilar engastado de 3 m + viga de 4 m (W150), carga no balanço: compressão + flexão (H1-1a e H1-1b)."""
    p = Projeto.novo(tmp_path)
    m = p.sap
    m.secoes["W"] = M.secao_catalogo("W150X29.8", "A36")
    n = [M.adicionar_no(m, *q) for q in ((0, 0, 0), (0, 0, 3000), (4000, 0, 3000))]
    M.definir_apoio(m, n[0], M.APOIOS["Engaste"])
    M.adicionar_barra(m, n[0], n[1], "W")
    M.adicionar_barra(m, n[1], n[2], "W")
    pad = next(iter(m.padroes))
    M.carga_nodal(m, pad, n[2], (0, 0, -4000, 0, 0, 0))
    M.carga_nodal(m, pad, n[1], (1000, 0, -150000, 0, 0, 0))
    m.padroes["LIVE"] = M.Padrao("LIVE", 0.0)
    M.carga_nodal(m, "LIVE", n[2], (0, 0, -2000, 0, 0, 0))
    M.definir_combinacao(m, "C1", [(pad, 1.0)])
    M.definir_combinacao(m, "C2", [(pad, 1.0), ("LIVE", 1.0)])
    return p


@pytest.mark.parametrize("norma", ["AISC 360-16", "NBR 8800:2008", "AISC ASD 1989", "DNV-OS-C101 (LRFD)"])
def test_parcelas_somam_a_razao_do_programa(tmp_path, norma):
    p = _portico(tmp_path)
    a = p.verificar_aisc("1a", motor="interno", norma=norma)
    assert len(a) == 2
    eqs = set()
    for f, r in a.items():
        d = DB.detalhes(p, f, a)
        pc = d["norma"]["parcelas"]
        eqs.add(r["eq"])
        assert _soma(pc) == pytest.approx(r["razao"], rel=1e-9), (norma, r["eq"])
        cs = d["norma"]["combos"]
        assert len(cs) == len(p.combos_aco()) >= 2
        assert max(c["razao"] for c in cs) == pytest.approx(r["razao"], rel=1e-9)
        gov = next(c for c in cs if c["combo"] == r["combo"])
        assert gov["eq"] == r["eq"] and _soma(gov["parcelas"]) == pytest.approx(gov["razao"], rel=1e-9)
        assert d["info"]["secao"] == "W" and d["info"]["L"] in (pytest.approx(3000), pytest.approx(4000))
    if norma == "AISC 360-16":
        assert eqs == {"H1-1a", "H1-1b"}                 # pilar comprimido (a) e viga em flexão (b)
    if norma == "AISC ASD 1989":
        assert "H1-1" in eqs or "H1-2" in eqs


def test_eq9_en12811_parcelas():
    x = EN.verificar_secao(-40e3, 0.7e6, 1e3, 48.3, 3.2, 235.0)
    pc = DV.parcelas_tubo({**x, "D": 48.3, "t": 3.2, "fy": 235.0, "tubos": 1}, 1.5)
    assert [t["expr"] for t in pc["termos"]] == ["M/Mpl,d", "M/Mpl,N,d − M/Mpl,d"]
    assert pc["termos"][0]["valor"] == pytest.approx(0.7e6 / x["Mpl_d"])
    assert _soma(pc) == pytest.approx(x["razao"]) and x["governa"] == "(9)"
    x2 = EN.verificar_secao(-200e3, 0.3e6, 0.0, 48.3, 3.2, 235.0)          # |N| ≥ Npl,d
    pc2 = DV.parcelas_tubo(x2)
    assert pc2["termos"][0]["expr"] == "|N|/Npl,d" and _soma(pc2) == pytest.approx(x2["razao"])
    x3 = EN.verificar_secao(0.0, 0.01e6, 40e3, 48.3, 3.2, 235.0)           # o cortante governa
    pc3 = DV.parcelas_tubo(x3)
    assert x3["governa"] == "V" and _soma(pc3) == pytest.approx(x3["razao"]) and pc3["notas"]


def test_abracadeira_expressao_10_e_escorregamento():
    e = {"Fs1": 3.0, "Fs2": 2.0, "Fp": 4.0, "MB": 0.1, "MT": 0.0, "tubos": 1}
    r = AB.avaliar("RA", e, "B", giro=False)
    assert r["governa"] == "(10)"
    pc = DV.parcelas_abracadeira({**r, "combo": "C"})
    assert [t["expr"] for t in pc["termos"]] == ["Fs1/(2·Fs,d)", "Fs2/(2·Fs,d)", "Fp/Fp,d", "MB/(2·MB,d)"]
    assert _soma(pc) == pytest.approx(r["razao"])
    g = AB.avaliar("RA", e, "B")                                              # gira: só escorregamento
    pcg = DV.parcelas_abracadeira(g)
    assert len(pcg["termos"]) == 1 and _soma(pcg) == pytest.approx(g["razao"])
    assert any("informativo" in n for n, _, _ in pcg["entradas"])
    s = AB.avaliar("SW", e, "B")
    assert _soma(DV.parcelas_abracadeira(s)) == pytest.approx(s["razao"])


def test_tem_detalhes_e_abracadeiras_da_barra(tmp_path):
    p = _portico(tmp_path)
    f = next(iter(p.sap.barras))
    assert not DB.tem_detalhes(p, f) and not DB.tem_detalhes(p, None)
    res = {"abracadeiras": [{"no": p.sap.barras[f]["j"], "razao": 0.3}, {"no": -1, "tubo2": [f], "razao": 0.5},
                            {"no": -2, "razao": 0.9}]}
    assert [x["razao"] for x in DV.abracadeiras_da_barra(p.sap, f, res)] == [0.5, 0.3]
