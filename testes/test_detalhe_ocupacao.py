"""Ocupação da folha (nucleo/detalhe/ocupacao): retângulos dos elementos e conferência de sobreposição — acha uma
nota posta em cima da lista, um balão que cruza o título e a saída da moldura."""
from nucleo.detalhe import estado as E, folha as FO, formatos as F, ocupacao as OC
from testes.detalhe_modelos import portico


def test_caixa_texto():
    r = OC.caixa_texto(10, 20, 2.5, "ABCD", "cm")
    from nucleo.detalhe.largura import largura
    assert abs(r.w - largura("ABCD", 2.5)) < 1e-9 and abs(r.x + r.w / 2 - 10) < 1e-9 and abs(r.y + r.h / 2 - 20) < 1e-9
    v = OC.caixa_texto(10, 20, 2.5, "ABCD", "cb", 90.0)
    assert v.h > v.w


def test_elementos_e_sobreposicao():
    m = portico()
    est = E.novo()
    d = FO.gerar(m, est, pref={})
    tipos = {e.tipo for e in OC.elementos(d, 0)}
    assert {"carimbo", "tabela", "vista", "titulo"} <= tipos
    tab = next(e for e in OC.elementos(d, 0) if e.id == "tabela:0")
    est["notas"].append({"id": 1, "folha": d.folhas[0].id, "pos": [tab.ret.x + 2, tab.ret.y2 - 2], "texto": "X" * 30})
    d = FO.gerar(m, est, pref={})
    assert ("tabela:0", "nota:1") in OC.sobreposicoes(d, 0) or ("nota:1", "tabela:0") in OC.sobreposicoes(d, 0)
    r = F.moldura(d.folhas[0].formato)
    est["notas"][0]["pos"] = [r.x2 - 5, r.y2 - 30]
    d = FO.gerar(m, est, pref={})
    assert ("nota:1", "moldura") in OC.sobreposicoes(d, 0)


def test_cruzamento_de_segmentos():
    assert OC._cruzam((0, 0), (10, 10), (0, 10), (10, 0))
    assert not OC._cruzam((0, 0), (10, 0), (0, 5), (10, 5))
    assert OC._passa(((0, 0), (10, 0)), (5, 1), 2) and not OC._passa(((0, 0), (10, 0)), (5, 3), 2)
