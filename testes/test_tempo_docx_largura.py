"""Rodada 28 de tempo — tabela nova na memória sem varrer o documento (memoria_calculo.documento.largura_rapida): o
add_table do python-docx acha a última seção por XPath em todos os parágrafos (~1,4 ms por tabela, crescendo com o
documento; o passo a passo de cada elemento põe 6 tabelas por barra: 150 barras, 900 tabelas, 1,23 s só nisso).
A última seção é a w:sectPr filha do corpo: mesma largura, mesmo XML."""
import io
import time
import zipfile

import pytest

docx = pytest.importorskip("docx")

from nucleo.memoria_calculo import documento as DOC  # noqa: E402


def _xml(d) -> bytes:
    b = io.BytesIO()
    d.save(b)
    with zipfile.ZipFile(io.BytesIO(b.getvalue())) as z:
        return z.read("word/document.xml")


def _encher(d, n):
    for k in range(n):
        d.add_paragraph(f"parágrafo {k}")
        if k % 10 == 0:
            t = d.add_table(rows=2, cols=3)
            t.cell(0, 0).text = str(k)


def _margens(d):
    from docx.shared import Cm
    s = d.sections[0]
    s.left_margin, s.right_margin, s.page_width = Cm(3), Cm(2), Cm(21)


def test_mesma_largura_e_mesmo_xml():
    a, b = docx.Document(), docx.Document()
    _margens(a)
    _margens(b)
    DOC.largura_rapida(b)
    assert b._block_width == a._block_width
    _encher(a, 120)
    _encher(b, 120)
    assert _xml(a) == _xml(b)


def test_sem_secao_no_corpo_como_o_python_docx():
    d = docx.Document()
    DOC.largura_rapida(d)
    corpo = d.element.body
    corpo.remove(corpo.sectPr)
    with pytest.raises(IndexError):
        d._block_width


def test_tabela_nao_fica_mais_lenta_com_o_documento():
    d = docx.Document()
    DOC.largura_rapida(d)
    for k in range(4000):
        d.add_paragraph(str(k))
    t = time.perf_counter()
    for _ in range(200):
        d.add_table(rows=1, cols=2)
    assert time.perf_counter() - t < 0.5                   # antes: ~1,4 ms × 200 só na largura, crescendo
