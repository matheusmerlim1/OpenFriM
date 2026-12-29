"""Detalhamento (núcleo): folhas como as abas do SOLIDWORKS (A0–A4, retrato, escala da folha, folhas em branco,
ordem), vistas inseridas e projetadas (alinhadas com a mãe), barras ocultas, vistas automáticas apagadas e as cotas
da Cota inteligente presas aos nós (horizontal, vertical, alinhada, 3D na isométrica, ângulo, EL, cadeia e linha de
base) — e que tudo volta igual do .$2k."""
import numpy as np
import pytest

from nucleo.detalhe import cotas_usuario as CU, estado as E, folha as FO, folhas as FL, formatos as F
from nucleo.detalhe import primitivas as PR, projecao as P
from testes.detalhe_modelos import portico

pytestmark = pytest.mark.usefixtures("folhas_separadas")    # folha única: test_detalhe_unica


def _no(m, x, y, z):
    return next(n for n, p in m.juntas.items() if np.allclose(p, (x, y, z)))


def test_formatos_a0_e_retrato():
    assert F.tamanho("A0") == (1189.0, 841.0) and F.tamanho("A3R") == (297.0, 420.0)
    assert F.nome("A3", True) == "A3R" and F.nome("A3R", False) == "A3" and F.retrato("A4R")
    for fmt in F.FORMATOS:
        r, c = F.moldura(fmt), F.carimbo(fmt)
        assert r.contem(c)
        for _k, cel in F.celulas_carimbo(fmt):
            assert c.contem(cel, 1e-6), (fmt, _k)


def test_folhas_padrao_branca_ordem_formato_e_escala():
    m = portico()
    est = E.novo()
    assert [f.tipo for f in FO.gerar(m, est, pref={}).folhas] == ["conjunto", "vistas", "geral"]
    est["folhas"] = [{"id": "f2", "tipo": "vistas", "formato": "A2", "escala": 20},
                     {"id": "f3", "tipo": "branca", "nome": "DETALHES", "formato": "A4R"},
                     {"id": "f1", "tipo": "conjunto"}]
    des = FO.gerar(m, est, pref={})
    assert [(f.id, f.formato, f.nome) for f in des.folhas] == [("f2", "A2", "Folha 1"), ("f3", "A4R", "DETALHES"),
                                                               ("f1", "A3", "Folha 3")]
    assert all(v.escala == 20 for v in des.folhas[0].vistas)
    assert des.folhas[0].campos["escala"] == "1:20" and des.folhas[1].vistas == []
    assert des.folhas[2].campos["folha"].startswith("3 ")
    PR.grupos(des, 1)                                          # folha em branco desenha (moldura e carimbo)


def test_vista_inserida_projetada_alinhada_e_barras_ocultas():
    m = portico()
    est = E.novo()
    est["folhas"] = [{"id": "f1", "tipo": "branca"}]
    est["vistas_usuario"] = [{"id": "v1", "tipo": "frontal", "folha": "f1", "pos": [150, 200]},
                             {"id": "v2", "tipo": "superior", "folha": "f1", "pos": [170, 90], "pai": "v1"},
                             {"id": "v3", "tipo": "lateral", "folha": "f1", "pos": [300, 230], "pai": "v1"}]
    est["vistas"] = {"v1": {"escala": 50}}
    fo = FO.gerar(m, est, pref={}).folhas[0]
    v1, v2, v3 = fo.vistas
    assert v2.escala == v3.escala == 50                       # projetadas: a escala da mãe
    assert v2.centro == (150, 90) and v2.cx == v1.cx and v2.trava == "x"
    assert v3.centro == (300, 200) and v3.cy == v1.cy and v3.trava == "y"
    est["vistas"]["v2"] = {"alinhada": False}
    v2 = FO.gerar(m, est, pref={}).folhas[0].vistas[1]
    assert v2.centro == (170, 90) and v2.trava is None
    diag = [f for f, b in m.barras.items() if b["secao"] == "T60"]
    est["vistas"]["v1"]["ocultas"] = diag
    v1 = FO.gerar(m, est, pref={}).folhas[0].vistas[0]
    assert not set(diag) & set(v1.geo.barras) and len(v1.geo.dono) == len(v1.geo.contorno)
    assert len(v1.geo.eixos) == len(m.barras) - len(diag)


def test_projetada_do_lado_do_clique():
    assert FL.projetada("frontal", 100, 5) == "lateral" and FL.projetada("frontal", -100, 5) == "lateral_dir"
    assert FL.projetada("frontal", 5, -80) == "superior" and FL.projetada("frontal", 5, 80) == "inferior"
    assert FL.projetada("lateral", 100, 0) == "posterior" and FL.projetada("iso", 100, 0) is None


def test_vista_automatica_apagada():
    m = portico()
    est = E.novo()
    est["vistas"] = {"lateral": {"apagada": True}}
    assert [v.id for v in FO.gerar(m, est, pref={}).folhas[1].vistas] == ["frontal", "superior"]


