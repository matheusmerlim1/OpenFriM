"""Cópia profunda mais rápida que copy.deepcopy para o estado do modelo (Ctrl+Z, 18/dez): dicts, listas, tuplas,
arrays numpy e valores simples com laço próprio; qualquer outro objeto vai para copy.deepcopy com o MESMO memo.

Mesmo resultado do copy.deepcopy (testes/test_tempo_desfazer.py compara): objetos repetidos na estrutura continuam
o mesmo objeto na cópia (memo por id, como o deepcopy); tupla só de valores imutáveis é a própria tupla; array
numpy sai com copy(order="K") (o __deepcopy__ do numpy) — array de objetos vai para o deepcopy."""
from __future__ import annotations

import copy

import numpy as np

_ATOMOS = frozenset({int, float, str, bool, type(None), bytes, complex})


def copia(x):
    """= copy.deepcopy(x), mais rápido para dados do modelo."""
    memo: dict = {}
    return _copia(x, memo)


def _copia(x, memo: dict, _AT=_ATOMOS, _nd=np.ndarray):
    """Os originais ficam vivos pela própria estrutura durante a cópia (o id não se repete): sem o _keep_alive do
    deepcopy nos casos tratados aqui; o deepcopy do caso geral guarda os dele no mesmo memo."""
    t = type(x)
    if t in _AT:
        return x
    i = id(x)
    y = memo.get(i, memo)
    if y is not memo:
        return y
    if t is dict:
        y = memo[i] = {}
        for k, v in x.items():
            y[k if type(k) in _AT else _copia(k, memo)] = v if type(v) in _AT else _copia(v, memo)
        return y
    if t is list:
        y = memo[i] = []
        ap = y.append
        for v in x:
            tv = type(v)
            ap(v if tv in _AT else _tupla(v, memo) if tv is tuple else _copia(v, memo))
        return y
    if t is tuple:
        return _tupla(x, memo)
    if t is _nd and x.dtype.kind != "O":
        y = memo[i] = x.copy(order="K")
        return y
    if _simples(t):                              # objeto comum (dataclass Padrao, CargaBarra…): o _reconstruct do
        y = memo[i] = t.__new__(t)               # deepcopy — objeto novo, memo, e o __dict__ copiado por cima
        st = x.__dict__
        if st:
            y.__dict__.update(_copia(st, memo))
        return y
    return copy.deepcopy(x, memo)


def _tupla(x: tuple, memo: dict, _AT=_ATOMOS, _nd=np.ndarray):
    """Tupla (ex. (junta, array(6)) das cargas nodais: 100 mil no modelo grande): a própria, se nada mudou na
    cópia dos itens; senão uma nova, no memo. Array numérico copiado aqui mesmo (sem outra chamada)."""
    i = id(x)
    y = memo.get(i, memo)
    if y is not memo:
        return y
    ys, novo = [], False
    for a in x:
        ta = type(a)
        if ta in _AT:
            ys.append(a)
            continue
        if ta is _nd and a.dtype.kind != "O":
            ia = id(a)
            c = memo.get(ia, memo)
            if c is memo:
                c = memo[ia] = a.copy(order="K")
        else:
            c = _copia(a, memo)
        ys.append(c)
        novo = novo or c is not a
    y = memo.get(i, memo)                        # (como o deepcopy: a tupla pode ter entrado no memo pelos filhos)
    if y is not memo:
        return y
    if not novo:
        return x
    y = memo[i] = tuple(ys)
    return y


_SIMPLES: dict = {}


def _simples(t) -> bool:
    """Classe sem cópia/serialização própria e sem __slots__ (o deepcopy só recria e copia o __dict__)?"""
    r = _SIMPLES.get(t)
    if r is None:
        import copyreg
        r = _SIMPLES[t] = (getattr(t, "__deepcopy__", None) is None and t.__reduce_ex__ is object.__reduce_ex__
                           and t.__reduce__ is object.__reduce__ and t not in copyreg.dispatch_table
                           and getattr(t, "__getstate__", object.__getstate__) is object.__getstate__
                           and getattr(t, "__setstate__", None) is None and t.__new__ is object.__new__
                           and not any("__slots__" in vars(c) for c in t.__mro__[:-1])
                           and "__dict__" in dir(t) and isinstance(t, type) and type(t) is type)
    return r
