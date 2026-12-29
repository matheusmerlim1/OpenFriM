"""Prancha geral com muitos perfis (~40): a tabela de quantidades passava da moldura no A4 deitado e espremia a
isométrica no A3 — agora se divide em colunas lado a lado (cabeçalho repetido) e fica na moldura, acima do carimbo."""
import pytest

from nucleo.detalhe import estado as E, folha, formatos as F, geral as GE
from nucleo.edicao.secoes import secao_parametrica
from testes.detalhe_modelos import portico


@pytest.fixture()
def m():
    m = portico(vaos_x=(1500.0,) * 10)
    for k, f in enumerate(list(m.barras)[:40]):                      # 40 seções diferentes
        nome = f"I{100 + 5 * k}"
        m.secoes[nome] = secao_parametrica(nome, "I", "A36", 100 + 5 * k, 100, 8, 5)
        m.barras[f]["secao"] = nome
    return m


def test_colunas_tabela():
    assert GE.colunas_tabela(5, 120.0, 100.0) == 1
    assert GE.colunas_tabela(41, 190.0, 60.0) == 2                    # limitada pela largura mínima
    assert GE.colunas_tabela(41, 400.0, 60.0) == 4


@pytest.mark.parametrize("fmt", ["A4", "A3"])
def test_tabela_de_muitos_perfis_cabe_na_folha(m, fmt):
    est = E.novo()
    est["formato"] = fmt
    fo = next(f for f in folha.gerar(m, est, {}).folhas if f.tipo == "geral")
    n = len(GE.linhas_quantidades(fo.extras["quantidades"]))
    tab, mol, car = fo.extras["tabela"], F.moldura(fmt), F.carimbo(fmt)
    assert n > 40 and mol.contem(tab) and not tab.cruza(car)
    assert tab.h < GE.H_TIT + 6.0 + n * 4.0                          # dividida em colunas
    pr = GE._tabela(tab, fo.extras["quantidades"], None)
    textos = [p[4] for p in pr if p[0] == "t"]
    assert sum(t == "Total" for t in textos) == 1 and textos.count(textos[1]) > 1   # cabeçalho repetido
    iso = next(v for v in fo.vistas if v.id == "g:iso")
    hw, hh = iso.meia
    assert not F.Ret(iso.centro[0] - hw, iso.centro[1] - hh, 2 * hw, 2 * hh).cruza(tab)
