"""Rodada 49 de tempo: a escala de cores de cada análise no Word (célula da 3ª coluna juntando as linhas das 4
vistas) sem o merge do python-docx (nucleo/memoria_calculo/documento.juntar_coluna) — ele procura a extensão da
junção pelas células da tabela inteira (~1 ms por análise, 160 no andaime). Mesmo XML da tabela; com a coluna já
escrita ou já mesclada, o merge dele."""
import docx
from docx.shared import Cm

from nucleo.memoria_calculo import documento as D
from testes.cronometro import mais_rapida


_DOC = []


def _tabela(linhas, escrever_baixo=False):
    if not _DOC:
        _DOC.append(docx.Document())
    t = _DOC[0].add_table(rows=linhas, cols=3)
    for i in range(linhas):
        for j in range(2):
            t.cell(i, j).paragraphs[0].add_run(f"{i}{j}")
    if escrever_baixo:
        t.cell(linhas - 1, 2).paragraphs[0].add_run("já escrito")
    return t


def _xml(juntar, linhas, escrever_baixo=False):
    t = _tabela(linhas, escrever_baixo)
    c = juntar(t, linhas)
    c.width = Cm(2.8)
    c.paragraphs[0].add_run("escala")
    return t._tbl.xml


def _dele(t, n):
    return t.cell(0, 2).merge(t.cell(n - 1, 2))


def _novo(t, n):
    return D.juntar_coluna(t, 2, n)


def test_mesmo_xml_do_merge():
    for n in (2, 3, 4):
        assert _xml(_novo, n) == _xml(_dele, n), n
    assert _xml(_novo, 2, True) == _xml(_dele, 2, True)


def test_mais_rapido():
    """Tabela da análise inteira (2 × 3 com as 4 vistas) + junção: medido ~0,5 × ~1,3 ms."""
    def com(juntar):
        return lambda: [juntar(_tabela(2), 2) for _ in range(20)]
    mais_rapida(com(_novo), com(_dele), fator=0.8)
