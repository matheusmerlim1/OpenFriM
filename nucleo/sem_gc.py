"""Coletor de lixo cíclico parado durante uma leitura grande (18/dez): JSON/arquivos de dezenas de MB viram milhões de
listas e dicts, e o coletor rodava dezenas de vezes no meio da leitura sem achar nada para soltar (catálogo de perfis
do SOLIDWORKS: 0,9 → 0,45 s). O resultado é o mesmo objeto; o coletor volta ao estado de antes no fim."""
from __future__ import annotations

import gc
from contextlib import contextmanager


@contextmanager
def sem_gc():
    """with sem_gc(): … — gc.disable() no bloco (se estava ligado, religa no fim, mesmo com erro)."""
    ligado = gc.isenabled()
    gc.disable()
    try:
        yield
    finally:
        if ligado:
            gc.enable()


def json_loads(texto: str):
    """json.loads com o coletor parado."""
    import json
    with sem_gc():
        return json.loads(texto)
