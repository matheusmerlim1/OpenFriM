"""Coletor de lixo cíclico parado durante uma leitura grande (18/dez): JSON/arquivos de dezenas de MB viram milhões de
listas e dicts, e o coletor rodava dezenas de vezes no meio da leitura sem achar nada para soltar (catálogo de perfis
do SOLIDWORKS: 0,9 → 0,45 s). O resultado é o mesmo objeto; o coletor volta ao estado de antes no fim."""
from __future__ import annotations

import gc
import threading
from contextlib import contextmanager

_trava = threading.Lock()
_abertas = [0]                # fases sem coletor abertas agora, em qualquer linha (r36: interface.coletor_tela)


@contextmanager
def sem_gc():
    """with sem_gc(): … — gc.disable() no bloco (se estava ligado, religa no fim, mesmo com erro). r36: conta as
    fases abertas (parado()) — o coletor da linha da tela (interface.coletor_tela) não coleta durante elas."""
    ligado = gc.isenabled()
    gc.disable()
    with _trava:
        _abertas[0] += 1
    try:
        yield
    finally:
        with _trava:
            _abertas[0] -= 1
        if ligado:
            gc.enable()


def parado() -> bool:
    """Alguma fase sem coletor (sem_gc) aberta agora, em qualquer linha?"""
    return _abertas[0] > 0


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


def congelar_programa() -> int:
    """gc.freeze() depois de abrir a janela (rodada 7 de tempo, 23/dez): os ~240 mil objetos do programa (módulos,
    funções, classes, widgets da janela) vivem até o fim e eram varridos em toda coleta completa (~0,3 s cada no
    andaime grande, ~1/3 disso eram eles). Congelados, a coleta só olha o que o modelo e os resultados criam. Não
    muda nada no que o programa calcula. Devolve quantos objetos ficaram congelados."""
    gc.freeze()
    return gc.get_freeze_count()
