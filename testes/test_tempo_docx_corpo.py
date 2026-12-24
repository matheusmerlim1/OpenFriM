"""Rodada 28 de tempo — parágrafo e tabela novos no corpo da memória sem procurar a w:sectPr entre todos os filhos
(memoria_calculo.docx_rapido.corpo_rapido): o python-docx faz essa busca linear a cada parágrafo, O(n²) no documento
(o passo a passo de cada elemento passa de dezenas de milhares de parágrafos). Mesmo lugar, mesmo XML."""
import io
import time
import zipfile

import pytest

docx = pytest.importorskip("docx")

from nucleo.memoria_calculo import docx_rapido as DR  # noqa: E402
from nucleo.memoria_calculo.documento import _Doc  # noqa: E402


def _xml(d) -> bytes:
    b = io.BytesIO()
    d.save(b)
    with zipfile.ZipFile(io.BytesIO(b.getvalue())) as z:
        return z.read("word/document.xml")


def _encher(d):
    d.add_heading("Título", 1)
    for k in range(60):
        d.add_paragraph(f"parágrafo {k}", style="List Bullet" if k % 7 == 0 else None)
        if k % 9 == 0:
            t = d.add_table(rows=2, cols=2)
            t.cell(1, 1).text = str(k)
            t.cell(0, 0).add_paragraph("dentro da célula")           # célula: o caminho do python-docx
    d.add_page_break()


def test_mesmo_xml_que_o_python_docx():
    a, b = docx.Document(), docx.Document()
    DR.largura_rapida(b)
    DR.corpo_rapido(b)
    _encher(a)
    _encher(b)
    assert _xml(a) == _xml(b)
    assert b.element.body[-1].tag.endswith("}sectPr")


def test_sem_sectpr_no_fim_faz_como_o_python_docx():
    a, b = docx.Document(), docx.Document()
    DR.corpo_rapido(b)
    for d in (a, b):
        corpo = d.element.body
        corpo.remove(corpo.sectPr)
        d.add_paragraph("sem seção")
        d.add_paragraph("outro")
    assert _xml(a) == _xml(b)


def test_memoria_usa_e_nao_fica_mais_lenta_com_o_tamanho():
    d = _Doc("Memória", "MC-1")
    for k in range(6000):
        d.par(f"linha {k}")
    t = time.perf_counter()
    for k in range(2000):
        d.par(f"mais {k}")
    assert time.perf_counter() - t < 1.0      # antes: busca linear nos filhos a cada parágrafo (20 mil: 0,90 → 0,19 s)
    assert d.d.element.body[-1].tag.endswith("}sectPr")
