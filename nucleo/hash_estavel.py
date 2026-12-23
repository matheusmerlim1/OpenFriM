"""Hash estável do conteúdo (entre execuções) para as chaves do cache em disco (nucleo/cache_disco): números byte
a byte, dicts na ordem, sets ordenados, objetos pelos atributos públicos."""
from __future__ import annotations

import dataclasses
import hashlib
from pathlib import Path

import numpy as np


class NaoHashavel(Exception):
    """Algo no objeto sem representação estável (função, objeto externo): não guarda."""


# ---- hash de conteúdo -------------------------------------------------------------------------------------------
def _alimentar(h, x, pilha: set) -> None:
    if isinstance(x, np.generic):                         # antes de float (np.float64 é float): número puro
        _alimentar(h, x.item(), pilha)
    elif x is None or isinstance(x, (bool, int, float, complex, str, bytes)):
        h.update(f"{type(x).__name__}:{x!r};".encode("utf-8", "surrogatepass"))
    elif isinstance(x, np.ndarray):
        if x.dtype == object:
            _alimentar(h, x.tolist(), pilha)
        else:
            a = np.ascontiguousarray(x)
            h.update(f"nd:{a.dtype.str}:{a.shape};".encode())
            h.update(a.tobytes())
    elif isinstance(x, Path):
        _alimentar(h, str(x), pilha)
    else:
        if id(x) in pilha:
            raise NaoHashavel("referência circular")
        pilha.add(id(x))
        try:
            _composto(h, x, pilha)
        finally:
            pilha.discard(id(x))


_SIMPLES = frozenset((bool, int, float, str, type(None)))   # tipos EXATOS (np.float64 é subclasse de float: fora)


def _itens(h, seq, pilha: set) -> None:
    """_alimentar de cada item, com o caso comum (número, texto, None, vetor numérico) direto aqui: os mesmos bytes
    de _alimentar, sem uma chamada recursiva por item (rodada 7 de tempo: 660 mil chamadas no andaime grande)."""
    up = h.update
    for v in seq:
        t = type(v)
        if t in _SIMPLES:
            up(f"{t.__name__}:{v!r};".encode("utf-8", "surrogatepass"))
        elif t is np.ndarray and v.dtype != object:
            a = np.ascontiguousarray(v)
            up(f"nd:{a.dtype.str}:{a.shape};".encode())
            up(a.tobytes())
        elif t is tuple or t is list or t is dict:     # o mesmo de _alimentar → _composto, sem os isinstance
            if id(v) in pilha:
                raise NaoHashavel("referência circular")
            pilha.add(id(v))
            try:
                if t is dict:
                    up(f"dict{len(v)}{{".encode())
                    _itens(h, (z for kv in v.items() for z in kv), pilha)
                    up(b"}")
                else:
                    up(f"{t.__name__}{len(v)}[".encode())
                    _itens(h, v, pilha)
                    up(b"]")
            finally:
                pilha.discard(id(v))
        else:
            _alimentar(h, v, pilha)


def _composto(h, x, pilha: set) -> None:
    if isinstance(x, dict):
        h.update(f"dict{len(x)}{{".encode())
        _itens(h, (z for kv in x.items() for z in kv), pilha)    # chave, valor, chave, valor… (a mesma ordem)
        h.update(b"}")
    elif isinstance(x, (list, tuple)):
        h.update(f"{type(x).__name__}{len(x)}[".encode())
        _itens(h, x, pilha)
        h.update(b"]")
    elif isinstance(x, (set, frozenset)):                 # ordem de set muda entre execuções: ordena os hashes
        h.update(f"set{len(x)}[".encode() + b"".join(sorted(hash_conteudo(v).encode() for v in x)) + b"]")
    elif dataclasses.is_dataclass(x) or hasattr(x, "__dict__"):
        campos = vars(x) if hasattr(x, "__dict__") else {f.name: getattr(x, f.name) for f in dataclasses.fields(x)}
        if callable(x) and not dataclasses.is_dataclass(x):
            raise NaoHashavel(type(x).__name__)
        h.update(f"obj:{type(x).__module__}.{type(x).__qualname__}".encode())
        _composto(h, {k: v for k, v in campos.items() if not k.startswith("_")}, pilha)   # "_": caches derivados
    else:
        raise NaoHashavel(type(x).__name__)


def hash_conteudo(*partes) -> str:
    """Hash estável (entre execuções) do conteúdo: números byte a byte, dicts na ordem, sets ordenados, objetos
    pelos atributos públicos. NaoHashavel se houver algo sem representação estável."""
    h = hashlib.blake2b(digest_size=20)
    _alimentar(h, partes, set())
    return h.hexdigest()
