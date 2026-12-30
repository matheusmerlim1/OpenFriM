"""Detalhe típico da BASE DO PILAR (pedido do usuário 29/dez: "ficou confuso o detalhamento" — o detalhe A da base era
um recorte da vista frontal com peças de outra profundidade, sem placa nem chumbador). O círculo A do usuário sobre a
base vira "DETALHE A — BASE DO PILAR — TÍPICO n LOCAIS": elevação só da face da frente, concreto hachurado,
chumbadores traço-ponto com hef, cadeia vertical única + total, EL do topo e do fundo, um ângulo, solda TÍP. por tipo
de junta, rótulos de um lado e a planta CORTE A-A ao lado; conferência automática (nucleo/detalhe/conferir_detalhe)."""
import re
from types import SimpleNamespace

import numpy as np

from nucleo.detalhe import bases as BA, conferir_detalhe as CD, cotas_coerencia as CC, estado as E
from testes.detalhe_completo import detalhar
from testes.detalhe_modelos_tipicos import galpao


def _com_chumbadores(m, ligacao="ressalto"):
    for j in m.restricoes:
        ch = {"ligacao": ligacao, "n": 4, "d": "5/8", "material": "F1554-36", "hef": 250.0, "fc": 25.0,
              "bx": 400.0, "by": 400.0, "hp": 300.0, "laje": 150.0, "solda_b": 5.0, "solda_lw": 100.0,
              "linhas": 2, "colunas": 2, "sx": 200.0, "sy": 200.0, "ha": 400.0, "graute": True}
        m.chumbadores[j] = ch
    return m


def _bases(ligacao):
    m = _com_chumbadores(galpao(), ligacao)
    est = E.novo()
    est["opcoes"]["ligacoes"] = True
    d, _e = detalhar(m, est)
    return m, d, [v for fo in d.folhas for v in fo.vistas if v.id.startswith("base:")]


def _prims(v, tipo="dgeo"):
    return [p for c in v.cotas if c["tipo"] == tipo for p in c["prims"]]


def test_circulo_do_usuario_vira_base_tipica_com_tudo():
    m, d, vs = _bases("ressalto")
    assert len(vs) == 1                                        # todas as bases iguais: um tipo
    v = vs[0]
    assert re.fullmatch(r"DETALHE A — BASE DO PILAR — TÍPICO \d+ LOCAIS", v.titulo)
    assert not any(x.titulo.startswith("DETALHE A") and getattr(x, "circulo", None)
                   for fo in d.folhas for x in fo.vistas)
    assert any(p[0] == "le" for p in _prims(v))                # chumbador em traço-ponto
    vs_ = [c for c in v.cotas if c["tipo"] == "v" and ":pa:" not in c["id"]]
    assert any("(hef)" in c["texto"] for c in vs_)
    assert sum(1 for c in vs_ if ":vT:" in c["id"]) == 1       # cadeia única + a total
    assert len({c["lado"] for c in vs_ if ":v:" in c["id"]}) == 1
    els = [c["texto"] for c in v.cotas if c["tipo"] == "del"]
    assert "EL ±0" in els and "EL -300" in els and "EL -450" in els     # topo, junta bloco–laje e fundo
    assert len([c for c in v.cotas if c["tipo"] == "dang"]) <= 1
    sol = [c for c in v.cotas if c["tipo"] == "dsolda"]
    assert sol and all(c.get("tip") for c in sol)
    rot = [c for c in v.cotas if c["tipo"] == "drot"]
    txt = " ".join(c["texto"] for c in rot)
    assert "Chumbador" in txt and "Bloco de concreto 400 × 400 × 300" in txt and "Laje de concreto" in txt
    xs = {round(c["pos"][0], 3) for c in rot}
    assert len(xs) == 1                                        # rótulos de um lado
    ys = [c["pos"][1] for c in rot]
    assert ys == sorted(ys, reverse=True)
    assert any(c["tipo"] == "dtxt" and re.fullmatch(r"CORTE ([A-Z])-\1", c["texto"]) for c in v.cotas)
    assert any(":pa:ph" in c["id"] for c in v.cotas) and any(":pa:pv" in c["id"] for c in v.cotas)
    assert [x for x in CD.conferir(d) if "BASE DO PILAR" in x] == [] and CC.conferir(m, d) == []


