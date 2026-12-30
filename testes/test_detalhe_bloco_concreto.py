"""Bloco de concreto da base no detalhamento (pedido do usuário 29/dez: "nesse projeto tem o bloco de concreto ... ele
tem que mostrar no detalhamento"). O dado é o RESSALTO do chumbador (ligacao "ressalto", bx × by × hp): o bloco
aparece nas vistas (contorno + hachura), no detalhe da base (largura, EL do fundo) e na lista consolidada; o
ressalto comum às pernas de um pilar treliçado é UM bloco."""
from types import SimpleNamespace

import numpy as np

from nucleo.detalhe import blocos as BL, consolidada as CO, cotas_coerencia as CC, folha as FO, projecao as P
from testes.detalhe_completo import detalhar
from testes.detalhe_modelos_tipicos import galpao


def _com_blocos(m, b=300.0, h=300.0):
    for j in m.restricoes:
        m.chumbadores[j] = {"ligacao": "ressalto", "bx": b, "by": b, "hp": h, "fc": 25.0}
    return m


def test_pernas_de_um_pilar_com_o_mesmo_ressalto_viram_um_bloco():
    bs = [{"j": j, "c": (x, y), "z": 300.0, "bx": 400.0, "by": 400.0, "h": 300.0, "fc": 25.0, "ch": {}}
          for j, (x, y) in enumerate([(-22.7, -22.7), (-22.7, 22.7), (22.7, 22.7), (22.7, -22.7), (5000.0, 0.0)])]
    out = BL._juntar(bs)
    assert len(out) == 2 and out[0]["js"] == [0, 1, 2, 3]
    assert np.allclose(out[0]["c"], (0.0, 0.0))


def test_bloco_entra_nas_vistas_na_lista_e_na_chave():
    m = galpao()
    k0 = FO.chave_modelo(m)
    _com_blocos(m)
    assert FO.chave_modelo(m) != k0                                     # mudar o ressalto refaz o desenho
    g = P.geo3d(m)
    assert len(g.blocos) == len(m.restricoes)
    vg = P.projetar(g, "frontal")
    assert vg.blocos and all(len(q) >= 4 for q in vg.blocos)
    assert len(vg.blocos) < len(g.blocos)                               # blocos alinhados na vista: um contorno
    linhas = [i for i in CO.itens(m, SimpleNamespace(itens=[])) if "Bloco de concreto" in i["espec"]]
    assert len(linhas) == 1 and linhas[0]["qtd"] == len(m.restricoes)
    assert "300 × 300 × 300" in linhas[0]["espec"]


def test_galpao_com_blocos_sem_conflito():
    m = _com_blocos(galpao())
    d, _e = detalhar(m)
    assert CC.conferir(m, d) == []
    assert any(getattr(v.geo, "blocos", None) for fo in d.folhas for v in fo.vistas)


def test_cotas_do_detalhe_uma_por_largura_e_um_el_por_fundo():
    quad = np.array([(-200, 0), (200, 0), (200, 300), (-200, 300)], float)
    v = SimpleNamespace(id="d:1", cx=0.0, cy=0.0, escala=20.0, geo=SimpleNamespace(blocos=[quad, quad + (0, 0)]),
                        local=lambda x, y: (x / 20.0, y / 20.0))
    cad = [{"tipo": "h", "id": "x", "a": -125.0, "b": 125.0, "pa": 300.0, "pb": 300.0, "lado": 1.0, "base": 15.0}]
    out = BL.cotas_detalhe(v, cad, None)
    assert [c["tipo"] for c in out] == ["h", "del"]
    assert out[0]["texto"] == "400" and cad[0]["base"] == 0.0           # cotas das peças passam para baixo do bloco
    assert out[1]["texto"].startswith("EL")


def test_bloco_na_tabela_da_prancha_geral():
    from nucleo.detalhe import geral as GE
    m = _com_blocos(galpao())
    qs = GE.quantidades(m, SimpleNamespace(itens=[]))
    assert len(qs) == 1 and "Bloco de concreto" in qs[0]["perfil"] and qs[0]["L"] is None