def test_cota_inteligente_mede_o_modelo():
    m = portico()
    a, b, c = _no(m, 0, 0, 0), _no(m, 4000, 0, 3000), _no(m, 7000, 0, 3000)
    t = _no(m, 0, 0, 3000)
    est = E.novo()
    est["cotas_usuario"] = [
        {"id": "c1", "vista": "frontal", "tipo": "lin", "nos": [a, b], "modo": "h", "lado": 10},
        {"id": "c2", "vista": "frontal", "tipo": "lin", "nos": [a, b], "modo": "v", "lado": 10},
        {"id": "c3", "vista": "frontal", "tipo": "lin", "nos": [a, b], "modo": "a", "lado": 10, "prefixo": "L=",
         "tol": "±2"},
        {"id": "c4", "vista": "iso", "tipo": "lin", "nos": [a, _no(m, 4000, 2500, 3000)], "modo": "a", "lado": 5},
        {"id": "c5", "vista": "frontal", "tipo": "ang", "nos": [a, t, b], "lado": 15},
        {"id": "c6", "vista": "frontal", "tipo": "el", "nos": [b], "lado": 4},
        {"id": "c7", "vista": "frontal", "tipo": "lin", "nos": [t, b, c], "modo": "h", "lado": -12, "serie": "base"},
        {"id": "c8", "vista": "frontal", "tipo": "lin", "nos": [t, b, c], "modo": "h", "lado": 20, "serie": "cadeia"},
        {"id": "c9", "vista": "frontal", "tipo": "lin", "nos": [a, 999999], "modo": "h"}]
    des = FO.gerar(m, est, pref={})
    cs = {c["id"]: c for v in des.folhas[0].vistas + des.folhas[1].vistas for c in v.cotas if c.get("usuario")}
    assert cs["u:c1:0"]["texto"] == "4000" and cs["u:c2:0"]["texto"] == "3000" and cs["u:c3:0"]["texto"] == "L=5000 ±2"
    assert cs["u:c4:0"]["texto"] == f"{np.sqrt(4000**2 + 2500**2 + 3000**2):.0f}"     # isométrica: 3D
    assert cs["u:c5"]["texto"] == f"{np.degrees(np.arctan2(4000, 3000)):.1f}°"
    assert cs["u:c6"]["texto"] == "EL +3000"
    assert [cs[f"u:c7:{k}"]["texto"] for k in range(2)] == ["4000", "7000"]
    assert cs["u:c7:1"]["lado"] == -12 - CU.PASSO                       # linha de base: afasta a 2ª
    assert [cs[f"u:c8:{k}"]["texto"] for k in range(2)] == ["4000", "3000"]
    assert not any(k.startswith("u:c9") for k in cs)                     # nó que sumiu: a cota some
    for k in range(2):
        PR.grupos(des, k)                                                # todas desenham
    m.juntas[b] = np.array([4500.0, 0, 3000])                            # o modelo mudou: a cota acompanha
    cs = {c["id"]: c for v in FO.gerar(m, est, pref={}).folhas[1].vistas for c in v.cotas if c.get("usuario")}
    assert cs["u:c1:0"]["texto"] == "4500"


def test_cota_desenho_posicao_e_modo():
    assert CU.modo_pela_posicao((0, 0), (40, 20), (20, -15)) == "h"
    assert CU.modo_pela_posicao((0, 0), (40, 20), (60, 10)) == "v"
    assert CU.modo_pela_posicao((0, 0), (40, 20), (60, 40)) == "a"
    assert CU.lado_pela_posicao("h", (0, 0), (40, 20), (20, -15)) == pytest.approx(-25)
    c = {"tipo": "ulin", "modo": "h", "pts": [(0, 0), (40, 20)], "lado": -25.0, "texto": "4000"}
    ps = CU.prims(c)
    linha = [p for p in ps if p[0] == "l" and p[2] == p[4]][0]
    assert linha[2] == pytest.approx(-15) and [p for p in ps if p[0] == "t"][0][4] == "4000"
    assert CU.normal(c) == pytest.approx((0, 1))


def test_estado_novo_no_s2k_e_estado_antigo():
    m = portico()
    est = E.do_modelo(m)
    est["folhas"] = [{"id": "f1", "tipo": "conjunto"}, {"id": "f3", "tipo": "branca", "formato": "A2R"}]
    est["vistas_usuario"] = [{"id": "v1", "tipo": "iso", "folha": "f3", "pos": [100, 100]}]
    est["cotas_usuario"] = [{"id": "c1", "vista": "v1", "tipo": "el", "nos": [next(iter(m.juntas))]}]
    linhas = E.linhas_s2k(m)
    m2 = portico()
    E.ler_s2k(m2, linhas)
    assert E.normalizar(m2.detalhamento) == E.normalizar(est)
    velho = portico()
    velho.detalhamento = {"v": 1, "formato": "A2", "carimbo": {}, "vistas": {}, "cotas": {}, "baloes": {},
                          "baloes_usuario": [], "notas": [{"id": 1, "folha": 2, "pos": [50, 50], "texto": "N"}]}
    e = E.do_modelo(velho)
    assert e["folhas"] == [] and e["cotas_usuario"] == []
    des = FO.gerar(velho, pref={})
    assert des.folhas[1].notas and des.folhas[0].formato == "A2"         # nota antiga (folha 2) continua na 2


def test_galpao_simulado_grande_rapido():
    """Modelo grande (porticos repetidos): projeção das vistas inseridas só quando pedidas."""
    import time
    m = portico(vaos_x=(3000.0,) * 20)
    est = E.novo()
    est["vistas_usuario"] = [{"id": f"v{k}", "tipo": t, "folha": "f2", "pos": [100 + 30 * k, 100]}
                             for k, t in enumerate(P.TIPOS)]
    cache = {}
    t0 = time.perf_counter()
    FO.gerar(m, est, pref={}, cache=cache)
    FO.gerar(m, est, pref={}, cache=cache)
    assert time.perf_counter() - t0 < 3.0
    assert set(cache["geos"]) == set(P.TIPOS)
