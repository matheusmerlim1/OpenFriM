"""Rodada 13 de tempo (23/dez): tabelas da memória (.docx) montadas de uma vez — linhas num texto XML lido de uma vez
(docx_tabela.preencher, que também cria as linhas que faltam), largura do texto guardada por texto
(documento._em) e 'linha não se parte' sem o python-docx por linha (documento._sem_quebra). O document.xml é o
MESMO, byte a byte, do jeito simples de antes (t.cell(i, j).paragraphs[0].add_run, tabela já com todas as linhas)."""
import io
import zipfile
from copy import deepcopy

import pytest

from nucleo import docx_tabela as DT
from nucleo.memoria_calculo import documento as DOC
from nucleo.memoria_calculo import tabela_layout as TL


def _preencher_antigo(t, linhas, tamanho_pt, larg=None, negrito_cabecalho=True):
    """O jeito simples: tabela com todas as linhas (as que faltam = cópias da 1ª, vazia, como as do add_table)."""
    from docx.shared import Cm, Pt
    vazia = deepcopy(t._tbl.tr_lst[0])
    for _ in range(len(linhas) - len(t.rows)):
        t._tbl.append(deepcopy(vazia))
    for i, lin in enumerate(linhas):
        for j, v in enumerate(lin):
            c = t.cell(i, j)
            if larg:
                c.width = Cm(larg[j])
            r = c.paragraphs[0].add_run(str(v))
            r.font.size = Pt(tamanho_pt)
            r.bold = negrito_cabecalho and i == 0


def _sem_quebra_antigo(t, inteira):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    n = len(t.rows)
    for i, row in enumerate(t.rows):
        trPr = row._tr.get_or_add_trPr()
        if trPr.find(qn("w:cantSplit")) is None:
            trPr.append(OxmlElement("w:cantSplit"))
        if i < n - 1 and (inteira or i == 0):
            for c in row.cells:
                for p in c.paragraphs:
                    p.paragraph_format.keep_with_next = True


def _em_antigo(t):
    return sum(0.28 if c in "il.,:;|'!" else 0.67 if (c.isupper() or c.isdigit() or not c.isalpha()) and c != " "
               else 0.3 if c == " " else 0.52 for c in t)


def _memoria():
    d = DOC._Doc("Título", "MC-1")
    lin = [[k, f"C{k % 7}", f"{k * 1.5:.2f}".replace(".", ","), "OK" if k % 3 else "NÃO <&> ok"] for k in range(1, 80)]
    lin[5][1] = " espaço "                                    # não simples: caminho normal do python-docx
    lin[9][2] = "a\tb"
    lin[11][3] = ""
    lin[13] = lin[13][:2]                                     # linha curta: as outras células vazias
    d.tabela("Razões por barra", ["Barra", "Comb.", "Razão", "Situação"], lin, fonte=7)
    d.tabela("Larga", ["Barra", "Comb.", "F1", "F2", "F3", "M1", "M2", "M3 (kN·m) muito longa"],
             [[k, "COMB-ULTIMA-01", 1.0, -2.0, 3.5, "≤ 1,00", "x" * 30, "y"] for k in range(30)], dividir=False)
    d.tabela("Curta", ["Nó", "F3"], [[1, "2,0"], [2, "3,0"]])
    d.tabela("Curta dupla", ["Nó", "F3"], [[k, f"{k},0"] for k in range(20)])
    d.tabela("Com larguras", ["a", "b", "c"], [["1", "2", "3"], ["4", "5"]], larg=[2.0, 3.5, 4.0])
    d.tabela("Vazia", ["a", "b"], [])
    d.par("fim")
    b = io.BytesIO()
    d.d.save(b)
    with zipfile.ZipFile(b) as z:
        return z.read("word/document.xml")


def test_tabelas_da_memoria_mesmo_document_xml(monkeypatch):
    novo = _memoria()
    monkeypatch.setattr(DT, "preencher", _preencher_antigo)
    monkeypatch.setattr(DOC, "_sem_quebra", _sem_quebra_antigo)
    monkeypatch.setattr(TL, "_sem_quebra", _sem_quebra_antigo)
    monkeypatch.setattr(TL, "_em", _em_antigo)                    # larguras_conteudo (tabela_layout)
    antes = _memoria()
    assert novo.count(b"<w:tr>") > 130 and b"&lt;&amp;&gt;" in novo
    assert novo == antes


def test_linha_com_mais_valores_que_colunas():
    import docx
    t = docx.Document().add_table(rows=1, cols=2)
    with pytest.raises(IndexError):
        DT.preencher(t, [["a", "b"], ["1", "2", "3"]], 8)


def test_largura_do_texto_igual_a_conta_de_antes():
    for s in ("", "Barra 12", "COMB-ULTIMA-01", "≤ 1,00 (b7)", "il.,:;|'!", "Ação é"):
        assert TL._em(s) == _em_antigo(s)


def _doc_misto():
    d = DOC._Doc("T", "N")
    d.titulo("Seção", 1)
    d.par("texto corrido")
    d.tabela("t", ["Nó", "F"], [[k, k] for k in range(30)])
    d.legenda("Figura", "fig")
    d.par("")
    d.d.add_paragraph("centrado").alignment = 1
    d.item("item da lista")
    d.par("último")
    return d


def test_ultimos_paragrafos_iguais_aos_do_python_docx():
    d = _doc_misto()
    for n in (1, 2, 3):
        assert [p._p for p in DT.ultimos(d.d, n)] == [p._p for p in d.d.paragraphs[-n:]]
    d.d.add_table(rows=1, cols=1)                             # tabela no fim: o último parágrafo é o de antes
    assert DT.ultimos(d.d)[0]._p is d.d.paragraphs[-1]._p


def test_justificar_igual_ao_de_antes():
    from docx.enum.text import WD_ALIGN_PARAGRAPH as W
    from nucleo.memoria_calculo import blocos as BL
    a, b = _doc_misto(), _doc_misto()
    BL.justificar(a)
    for p in b.d.paragraphs:                                  # o laço de antes
        if p.alignment is None and not p.style.name.startswith(("Heading", "Caption", "Title", "TOC")) and p.text:
            p.alignment = W.JUSTIFY
    assert a.d.element.xml == b.d.element.xml and "both" in a.d.element.xml
