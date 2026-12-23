"""Preencher tabela grande do Word (python-docx) depressa, com o MESMO XML do jeito simples.

O jeito simples — `t.cell(i, j).paragraphs[0].add_run(texto)`, `run.font.size`, `run.bold` — custava:
- t.cell(i, j) refaz a lista de TODAS as células da tabela a cada chamada: O(n²) — a memória do andaime de 4 391
  barras (tabela de razões com 35 mil células) ficou mais de 10 min sem terminar (18/dez);
- cada run com tamanho e negrito passa por ~10 buscas de XML (inserir na ordem do esquema): ~0,15 ms por célula.

Aqui: as células saem direto do XML de cada linha (<w:tc>, como row.cells numa tabela sem mesclas) e a run de
texto simples (sem tab/quebra/espaço nas pontas) é a run-modelo que o python-docx faz (cabeçalho em negrito / corpo),
só trocando o texto — desde a rodada 13 todas as linhas num texto XML lido de uma vez. Texto que não é simples vai pelo
caminho normal. Resultado: o mesmo XML (testes/test_tempo_fluxo, testes/test_tempo_docx_tabela)."""
from __future__ import annotations


def ultimos(d, n: int = 1) -> list:
    """d.paragraphs[-n:] (parágrafos do corpo do documento) sem montar a lista de todos — o python-docx cria um
    Paragraph por parágrafo do corpo a cada d.paragraphs (rodada 13 de tempo: chamado a cada análise do Apêndice B,
    centenas no andaime de 132 combinações)."""
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph
    wp, out = qn("w:p"), []
    corpo = d.element.body
    for el in reversed(corpo):
        if el.tag == wp:
            out.append(el)
            if len(out) == n:
                break
    return [Paragraph(p, d._body) for p in reversed(out)]


def _simples(s: str) -> bool:
    """Texto que o python-docx grava num único <w:t> sem xml:space (sem tab/quebra, sem espaço nas pontas)."""
    return bool(s) and s == s.strip() and (s.isprintable() or all(ch >= " " for ch in s))   # isprintable: rápido


def _molde(neg: bool, tam) -> tuple[str, str]:
    """(antes, depois) do texto na run que o python-docx grava numa célula (fonte tam, negrito = neg), como texto XML
    sem a declaração do namespace (vale dentro da tabela, que a declara)."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import nsmap
    from docx.text.paragraph import Paragraph
    from lxml import etree
    r = Paragraph(OxmlElement("w:p"), None).add_run(MARCA)
    r.font.size = tam
    r.bold = neg
    x = etree.tostring(r._r, encoding="unicode").replace(f' xmlns:w="{nsmap["w"]}"', "")
    a, b = x.split(MARCA)
    return a, b


MARCA = "@@texto@@"


def preencher(t, linhas, tamanho_pt: float, larg=None, negrito_cabecalho: bool = True) -> None:
    """Escreve `linhas` (a 1ª = cabeçalho, em negrito) na tabela `t` recém-criada (add_table com o nº de linhas e
    colunas, ou só com a 1ª: as que faltam são criadas como as do add_table): uma run por célula, fonte
    `tamanho_pt`, negrito = (linha 0); larg = larguras (cm) por coluna.

    Rodada 13 de tempo (23/dez): as linhas saem de um texto XML só, lido de uma vez (parse_xml), e substituem as
    da tabela — eram ~25 µs por célula de largura (tcPr/tcW pelo python-docx) e cópia da run-modelo (deepcopy); a
    tabela de 17 mil barras do andaime tem ~140 mil células. A run de cada célula é a do python-docx (_molde) com o
    texto escapado como o lxml grava; célula com texto que não é simples recebe a run pelo caminho normal, depois.
    O mesmo XML (testes/test_tempo_fluxo, testes/test_tempo_docx_tabela)."""
    from xml.sax.saxutils import escape

    from docx.oxml.ns import nsdecls, qn
    from docx.oxml.parser import parse_xml
    from docx.shared import Cm, Pt
    from docx.table import _Cell
    tam = Pt(tamanho_pt)
    tbl = t._tbl
    trs = list(tbl.iterchildren(qn("w:tr")))
    if not trs or not linhas:
        return
    n = len(linhas)                                         # linhas além das da tabela: criadas aqui
    tcs0 = list(trs[0].iterchildren(qn("w:tc")))
    orig = [tc.find(qn("w:tcPr")).find(qn("w:tcW")).get(qn("w:w")) for tc in tcs0]   # a do add_table
    larg_w = [str(Cm(x).twips) for x in larg] if larg else orig     # = _Cell.width (ST_TwipsMeasure: int(twips))
    vazia = [f'<w:tc><w:tcPr><w:tcW w:type="dxa" w:w="{w}"/></w:tcPr><w:p/></w:tc>' for w in orig]
    cels = [f'<w:tc><w:tcPr><w:tcW w:type="dxa" w:w="{w}"/></w:tcPr><w:p>' for w in larg_w]
    moldes = {neg: _molde(neg, tam) for neg in {negrito_cabecalho, False}}
    partes, depois = [], []
    for i in range(n):
        neg = negrito_cabecalho and i == 0
        a, b = moldes[neg]
        b += "</w:p></w:tc>"
        partes.append("<w:tr>")
        lin = linhas[i]
        if len(lin) > len(tcs0):
            raise IndexError("linha com mais valores que colunas na tabela")
        for j, v in enumerate(lin):
            s = str(v)
            if _simples(s):
                partes.append(cels[j] + a + escape(s) + b)
            else:
                partes.append(cels[j] + "</w:p></w:tc>")
                depois.append((i, j, s, neg))
        partes.extend(vazia[len(lin):])                     # linha curta: as outras células como estavam
        partes.append("</w:tr>")
    novo = parse_xml(f"<w:tbl {nsdecls('w')}>{''.join(partes)}</w:tbl>")
    for tr in trs[:n]:
        tbl.remove(tr)
    pos = list(tbl).index(trs[n]) if n < len(trs) else len(tbl)
    tbl[pos:pos] = list(novo)
    if depois:
        novos = list(tbl.iterchildren(qn("w:tr")))
        for i, j, s, neg in depois:
            tc = list(novos[i].iterchildren(qn("w:tc")))[j]
            r = _Cell(tc, t).paragraphs[0].add_run(s)
            r.font.size = tam
            r.bold = neg
