"""Prancha geral do detalhamento (nucleo/detalhe/geral, eixos, chamadas): composição das vistas com escala própria,
malha de eixos com bolhas, níveis com nome, cadeia parcial, rótulos, cores por família, quantidades consolidadas,
faixa OBRA, nº grande da folha no carimbo e chamadas — núcleo (sem janela)."""
import numpy as np
import pytest

from nucleo.detalhe import chamadas as CH, eixos as EX, estado as E, folha as FO, geral as GE, primitivas as PR
from testes.detalhe_modelos import portico

pytestmark = pytest.mark.usefixtures("folhas_separadas")    # folha única: test_detalhe_unica


def _geral(m, est=None):
    d = FO.gerar(m, est or E.novo(), pref={})
    k = [f.tipo for f in d.folhas].index("geral")
    return d, k, d.folhas[k]


def test_prancha_geral_vistas_escalas_e_titulos():
    m = portico()
    d, k, fo = _geral(m)
    assert [f.tipo for f in d.folhas] == ["conjunto", "vistas", "geral"]
    assert [v.id for v in fo.vistas] == ["g:portico", "g:iso", "g:superior", "g:lateral"]
    assert fo.vistas[0].titulo.endswith("EIXO 2") and fo.vistas[0].nome == "lateral"   # pórtico do meio (x = 4000)
    assert all(v.estilo == "geral" for v in fo.vistas)
    gs = PR.grupos(d, k)
    tit = [p[4] for g in gs if g.tipo == "vista" for p in g.prims if p[0] == "t"]
    assert any(t.startswith("ESCALA 1:") for t in tit) and "VISTA SUPERIOR" in tit
    # ids das cotas com o id da vista: não colidem com os da folha 2
    ids2 = {c["id"] for v in d.folhas[1].vistas for c in v.cotas}
    ids3 = {c["id"] for v in fo.vistas for c in v.cotas}
    assert ids3 and not ids2 & ids3 and all(i.startswith("g:") for i in ids3)
    # nada sai da moldura nem entra no carimbo (centros das vistas)
    from nucleo.detalhe import formatos as F
    r, c = F.moldura(fo.formato), F.carimbo(fo.formato)
    for v in fo.vistas:
        hw, hh = v.meia
        assert r.x < v.centro[0] - hw and v.centro[0] + hw < r.x2 and r.y < v.centro[1] - hh < v.centro[1] + hh < r.y2
        assert not F.Ret(v.centro[0] - hw, v.centro[1] - hh, 2 * hw, 2 * hh).cruza(c)


def test_eixos_bolhas_niveis_e_cadeia():
    m = portico()
    rot = EX.rotulos(m, list(m.barras))
    assert rot["x"] == [(0.0, "1"), (4000.0, "2"), (7000.0, "3")] and [t for _, t in rot["y"]] == ["A", "B"]
    assert EX.letras(26)[8] == "J" and EX.letras(25)[-1] == "A1"           # sem I e O
    _d, _k, fo = _geral(m)
    sup = next(v for v in fo.vistas if v.id == "g:superior")
    tipos = {c["tipo"]: c for c in sup.cotas}
    assert tipos["gx"]["rotulos"] == ["1", "2", "3"] and tipos["gy"]["rotulos"] == ["A", "B"]
    ch = sorted(c["texto"] for c in sup.cotas if c["tipo"] == "h")
    assert ch == ["3000", "4000", "7000"]                                   # vãos + total
    pr = PR.prims_cota(tipos["gx"], *sup.meia, sup.escala, sup.cx, sup.cy)
    assert len([p for p in pr if p[0] == "c"]) == 3 and any(p[0] == "le" for p in pr)   # bolhas + traço-ponto
    lat = next(v for v in fo.vistas if v.id == "g:lateral")
    nv = [(c["texto"], c["nome"]) for c in lat.cotas if c["tipo"] == "el"]
    assert nv == [("±0,00", "BASE DOS PILARES"), ("+3,00", "TOPO DO PILAR")]
    assert EX.texto_m(8010) == "+8,01" and EX.texto_m(-1250) == "-1,25"


def test_cumeeira_parciais_e_rotulos():
    from nucleo import modelador as MD
    m = portico()
    t1 = next(n for n, p in m.juntas.items() if np.allclose(p, (0, 0, 3000)))
    t2 = next(n for n, p in m.juntas.items() if np.allclose(p, (0, 2500, 3000)))
    c = MD.adicionar_no(m, 0.0, 1250.0, 4200.0)
    MD.adicionar_barra(m, t1, c, "I200")
    MD.adicionar_barra(m, c, t2, "I200")
    nomes = [n for _z, n in EX.niveis_nomeados(m, list(m.barras))]
    assert nomes == ["BASE DOS PILARES", "TOPO DO PILAR", "CUMEEIRA"]
    est = E.novo()
    est["opcoes"] = {"rotulos": True}
    _d, _k, fo = _geral(m, est)
    po = fo.vistas[0]
    rot = next(c for c in po.cotas if c["tipo"] == "rot")
    assert len(rot["itens"]) == len(po.geo.barras) and rot["itens"][0][4].endswith(" m")
    # cadeia parcial: vãos iguais seguidos juntos
    vg = type("G", (), {"eixos": np.array([[[x, 0.0], [x + 250.0, 0.0]] for x in range(0, 3000, 250)]),
                        "largura": 3000.0})()
    hs = EX.parciais(m, vg, "g:p", 6.0)
    assert hs == [] or all(" × " in c["texto"] or c["texto"].isdigit() for c in hs)
    vg.eixos = np.array([[[0.0, 0], [100.0, 0]], [[100.0, 0], [1100.0, 0]], [[1100.0, 0], [2100.0, 0]]])
    vg.largura = 2100.0
    assert [c["texto"] for c in EX.parciais(m, vg, "g:p", 6.0)] == ["100", "2 × 1000 = 2000"]   # 29/dez: fecha


