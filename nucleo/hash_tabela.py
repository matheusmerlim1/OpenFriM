"""Hash de conteúdo por colunas para os dicionários grandes do ModeloSAP (r31) — a assinatura estrutural
(nucleo.sap.mastan_cargas.assinatura_estrutural) passava item a item pelo hash_estavel (um f-string e um update
por número: ~0,07 s em 13 mil barras, mais nos modelos com muitos campos). Aqui um dicionário com muitos itens vira
colunas: chaves, e para valores do mesmo formato (vetores numpy de mesmo tipo e forma, dicts com as mesmas chaves,
números, textos, tuplas de valores simples) os bytes de um array numpy ou um único repr da lista.

Mesma sensibilidade do hash_estavel: o tipo entra (1, 1.0 e True diferentes), floats pelos bytes (repr do float é
exato), textos pelo repr; o que não cabe numa coluna simples vai ao hash_estavel (_alimentar), item a item como
antes. O hash é outro que o do hash_estavel (só é comparado com ele mesmo, na sessão) e é estável entre execuções."""
from __future__ import annotations

import hashlib

import numpy as np

from .hash_estavel import NaoHashavel, _alimentar

MINIMO = 64                     # dicionários menores vão direto ao hash_estavel (o ganho é nos grandes)
_SIMPLES = frozenset((int, float, str, bool, type(None)))


def _repr_ok(xs: list, tipos: set) -> bool:
    """repr(xs) representa o conteúdo sem ambiguidade: só valores simples ou tuplas/listas de valores simples."""
    if tipos <= _SIMPLES:
        return True
    if tipos <= {tuple, list}:
        return {type(z) for x in xs for z in x} <= _SIMPLES
    return False


def _coluna(h, xs: list) -> None:
    """Uma coluna (lista de valores, um por item do dicionário)."""
    up = h.update
    tipos = {type(x) for x in xs}
    up(f"col{len(xs)}:".encode())
    if len(tipos) == 1:
        t = next(iter(tipos))
        if t is float or t is bool:
            up(b"f;" if t is float else b"b;")
            up(np.array(xs, float if t is float else bool).tobytes())
            return
        if t is int:
            try:
                a = np.array(xs, np.int64)
            except OverflowError:
                a = None
            if a is not None:
                up(b"i;")
                up(a.tobytes())
                return
        if t is np.ndarray:
            a0 = xs[0]
            if a0.dtype != object and all(x.dtype == a0.dtype and x.shape == a0.shape for x in xs):
                a = np.ascontiguousarray(np.stack(xs))
                up(f"nd:{a0.dtype.str}:{a0.shape};".encode())
                up(a.tobytes())
                return
        if t is dict:
            ch = tuple(xs[0])
            if all(tuple(x) == ch for x in xs):
                _tabela_colunas(h, ch, xs)
                return
    if _repr_ok(xs, tipos):
        up(b"r;")
        up(repr(xs).encode("utf-8", "surrogatepass"))
        return
    up(b"a;")
    _alimentar(h, xs, set())


def _tabela_colunas(h, chaves: tuple, xs: list) -> None:
    """Dicts com as mesmas chaves (na mesma ordem): o repr das chaves e uma coluna por chave."""
    h.update(b"dc:")
    _coluna(h, list(chaves))
    for k in chaves:
        _coluna(h, [x[k] for x in xs])


def _valor(h, v) -> None:
    if type(v) is dict and len(v) >= MINIMO:
        h.update(f"tab{len(v)};".encode())
        _coluna(h, list(v))
        _coluna(h, list(v.values()))
    else:
        h.update(b"v;")
        _alimentar(h, v, set())


def hash_campos(campos: dict) -> str:
    """Hash estável de um dict de campos (o de cache_disco.campos_modelo): os valores que são dicionários grandes
    por colunas, os outros pelo hash_estavel. NaoHashavel se algo não tem representação estável."""
    h = hashlib.blake2b(digest_size=20)
    h.update(b"hash_tabela1;")
    for k, v in campos.items():
        h.update(f"k:{k!r};".encode("utf-8", "surrogatepass"))
        _valor(h, v)
    return h.hexdigest()


__all__ = ["NaoHashavel", "hash_campos"]
