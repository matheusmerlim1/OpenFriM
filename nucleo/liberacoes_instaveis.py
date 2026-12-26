"""Liberações instáveis na barra (erros-22), pela regra do SAP2000 26 (Frame End Releases): a barra fica instável
se as duas pontas liberam P, ou V2, ou V3, ou T; ou M2 nas duas pontas com V3 em alguma; ou M3 nas duas pontas com
V2 em alguma. O SAP2000 não aceita essas liberações (erro ao atribuir ou ler o .$2k).

Antes, no programa, a barra curta (um elemento só na malha) com uma delas parava com "LinAlgError: Singular matrix"
(a condensação da barra não tem inversa) e a longa rodava calada. Agora a barra instável é partida no meio na malha
(nucleo.sap.mastan._cortes): cada metade é estável e o movimento solto vai para o nó do meio — o mecanismo de nó que
nucleo.mecanismos já trata como o SAP2000 trata o nó entre duas barras liberadas (travado se nenhuma carga o empurra;
com carga, a mensagem de estrutura instável). O aviso diz quais barras e por quê."""
from __future__ import annotations

_PARES = (("P", "P"), ("V2", "V2"), ("V3", "V3"), ("T", "T"))


def _base(rel) -> set:
    return {str(r)[:-1] for r in (rel or ())}


def instavel(rel_i, rel_j) -> list[str]:
    """Combinações instáveis das liberações das duas pontas (["T"], ["M3+V2"], …); [] = estável."""
    a, b = _base(rel_i), _base(rel_j)
    out = [g for g, _ in _PARES if g in a and g in b]
    for m, v in (("M2", "V3"), ("M3", "V2")):
        if m in a and m in b and (v in a or v in b) and v not in out:
            out.append(f"{m}+{v}")
    return out


def barras(m) -> dict:
    """{barra: [combinações instáveis]} do modelo (só as barras com liberação nas duas pontas)."""
    out = {}
    for f, b in m.barras.items():
        if b.get("rel_i") and b.get("rel_j"):
            c = instavel(b["rel_i"], b["rel_j"])
            if c:
                out[f] = c
    return out


def aviso(m) -> list[str]:
    """[texto] com as barras de liberação instável (nomes do modelo), ou []."""
    bs = barras(m)
    if not bs:
        return []
    nome = getattr(m, "nome_barra", str)
    itens = [f"{nome(f)} ({', '.join(c)})" for f, c in sorted(bs.items())]
    lista = ", ".join(itens[:8]) + (f", … (+{len(itens) - 8})" if len(itens) > 8 else "")
    return ["Liberação instável nas duas pontas da barra: {} — o SAP2000 não aceita (a barra não tem rigidez nesse "
            "movimento); o programa parte a barra no meio e o nó do meio vira mecanismo. Tire a liberação de uma das "
            "pontas.".format(lista)]
