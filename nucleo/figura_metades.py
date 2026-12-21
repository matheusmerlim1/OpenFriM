"""Identificação dos elementos em duas figuras (21/dez, pedido do usuário): o modelo inteiro em cada uma, uma com os
números PARES (nós e barras) e a outra com os ÍMPARES — metade dos números em cada, sem um número cair em cima do
outro."""
from __future__ import annotations

import numpy as np


def metades(m) -> list[dict]:
    """[{"paridade": 0, "k": 1}, {"paridade": 1, "k": 2}] (pares, ímpares); [] com menos de 2 nós."""
    if len(getattr(m, "juntas", {})) < 2:
        return []
    return [{"paridade": 0, "k": 1, "n": 2, "camera": "iso"}, {"paridade": 1, "k": 2, "n": 2, "camera": "iso"}]


def na_metade(ids, parte: dict | None) -> np.ndarray:
    """Máscara dos números (nós ou barras) que entram na figura (None = todos)."""
    ids = list(ids)
    if parte is None:
        return np.ones(len(ids), bool)
    return np.array([_par(x) == parte["paridade"] for x in ids], bool)


def _par(x) -> int:
    try:
        return int(x) % 2
    except (TypeError, ValueError):
        return sum(map(ord, str(x))) % 2


def texto_metade(parte: dict) -> str:
    """'números pares' / 'números ímpares' — legenda da figura."""
    return "números pares" if parte["paridade"] == 0 else "números ímpares"