def test_quantidades_cores_e_dxf(tmp_path):
    m = portico()
    est = E.novo()
    est["opcoes"] = {"cores": True, "eixo": True}      # comprimento entre nós
    d, k, fo = _geral(m, est)
    qs = fo.extras["quantidades"]
    assert sum(q["massa"] for q in qs) == pytest.approx(d.lista.massa_total)
    i200 = next(q for q in qs if q["perfil"].startswith("I200"))
    assert i200["L"] == pytest.approx((6 * 3000 + 2 * 7000 + 3 * 2500) / 1000)
    lin = GE.linhas_quantidades(qs)
    assert lin[-1][0] == "Total"
    gs = PR.grupos(d, k)
    lcs = [p for g in gs if g.tipo == "vista" for p in g.prims if p[0] == "lc"]
    pal = GE.paleta(m)
    assert {p[3] for p in lcs} == set(pal.values()) and len(pal) == 2
    tab = next(g for g in gs if g.id == "tabela:quant")
    assert any(p[0] == "lc" for p in tab.prims)                             # cor da família na tabela
    obra = next(g for g in gs if g.id == "campo:obra")
    assert obra.dados["chave"] == "projeto"
    from nucleo.detalhe import dxf
    doc = dxf.documento(d)
    cores = {e.dxf.true_color for e in doc.modelspace().query('LINE[layer=="VISTAS"]') if e.dxf.hasattr("true_color")}
    assert {int(c.lstrip("#"), 16) for c in pal.values()} <= cores
    # sem a opção: preto
    d2, k2, _ = _geral(m)
    assert not [p for g in PR.grupos(d2, k2) if g.tipo == "vista" for p in g.prims if p[0] == "lc"]


def test_carimbo_numero_grande_e_nome_da_folha():
    m = portico()
    d, k, fo = _geral(m)
    assert fo.campos["numero"] == "03" and fo.titulo == "Prancha geral"
    g = next(g for g in PR.grupos(d, k) if g.id == "campo:numero")
    ts = [p for p in g.prims if p[0] == "t"]
    assert ("03", "Prancha geral") == (ts[1][4], ts[2][4]) and ts[1][3] > 5


def test_edicoes_das_cotas_da_prancha():
    m = portico()
    est = E.novo()
    est["cotas"] = {"g:superior:gx": {"texto": "P1, P2, P3", "lado": 20.0}, "g:lateral:el:3000": {"oculta": True}}
    _d, _k, fo = _geral(m, est)
    sup = next(v for v in fo.vistas if v.id == "g:superior")
    gx = next(c for c in sup.cotas if c["tipo"] == "gx")
    pr = PR.prims_cota(gx, *sup.meia, sup.escala, sup.cx, sup.cy)
    assert gx["lado"] == 20.0 and [p[4] for p in pr if p[0] == "t"] == ["P1", "P2", "P3"]
    lat = next(v for v in fo.vistas if v.id == "g:lateral")
    assert next(c for c in lat.cotas if c["id"] == "g:lateral:el:3000")["oculta"]
    assert EX.ARRASTO["gx"](0, 5) == 5 and EX.ARRASTO["gy"](5, 0) == -5 and EX.ARRASTO["hs"](0, 3) == 3


def test_chamadas_de_detalhe_e_nota():
    est = E.novo()
    est["chamadas"] = [{"id": 1, "folha": "f3", "tipo": "detalhe", "ponta": [100, 100], "pos": [130, 120],
                        "numero": CH.proximo_numero(est)},
                       {"id": 2, "folha": "f3", "tipo": "nota", "ponta": [50, 50], "pos": [70, 60],
                        "texto": "VER DETALHE\nSOLDA", "cor": "#c62828"}]
    det = CH.prims(est["chamadas"][0])
    assert [p[0] for p in det].count("c") == 2 and ("t", 130.0, 120.0, CH.H_NUM, "1", "cm", 0.0) in det
    nota = CH.prims(est["chamadas"][1])
    assert any(p[0] == "p" for p in nota) and [p[4] for p in nota if p[0] == "t"] == ["VER DETALHE", "SOLDA"]
    assert CH.proximo_numero(est) == 2 and CH.novo_id(est) == 3
    m = portico()
    d, k, _fo = _geral(m, est)
    gs = [g for g in PR.grupos(d, k) if g.tipo == "chamada"]
    assert [g.cor for g in gs] == [None, "#c62828"]
    assert not [g for g in PR.grupos(d, 0) if g.tipo == "chamada"]          # só na folha dela
