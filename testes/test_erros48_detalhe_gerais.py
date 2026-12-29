"""Regressão (erros-48): o bloco NOTAS GERAIS ia sempre logo acima do carimbo — na prancha geral a tabela de
quantidades fica ali e o bloco caía por cima dela (pórtico de teste, A3 e galpão, A1). Agora, ocupado, vai ao lugar
livre mais perto (sem cruzar vistas, listas, tabelas e carimbo)."""
from nucleo.detalhe import anotacoes as AN, estado as E, folha as FO, formatos as F
from nucleo.detalhe.ampliado import _ocupados
from testes.detalhe_modelos import portico


def _ret(fo, t):
    x, y = AN.lugar_gerais(fo, t)
    w, h = AN.tamanho_gerais(t)
    return F.Ret(x, y + AN.H_TIT - h, w, h)


def test_notas_gerais_nao_cobrem_a_tabela_da_prancha_geral():
    d = FO.gerar(portico(), E.novo(), pref={})
    t = AN.texto_padrao()
    geral = [fo for fo in d.folhas if fo.tipo == "geral"]
    assert geral
    for fo in d.folhas:
        r = _ret(fo, t)
        assert F.moldura(fo.formato, fo.modelo).contem(r), fo.tipo
        assert not any(r.cruza(o) for o in _ocupados(fo)), fo.tipo


def test_folha_livre_fica_acima_do_carimbo():
    fo = FO.Folha(1, "A3", "conjunto")
    t = AN.texto_padrao()
    c = F.carimbo("A3")
    x, y = AN.lugar_gerais(fo, t)
    assert abs(x - (c.x + 2.0)) < 1e-9 and abs(_ret(fo, t).y - (c.y2 + 4.0)) < 1e-9
