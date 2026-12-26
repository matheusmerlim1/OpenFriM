"""XML do SMath indentado como o SMath grava (rodada 38 de tempo).

Antes: minidom.parseString + toprettyxml (o DOM inteiro em objetos Python): ~0,4 s no relatório do andaime (43 MB,
800 figuras). Agora o expat (o mesmo analisador do minidom, em C) monta uma árvore leve (listas) e ela é escrita com
as MESMAS regras do Element.writexml do minidom: atributos na ordem (as declarações xmlns primeiro, como o construtor
com namespaces do minidom), filho único de texto na mesma linha, demais filhos um por linha com 2 espaços a mais,
elemento vazio "<x/>", escape & < " > em textos e atributos. Comentário, CDATA, instrução de processamento ou DOCTYPE
dentro do documento → o minidom, como antes (o resultado tem de ser o mesmo; testes/test_tempo_smath_indentar.py)."""
from __future__ import annotations

import re


class _Outro(Exception):
    """Construção que a árvore leve não cobre: fica com o minidom."""


_ESPECIAL = re.compile(r'[&<>"]')


def _esc(s: str) -> str:
    """O escape do minidom (_write_data); texto sem nenhum dos 4 (as figuras em base64): uma varredura só."""
    if _ESPECIAL.search(s) is None:
        return s
    return s.replace("&", "&amp;").replace("<", "&lt;").replace("\"", "&quot;").replace(">", "&gt;")


def _arvore(dados: bytes) -> list:
    """[nome, [atributos em ordem…], [filhos: listas ou str]] do elemento raiz."""
    from xml.parsers import expat
    p = expat.ParserCreate()
    p.buffer_text = True
    p.ordered_attributes = True
    topo: list = [None, [], []]
    pilha = [topo]

    def ini(nome, at):
        if any(at[i] == "xmlns" or at[i].startswith("xmlns:") for i in range(0, len(at), 2)):
            ns = [x for i in range(0, len(at), 2) if at[i] == "xmlns" or at[i].startswith("xmlns:")
                  for x in at[i:i + 2]]
            at = ns + [x for i in range(0, len(at), 2) if not (at[i] == "xmlns" or at[i].startswith("xmlns:"))
                       for x in at[i:i + 2]]
        no = [nome, at, []]
        pilha[-1][2].append(no)
        pilha.append(no)

    def fim(_nome):
        pilha.pop()

    def texto(s):
        if len(pilha) == 1:                       # fora da raiz: não entra no corpo
            return
        f = pilha[-1][2]
        if f and isinstance(f[-1], str):
            f[-1] += s
        else:
            f.append(s)

    def outro(*_a):
        if len(pilha) > 1:
            raise _Outro

    def doctype(*_a):
        raise _Outro
    p.StartElementHandler, p.EndElementHandler, p.CharacterDataHandler = ini, fim, texto
    p.CommentHandler = p.ProcessingInstructionHandler = p.StartCdataSectionHandler = outro
    p.StartDoctypeDeclHandler = doctype
    p.Parse(dados, True)
    raizes = [x for x in topo[2] if isinstance(x, list)]
    if len(raizes) != 1:
        raise _Outro
    return raizes[0]


def _escrever(no: list, ind: str, out: list) -> None:
    nome, at, filhos = no
    s = ind + "<" + nome + "".join(f' {at[i]}="{_esc(at[i + 1])}"' for i in range(0, len(at), 2))
    if not filhos:
        out.append(s + " />\n")                    # o "/>" → " />" do SMath (fora daqui, sempre em "<x…/>")
    elif len(filhos) == 1 and isinstance(filhos[0], str):
        out.append(s + ">" + _esc(filhos[0]) + "</" + nome + ">\n")
    else:
        out.append(s + ">\n")
        mais = ind + "  "
        for f in filhos:
            if isinstance(f, str):
                out.append(_esc(mais + f + "\n"))
            else:
                _escrever(f, mais, out)
        out.append(ind + "</" + nome + ">\n")


def bonito(dados: bytes) -> str:
    """O que minidom.parseString(dados).documentElement.toprettyxml(indent="  ") daria, com "/>" → " />" (no texto
    e nos atributos o ">" sai escapado: "/>" só fecha elemento vazio)."""
    out: list = []
    try:
        _escrever(_arvore(dados), "", out)
    except (_Outro, RecursionError):
        from xml.dom import minidom
        corpo = minidom.parseString(dados).documentElement.toprettyxml(indent="  ")
        return corpo.replace("/>", " />").replace("  />", " />")
    return "".join(out)
