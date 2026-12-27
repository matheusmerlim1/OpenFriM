"""Rodada 49 de tempo: XPath do python-docx e do python-pptx compilado uma vez por expressão (nucleo/xpath_rapido).
O BaseOxmlElement.xpath dos dois compilava a expressão a cada chamada (~11 700 no Word e ~10 700 no PowerPoint do
relatório do andaime). Com o compilado: os mesmos resultados, o mesmo .docx e o mesmo .pptx, e mais rápido."""
from __future__ import annotations

import io
import threading
import zipfile

import pytest

from nucleo import xpath_rapido as XR
from testes.cronometro import mais_rapida


@pytest.fixture(autouse=True)
def _sem_rapido():
    """Cada teste começa e termina com o xpath original (a suíte não depende da ordem)."""
    XR.desinstalar()
    yield
    XR.desinstalar()


def _docx() -> dict:
    import docx
    from docx.shared import Cm
    d = docx.Document()
    d.add_heading("Título", 1)
    p = d.add_paragraph("texto ")
    p.add_run("negrito").bold = True
    t = d.add_table(rows=3, cols=3)
    for i in range(3):
        for j in range(2):
            t.cell(i, j).text = f"{i}{j}"
    c = t.cell(0, 2).merge(t.cell(2, 2))
    c.width = Cm(2.8)
    c.paragraphs[0].add_run("escala")
    t.cell(1, 0).merge(t.cell(1, 1))
    r = d.add_paragraph().add_run("a\tb\nc")
    r.text = "trocado"
    buf = io.BytesIO()
    d.save(buf)
    z = zipfile.ZipFile(buf)
    return {n: z.read(n) for n in z.namelist() if n != "docProps/core.xml"}


def _pptx() -> dict:
    from pptx import Presentation
    from pptx.util import Inches
    ap = Presentation()
    s = ap.slides.add_slide(ap.slide_layouts[1])
    s.shapes.title.text = "Título"
    s.placeholders[1].text = "um\ndois"
    caixa = s.shapes.add_textbox(Inches(1), Inches(1), Inches(2), Inches(1))
    caixa.text_frame.text = "caixa"
    caixa.text_frame.add_paragraph().text = "outra"
    t = s.shapes.add_table(2, 2, Inches(1), Inches(3), Inches(4), Inches(1)).table
    t.cell(0, 0).text = "x"
    t.cell(0, 0).merge(t.cell(0, 1))
    buf = io.BytesIO()
    ap.save(buf)
    z = zipfile.ZipFile(buf)
    return {n: z.read(n) for n in z.namelist() if n != "docProps/core.xml"}


def test_mesmos_documentos():
    antes = (_docx(), _pptx())
    XR.instalar()
    XR.instalar()                                          # idempotente
    assert (_docx(), _pptx()) == antes


def test_mesmos_resultados_das_expressoes():
    from docx.oxml.parser import parse_xml
    from docx.oxml.ns import nsdecls
    el = parse_xml(f'<w:r {nsdecls("w")}><w:rPr/><w:t>a</w:t><w:tab/><w:t>b</w:t></w:r>')
    exprs = ["./*[not(self::w:rPr)]", "./w:t", "string(./w:t)", "count(./*)", "./w:t/text()", "./w:t[2]"]
    antes = [el.xpath(e) for e in exprs]
    XR.instalar()
    depois = [el.xpath(e) for e in exprs]
    assert [list(x) if isinstance(x, list) else x for x in depois] == \
        [list(x) if isinstance(x, list) else x for x in antes]
    assert all(type(a) is type(b) for a, b in zip(antes, depois))


def test_outra_linha_compila_o_seu():
    from docx.oxml.parser import OxmlElement
    XR.instalar()
    r = OxmlElement("w:r")
    r.xpath("./*")
    res = []
    th = threading.Thread(target=lambda: res.append(r.xpath("./*")))
    th.start()
    th.join()
    assert res == [[]]


def test_mais_rapido():
    from docx.oxml.parser import OxmlElement
    r = OxmlElement("w:r")
    expr = "./*[not(self::w:rPr)]"
    orig = type(r).xpath

    def lenta():
        for _ in range(300):
            orig(r, expr)
    XR.instalar()

    def rapida():
        for _ in range(300):
            r.xpath(expr)
    mais_rapida(rapida, lenta, fator=0.6)


def test_word_e_powerpoint_do_relatorio_instalam():
    from docx.oxml.xmlchemy import BaseOxmlElement as BD
    from pptx import Presentation
    from pptx.oxml.xmlchemy import BaseOxmlElement as BP
    from nucleo.memoria_calculo.documento import _Doc
    from nucleo.pptx_rapido import acelerar
    _Doc("x", "1")
    assert getattr(BD.__dict__["xpath"], "_ofm_rapido", False)
    XR.desinstalar()
    acelerar(Presentation())
    assert getattr(BP.__dict__["xpath"], "_ofm_rapido", False)


def test_qn_guardado_igual():
    from docx.oxml import xmlchemy as dx
    from docx.oxml.ns import qn as qn_docx
    from pptx.oxml import xmlchemy as px
    from pptx.oxml.ns import qn as qn_pptx
    XR.instalar()
    assert dx.qn is not qn_docx and px.qn is not qn_pptx
    for t in ("w:rPr", "w:p", "r:id", "w:rPr"):
        assert dx.qn(t) == qn_docx(t)
    assert px.qn("a:t") == qn_pptx("a:t")
    with pytest.raises(ValueError):
        dx.qn("semprefixo")
    XR.desinstalar()
    assert dx.qn is qn_docx and px.qn is qn_pptx


def test_primeiro_filho_igual_ao_original():
    """Mesmo elemento do original, inclusive com filhos fora da ordem do esquema, repetidos e comentários."""
    from lxml import etree
    from docx.oxml.ns import nsdecls
    from docx.oxml.parser import parse_xml
    xml = (f'<w:pPr {nsdecls("w")}><w:jc/><!-- c --><w:keepNext/><w:spacing/><w:jc/><w:ind/>'
           '<w:keepLines/><w:rPr/></w:pPr>')
    casos = [("w:keepLines", "w:ind", "w:jc"), ("w:jc", "w:keepNext"), ("w:numPr",), ("w:rPr", "w:spacing"),
             ("w:spacing", "w:spacing", "w:jc"), ()]
    el = parse_xml(xml)
    antes = [el.first_child_found_in(*c) for c in casos]
    XR.instalar()
    depois = [el.first_child_found_in(*c) for c in casos]
    assert [a is b for a, b in zip(antes, depois)] == [True] * len(casos)
    assert depois[2] is None and depois[-1] is None
    assert isinstance(el[1], etree._Comment)


def test_primeiro_filho_mais_rapido():
    from docx.oxml.parser import OxmlElement
    r = OxmlElement("w:rPr")
    suc = tuple(f"w:x{k}" for k in range(30))
    orig = type(r).first_child_found_in

    def lenta():
        for _ in range(300):
            orig(r, *suc)
    XR.instalar()

    def rapida():
        for _ in range(300):
            r.first_child_found_in(*suc)
    mais_rapida(rapida, lenta, fator=0.6)
