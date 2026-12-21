"""Índices do início da memória (21/dez): sumário, lista de figuras, lista de tabelas (campos do Word, cada um
opcional) e a Lista de símbolos — tabela com todas as variáveis das equações, no lugar da legenda "onde:" repetida
depois de cada equação. Os símbolos só são conhecidos no fim: a lista é marcada no início e preenchida no fim."""
from __future__ import annotations

CAMPOS = (("sumario", "SUMÁRIO", 'TOC \\o "1-3" \\h \\z \\u'),
          ("lista_figuras", "LISTA DE FIGURAS", 'TOC \\h \\z \\c "Figura"'),
          ("lista_tabelas", "LISTA DE TABELAS", 'TOC \\h \\z \\c "Tabela"'))


def escrever(doc, on, simbolos: bool = False):
    """Escreve os índices escolhidos (on(chave)) e, com simbolos, o título da Lista de símbolos e a âncora; liga a
    coleta dos símbolos no documento. Devolve a âncora (ou None)."""
    feitos = 0
    for k, tit, cod in CAMPOS:
        if on(k):
            doc.par(tit, negrito=True)
            doc.campo(doc.d.add_paragraph(), cod,
                      "(o Word monta esta lista ao abrir — se não aparecer, clique e tecle F9)")
            feitos += 1
    ancora = None
    if simbolos:
        doc.par("LISTA DE SÍMBOLOS", negrito=True)
        ancora = doc.d.add_paragraph()
        doc.lista_simbolos = {}
        feitos += 1
    if feitos:
        doc.quebra()
    return ancora


def mover(doc, ancora, n0: int):
    """Move os elementos criados a partir da posição n0 do corpo para logo depois da âncora e tira a âncora."""
    corpo = doc.d.element.body
    novos = [e for e in list(corpo)[n0:] if not e.tag.endswith("sectPr")]
    alvo = ancora._p
    for e in novos:
        alvo.addnext(e)
        alvo = e
    ancora._p.getparent().remove(ancora._p)


def posicao(doc) -> int:
    """Posição em que o próximo elemento do corpo entra (antes do sectPr)."""
    corpo = doc.d.element.body
    return len(corpo) - (1 if len(corpo) and corpo[-1].tag.endswith("sectPr") else 0)


def preencher_simbolos(doc, ancora):
    """Tabela com todos os símbolos juntados das equações (ordem alfabética), no lugar da âncora."""
    if ancora is None:
        return
    lista = doc.lista_simbolos or {}
    doc.lista_simbolos = None
    n0 = posicao(doc)
    if lista:
        lin = [[s, d] for s, d in sorted(lista.items(), key=lambda kv: (kv[0].lower(), kv[0]))]
        maximo, doc.max_linhas = doc.max_linhas, 0          # a lista sai sempre inteira
        doc.tabela("Lista de símbolos (significado e unidade)", ["Símbolo", "Significado (unidade)"], lin)
        doc.max_linhas = maximo
    else:
        doc.par("(nenhuma equação com símbolos nesta memória)", italico=True)
    mover(doc, ancora, n0)
