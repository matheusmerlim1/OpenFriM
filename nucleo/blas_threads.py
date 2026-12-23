"""Threads do OpenBLAS no máximo 8 (rodada 16 de tempo e memória, 23/dez) — chamar ANTES do 1º import do numpy.

O numpy e o scipy trazem cada um o seu OpenBLAS, e cada um reserva (commit) ~32 MB por thread ao carregar: numa
máquina de 20 núcleos são ~1,3 GB de memória comprometida sem uso (o working set não sobe), que contam no teto de
memória do processo (Job Object, regra de 1/6 da RAM) — a memória de cálculo de um modelo real não cabia em 1,4 GB.
Com 8 threads: andaime de 834, 2 410 e 5 400 barras com as tabelas de resultados (deslocamentos, reações, esforços,
verificação pela norma) e o document.xml da memória iguais bit a bit aos de 20 threads, no mesmo tempo, e ~0,8 GB a
menos de pico de memória comprometida. Com menos de 8 os números mudam no último algarismo (a divisão do trabalho
entre as threads muda a ordem das somas): máquina de até 8 núcleos fica como estava (o padrão do OpenBLAS é o nº de
núcleos). O valor posto pelo usuário (variável de ambiente) vale. Só biblioteca padrão: roda antes do numpy."""
from __future__ import annotations

import os

TETO = 8
VARIAVEL = "OPENBLAS_NUM_THREADS"
_posto: list = []                  # o valor que limitar() pôs (os programas filhos não o herdam)


def limitar(nucleos: int | None = None, ambiente=None) -> str | None:
    """Põe OPENBLAS_NUM_THREADS = min(núcleos, TETO) se não estiver no ambiente; devolve o valor posto (None se já
    havia um ou se não muda nada — até TETO núcleos o OpenBLAS já usa todos)."""
    amb = os.environ if ambiente is None else ambiente
    if amb.get(VARIAVEL):
        return None
    n = nucleos if nucleos is not None else (os.cpu_count() or 1)
    if n <= TETO:
        return None
    amb[VARIAVEL] = str(TETO)
    if ambiente is None:
        _posto[:] = [amb[VARIAVEL]]
    return amb[VARIAVEL]


def ambiente_filho() -> dict | None:
    """Ambiente de um programa externo (Code_Aster): o de antes, sem o limite posto aqui — as contas dele ficam como
    eram. None (herda tudo) se limitar() não mudou nada."""
    if not _posto or os.environ.get(VARIAVEL) != _posto[0]:
        return None
    return {k: v for k, v in os.environ.items() if k != VARIAVEL}
