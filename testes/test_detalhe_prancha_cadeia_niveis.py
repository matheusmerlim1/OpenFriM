"""Prancha geral (rodada 6, 29/dez): "6 × 250" e "18 × 250" não fechavam com 2000/5000 — agora "n × p = L", a
cadeia fecha NO EIXO (as pernas do pilar treliçado saem, nunca junta vãos através de um eixo) e cada cota tem a
extensão até o nó; os níveis têm o MESMO nome em todas as vistas (do modelo) e, juntos demais para o nome embaixo,
o nome curto vai na mesma linha do EL (antes sumia)."""
from types import SimpleNamespace

import numpy as np

from nucleo.detalhe import eixos as EX, primitivas as PR
from testes.detalhe_modelos_tipicos import galpao


def _vg(xs, y=100.0):
    e = np.array([[[a, y], [b, y]] for a, b in zip(xs[:-1], xs[1:])], float)
    return SimpleNamespace(eixos=e, largura=float(xs[-1] - xs[0]))


def test_cadeia_fecha_no_eixo_com_total_e_extensao():
    xs = [-125.0, 125.0] + [125.0 + 250 * k for k in range(1, 7)] + [1875.0, 2125.0]   # pernas ±125 nos eixos 0 e 2000
    cs = EX.parciais(None, _vg(xs), "g:portico", 6.0, eixos_h=[0.0, 2000.0])
    assert cs[0]["a"] == 0.0 and cs[-1]["b"] == 2000.0
    assert sum(c["b"] - c["a"] for c in cs) == 2000.0
    assert any(c["texto"].endswith(" = " + f"{c['b'] - c['a']:.0f}") for c in cs if " × " in c["texto"])
    assert all("pa" in c and "pb" in c for c in cs)
    ls = [p for p in EX.prims(cs[1], 50.0, 20.0, 10.0, 0.0, 0.0) if p[0] == "l" and p[1] == p[3]]
    assert min(min(p[2], p[4]) for p in ls) < 15.0              # extensão sai do nó (y 100 → 10 mm), não da borda (20)


def test_nao_junta_vaos_atraves_do_eixo():
    xs = [0.0, 500.0, 1000.0, 1500.0]
    cs = EX.parciais(None, _vg(xs), "g:p", 6.0, eixos_h=[0.0, 1000.0])
    assert [(c["a"], c["b"]) for c in cs] == [(0.0, 1000.0), (1000.0, 1500.0)]


def test_nome_do_nivel_igual_em_todas_as_vistas():
    m = galpao()
    todos = {c["a"]: c["nome"] for c in EX.niveis(m, "a", list(m.barras))}
    meia = [f for f, b in m.barras.items() if m.juntas[b["i"]][1] < 1.0 and m.juntas[b["j"]][1] < 1.0]
    for c in EX.niveis(m, "b", meia):
        assert c["nome"] == todos.get(c["a"], c["nome"])


def test_nome_na_mesma_linha_quando_junto():
    c = {"tipo": "el", "a": 700.0, "b": 700.0, "lado": 8.0, "texto": "+0,70", "nome": "BANZO INF. TRELIÇA",
         "nome_linha": True}
    ts = [p[4] for p in PR.prims_cota(c, 10.0, 10.0, 10.0, 0.0, 0.0) if p[0] == "t"]
    assert ts == ["+0,70", "BANZO INF."]
