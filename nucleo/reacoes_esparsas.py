"""Reações guardadas só nos nós que têm reação (tempo r44).

Resultados.reacoes é (n_nos, 6), mas só apoios, molas e vínculos têm valor: no galpão sintético galpao(20, 20)
(14 058 nós da malha, 70 combinações) 40 linhas de 14 058 — 47 MB de zeros nas rodadas. Ao guardar a Rodada
(projeto.Rodada.__post_init__), compactar() troca o array cheio por (forma, tipo, linhas, valores) das linhas que não
são todas +0,0 (o -0,0 e o NaN ficam como estão: o repr não muda); ler Resultados.reacoes devolve o array cheio de
novo (expandir), o mesmo objeto enquanto alguém o segura (weakref), só de leitura — ninguém altera as reações de uma
rodada já guardada (atrito e OpenSees alteram antes). Atribuir um array volta a guardá-lo cheio, como antes.
"""
from __future__ import annotations

import weakref

import numpy as np

CHAVE = "reacoes_dados"            # no __dict__ do Resultados: array cheio, tupla compacta ou None (entra no hash)
_REF = "_reacoes_ref"              # weakref do último array expandido ("_": fora do hash e do pickle)


def compactar(a):
    """(forma, tipo, linhas, valores) se a é 2-D de float e no máximo 1/4 das linhas tem algo ≠ +0,0; senão, a."""
    if type(a) is not np.ndarray or a.ndim != 2 or a.dtype.kind != "f" or len(a) < 8:
        return a
    tem = ((a != 0) | np.signbit(a)).any(axis=1)          # NaN ≠ 0; -0,0 pelo sinal
    n = int(np.count_nonzero(tem))
    if 4 * n > len(a):
        return a
    linhas = np.flatnonzero(tem).astype(np.int32 if len(a) < 2 ** 31 else np.int64)
    return (a.shape, a.dtype.str, linhas, np.ascontiguousarray(a[linhas]))


def expandir(dados):
    """O array cheio (novo, só de leitura) da tupla de compactar."""
    forma, tipo, linhas, valores = dados
    a = np.zeros(forma, np.dtype(tipo))
    a[linhas] = valores
    a.flags.writeable = False
    return a


def ler(res):
    """Resultados.reacoes."""
    d = res.__dict__
    v = d.get(CHAVE, d.get("reacoes"))                   # "reacoes": Resultados gravado antes (pickle antigo)
    if type(v) is not tuple:
        return v
    ref = d.get(_REF)
    a = ref() if ref is not None else None
    if a is None:
        a = expandir(v)
        d[_REF] = weakref.ref(a)
    return a


def gravar(res, valor) -> None:
    """Resultados.reacoes = valor: guardado como veio (cheio)."""
    d = res.__dict__
    d[CHAVE] = valor
    d.pop(_REF, None)
    d.pop("reacoes", None)


def guardar(res) -> None:
    """Compacta as reações de um Resultados que vai ser guardado numa Rodada."""
    d = res.__dict__
    v = d.get(CHAVE)
    if type(v) is np.ndarray:
        c = compactar(v)
        if c is not v:
            d[CHAVE] = c
            d.pop(_REF, None)


def estado(res) -> dict:
    """__getstate__ do Resultados: sem a weakref (não vai para pickle/cópia)."""
    d = res.__dict__
    return {k: v for k, v in d.items() if k != _REF} if _REF in d else d


PROPRIEDADE = property(ler, gravar)               # Resultados.reacoes: (n_nos, 6) globais
