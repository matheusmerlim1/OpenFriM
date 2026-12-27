"""Comparação de tempo robusta para os testes de tempo (rodada 48, 27/dez).

Um `assert t_nova < t_antiga` com UMA medida de cada falhava sob carga (outros testes, agentes e o antivírus na
mesma máquina): bastava uma pausa do sistema no meio da medida da forma nova. Aqui as duas formas são medidas
INTERCALADAS (lenta, rápida, lenta, rápida…), vale o MÍNIMO de cada uma (o mínimo é o tempo da conta; o resto é
ruído que só soma) e, se a razão não passar, a comparação é refeita do zero algumas vezes antes de falhar. O que o
teste protege continua: se a forma nova não for mais rápida, nenhuma das tentativas passa."""
from __future__ import annotations

import time
from typing import Callable


def minimo(f: Callable[[], object], vezes: int = 1) -> float:
    """Menor tempo (s) de `vezes` chamadas de f."""
    melhor = float("inf")
    for _ in range(vezes):
        t = time.perf_counter()
        f()
        melhor = min(melhor, time.perf_counter() - t)
    return melhor


def comparar(rapida: Callable[[], object], lenta: Callable[[], object], fator: float = 1.0, folga: float = 0.0,
             rodadas: int = 3, tentativas: int = 4) -> tuple[bool, float, float]:
    """(passou, t_rapida, t_lenta): passou = min(rápida) < fator·min(lenta) + folga, com as duas medidas
    intercaladas `rodadas` vezes; refeita até `tentativas` vezes enquanto não passa."""
    tr = tl = float("inf")
    for _ in range(tentativas):
        tr = tl = float("inf")
        for _ in range(rodadas):
            tl = min(tl, minimo(lenta))
            tr = min(tr, minimo(rapida))
        if tr < fator * tl + folga:
            return True, tr, tl
    return False, tr, tl


def mais_rapida(rapida: Callable[[], object], lenta: Callable[[], object], fator: float = 1.0, folga: float = 0.0,
                rodadas: int = 3, tentativas: int = 4) -> tuple[float, float]:
    """assert de comparar(); devolve (t_rapida, t_lenta) para mensagens."""
    ok, tr, tl = comparar(rapida, lenta, fator, folga, rodadas, tentativas)
    assert ok, f"forma nova {tr:.4f} s × antiga {tl:.4f} s (fator {fator}, folga {folga})"
    return tr, tl
