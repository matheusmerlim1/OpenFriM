"""JSON grande lido entrada a entrada (rodada 8 de tempo, 18/dez).

O catálogo de perfis do SOLIDWORKS (~25 MB) é lido numa thread enquanto a janela abre (edicao.secoes.precarregar).
`json.loads` faz a leitura inteira numa só chamada em C, que segura o GIL por ~0,9 s: nesse tempo a janela não
respondia (todo evento com código Python — filtros de evento, pintura da vista — esperava) e a 1ª pintura da janela
atrasava ~0,75 s. Aqui o objeto do topo é lido uma entrada por vez com o mesmo decodificador do `json`: entre uma
entrada e outra a thread da tela pega o GIL. O resultado é o mesmo dicionário (mesmas chaves, ordem e valores); texto
que não for um objeto JSON simples cai no `json.loads` (mesmo resultado e mesmo erro de antes).
"""
from __future__ import annotations

import json
from json.decoder import WHITESPACE

_DEC = json.JSONDecoder()


class _Outro(Exception):
    """O texto não é um objeto JSON que este leitor cobre: quem decide é o json.loads."""


def _objeto(s: str, pos: dict | None = None, ajustar=None) -> dict:
    """Objeto JSON do topo, entrada a entrada (levanta _Outro se não der). pos: {chave: (início, fim)} do texto
    do valor de cada entrada (a última, se a chave se repete — como no dicionário). ajustar(chave, valor) → valor
    guardado, logo depois de cada entrada lida (r47: o que se descarta sai antes da entrada seguinte)."""
    ws = WHITESPACE.match
    scan = _DEC.scan_once
    i = ws(s, 0).end()
    if s[i:i + 1] != "{":
        raise _Outro
    i = ws(s, i + 1).end()
    out: dict = {}
    if s[i:i + 1] == "}":
        i += 1
    else:
        while True:
            if s[i:i + 1] != '"':
                raise _Outro
            try:
                k, i = scan(s, i)
                i = ws(s, i).end()
                if s[i:i + 1] != ":":
                    raise _Outro
                ini = ws(s, i + 1).end()
                v, i = scan(s, ini)
            except (StopIteration, ValueError) as ex:
                raise _Outro from ex
            out[k] = v if ajustar is None else ajustar(k, v)
            if pos is not None:
                pos[k] = (ini, i)
            i = ws(s, i).end()
            c = s[i:i + 1]
            i += 1
            if c == "}":
                break
            if c != ",":
                raise _Outro
            i = ws(s, i).end()
    if ws(s, i).end() != len(s):
        raise _Outro
    return out


def loads_posicoes(texto: str, ajustar=None) -> tuple:
    """(json.loads(texto), {chave: (início, fim)} de cada valor do objeto do topo) — posições None se o texto não é
    um objeto JSON simples (aí sem `ajustar`: o objeto vem inteiro do json.loads)."""
    pos: dict = {}
    try:
        return _objeto(texto, pos, ajustar), pos
    except _Outro:
        return json.loads(texto), None


def loads(texto: str):
    """= json.loads(texto), soltando o GIL entre as entradas do objeto do topo."""
    try:
        return _objeto(texto)
    except _Outro:
        return json.loads(texto)
