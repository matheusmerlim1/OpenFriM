"""Barras rotuladas na figura da razão da memória (20/dez): número e razão só das barras acima do limite (padrão
0,80); se nenhuma passa, as 5 maiores. A tabela da memória traz exatamente estas barras (uma linha por rótulo)."""
from __future__ import annotations

LIMITE_PADRAO = 0.80
N_SEM_CRITICAS = 5


def rotuladas(aisc: dict, limite: float = LIMITE_PADRAO, n: int = N_SEM_CRITICAS) -> list[tuple]:
    """[(barra, razão)] em ordem decrescente de razão."""
    todas = sorted(((f, float(r["razao"])) for f, r in (aisc or {}).items()), key=lambda x: -x[1])
    acima = [x for x in todas if x[1] > limite]
    return acima or todas[:n]
