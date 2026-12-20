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


def regiao_ampliada(m, barras: list, fracao: float = 0.5, folga: float = 0.15):
    """Caixa (xmin, xmax, ymin, ymax, zmin, zmax) das barras rotuladas, com folga, quando elas ficam juntas numa
    parte do modelo (diagonal da caixa < fracao × diagonal do modelo) e são 3 ou mais — a figura da razão ganha uma
    vista ampliada dessa região para os rótulos não se sobreporem. None = não precisa."""
    import numpy as np
    pts = [m.juntas[m.barras[f][k]] for f in barras if f in m.barras for k in ("i", "j")]
    if len(barras) < 3 or not pts or not m.juntas:
        return None
    pts, todos = np.asarray(pts, float), np.asarray(list(m.juntas.values()), float)
    lo, hi = pts.min(0), pts.max(0)
    d, D = float(np.linalg.norm(hi - lo)), float(np.linalg.norm(todos.max(0) - todos.min(0)))
    if D <= 0 or d >= fracao * D:
        return None
    f = folga * D
    lo, hi = lo - f, hi + f
    return (lo[0], hi[0], lo[1], hi[1], lo[2], hi[2])
