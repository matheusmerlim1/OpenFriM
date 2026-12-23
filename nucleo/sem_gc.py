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


def sem_gc_em(funcao):
    """Decorador: a função inteira com o coletor parado (rodada 6 de tempo, 23/dez: leitura do .$2k, análise,
    conferência do modelo, carga do modelo na janela e desenho da vista — centenas de milhares de objetos novos que
    continuam vivos; no andaime de 17 mil barras o coletor gastava ~2 s numa abertura + F5 + trocas de vista)."""
    from functools import wraps

    @wraps(funcao)
    def envolta(*a, **kw):
        with sem_gc():
            return funcao(*a, **kw)
    return envolta


def json_loads(texto: str):
    """json.loads com o coletor parado."""
    import json
    with sem_gc():
        return json.loads(texto)
