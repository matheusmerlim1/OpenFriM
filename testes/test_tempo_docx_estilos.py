"""Rodada 28 de tempo — estilos da memória (títulos, legendas "Figura n"/"Tabela n", listas e "Table Grid") pelo
style_id guardado no documento (memoria_calculo.documento._Doc.estilo_id): o python-docx procurava o estilo pelo nome
(XPath em todos os estilos, ~1 ms) a cada parágrafo/tabela — 0,28 s numa memória do galpão, bem mais no passo a
passo de cada elemento. O XML do documento é o mesmo, byte a byte."""
import io
import zipfile

import pytest

pytest.importorskip("docx")

from nucleo.memoria_calculo import documento as DOC  # noqa: E402


def _escrever(d):
    for n in range(4):
        d.titulo(f"Título {n}", n)
    d.item("um item")
    d.par("texto", negrito=True)
    d.legenda("Figura", "uma figura")
    d.tabela("Curta", ["A", "B"], [[1, 2], [3, 4]], dividir=False)
    d.tabela("Longa", ["Barra", "Razão"], [[k, k / 7] for k in range(80)])
    d.legenda("Tabela", "outra", junto=True)


def _xml(d) -> bytes:
    b = io.BytesIO()
    d.d.save(b)
    with zipfile.ZipFile(io.BytesIO(b.getvalue())) as z:
        return z.read("word/document.xml")


def _antigo(monkeypatch):
    """Os caminhos de antes: add_heading, add_paragraph(style=), p.style = styles[...], t.style = nome."""
    monkeypatch.setattr(DOC._Doc, "_par_estilo", lambda self, texto, nome: self.d.add_paragraph(texto, style=nome))
    monkeypatch.setattr(DOC._Doc, "_tabela_grade", lambda self, t: setattr(t, "style", "Table Grid"))
    monkeypatch.setattr(DOC._Doc, "titulo", lambda self, texto, nivel=1: self.d.add_heading(texto, nivel))
    monkeypatch.setattr(DOC._Doc, "estilo_id", lambda self, nome, tipo: self.d.part.get_style_id(
        self.d.styles[nome], tipo))


def test_mesmo_xml_e_uma_busca_por_estilo(monkeypatch):
    novo = DOC._Doc("Memória", "MC-1")
    from docx.parts.document import DocumentPart
    n = []
    orig = DocumentPart.get_style_id
    monkeypatch.setattr(DocumentPart, "get_style_id", lambda self, *a: (n.append(a[0]), orig(self, *a))[1])
    _escrever(novo)
    n = [x for x in n if x is not None]                    # add_table(style=None) do python-docx: sem busca
    assert len(n) == len(set(n)) and {"Caption", "Table Grid", "Heading 1"} <= set(n)
    monkeypatch.undo()
    _antigo(monkeypatch)
    velho = DOC._Doc("Memória", "MC-1")
    _escrever(velho)
    assert _xml(novo) == _xml(velho)


def test_estilo_que_nao_existe_da_keyerror_sempre():
    from docx.enum.style import WD_STYLE_TYPE
    d = DOC._Doc("Memória", "MC-1")
    for _ in range(2):
        with pytest.raises(KeyError):
            d.estilo_id("Não existe r28", WD_STYLE_TYPE.PARAGRAPH)
    with pytest.raises(ValueError):
        d.titulo("nível inválido", 10)