def test_so_pecas_da_face_da_frente():
    m, _d, vs = _bases("ressalto")
    v = vs[0]
    from nucleo.detalhe import projecao as P
    r, u = P.base(v.nome)
    w = np.cross(r, u)
    b = v.base_pilar
    frente = max(float(np.asarray(m.juntas[j], float) @ w) for j in b.js)
    for f in v.geo.barras:
        for k in ("i", "j"):
            assert float(np.asarray(m.juntas[m.barras[f][k]], float) @ w) >= frente - 1.0


def test_placa_de_base_com_graute_e_furos():
    _m, d, vs = _bases("placa")
    v = vs[0]
    txt = " ".join(c["texto"] for c in v.cotas if c["tipo"] == "drot")
    assert re.search(r"Item \d+: Placa de base", txt) and "Graute e = 25" in txt
    planta = next(c for c in v.cotas if c["id"].endswith(":pa:geo"))
    assert sum(1 for p in planta["prims"] if p[0] == "c") == 2 * 4            # chumbador + furo
    assert [x for x in CD.conferir(d) if "BASE DO PILAR" in x] == []


def test_titulo_padrao():
    assert BA.titulo("E", 3) == "DETALHE E — BASE DO PILAR — TÍPICO 3 LOCAIS"
    from nucleo.detalhe import ligacoes as LG
    assert LG.titulo("C", 2) == "DETALHE C — LIGAÇÃO — TÍPICO 2 LOCAIS"


def _des(cotas, **kw):
    v = SimpleNamespace(cotas=cotas, titulo="T", id="base:1", anotar=True, circulo=None, cx=0.0, cy=0.0, escala=10.0,
                        geo=SimpleNamespace(caixa=(-100.0, -100.0, 100.0, 100.0), barras=kw.get("barras", [])),
                        meia=(10.0, 10.0), local=lambda x, y: (x / 10.0, y / 10.0), **{k: w for k, w in kw.items()
                                                                                      if k != "barras"})
    return SimpleNamespace(folhas=[SimpleNamespace(numero=1, vistas=[v])])


def test_conferencia_acusa_seta_longa_fora_e_pecas_de_fora():
    longa = {"tipo": "dsolda", "ponta": (0.0, 0.0), "pos": (40.0, 0.0)}
    assert CD.solda_longa(_des([longa]))
    assert not CD.solda_longa(_des([dict(longa, pos=(12.0, 0.0))]))
    fora = {"tipo": "dsolda", "ponta": (30.0, 0.0), "pos": (40.0, 0.0)}
    assert CD.fora(_des([fora])) and not CD.fora(_des([dict(fora, ponta=(5.0, 0.0))]))
    assert CD.pecas_do_no(_des([], barras=[1, 2], pecas_no={1}))
    assert not CD.pecas_do_no(_des([], barras=[1], pecas_no={1}))


def test_simbolo_de_solda_nao_cruza_linha_de_cota():
    from nucleo.detalhe import detalhe_lugar as DL, primitivas as PR
    from nucleo.detalhe.anotacoes import prims_solda
    _m, _d, vs = _bases("ressalto")
    v = vs[0]
    hw, hh = v.meia
    ls = [[(p[1], p[2]), (p[3], p[4])] for c in v.cotas if c["tipo"] in ("h", "v", "del")
          for p in PR.prims_cota(c, hw, hh, v.escala, v.cx, v.cy) if p[0] == "l"]
    for c in v.cotas:
        if c["tipo"] == "dsolda":
            for p in prims_solda(c):
                if p[0] == "l":
                    assert not DL.cruzamentos((p[1], p[2]), (p[3], p[4]), ls).any(), c["id"]
