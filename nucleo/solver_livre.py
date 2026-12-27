"""Solução de K·d = F nos GDL livres da 2ª ordem da montagem barra a barra (solver_montagem.resolver_2a) e a
inércia da K + KG final (casca-3: saiu de solver_montagem, que chegava a 400 linhas).

Esparsa: LU simétrica (solver_rapido.lu_simetrica) com a ordem MMD no grafo dos nós (ordem_nos) — a LU COLAMD de
antes estourava a memória no galpão em cascas; a cópia da matriz livre não fica com a fatoração."""
from __future__ import annotations

import numpy as np


def resolver(Kt, F: np.ndarray, d: np.ndarray, livre: np.ndarray):
    """(d nos GDL livres, resolve) de Kt·d = F (densa: solver_montagem._resolver, resolve None)."""
    if isinstance(Kt, np.ndarray):
        from .solver_montagem import _resolver
        return _resolver(Kt[np.ix_(livre, livre)], F[livre] - Kt[np.ix_(livre, ~livre)] @ d[~livre]), None
    from .solver_rapido import fator_simetrico, lu_simetrica
    Kl = Kt[livre]
    b = F[livre] - Kl[:, ~livre] @ d[~livre]
    A = Kl[:, livre].tocsc()
    del Kl
    A.sort_indices()
    fator = fator_simetrico(A, np.flatnonzero(livre) // 6)          # ordem MMD no grafo dos nós (casca-3)
    resolve = lu_simetrica(A, fator=fator, refazer=lambda: Kt[livre][:, livre].tocsc(),
                           produto=lambda x: (Kt @ _cheio(x, livre))[livre])
    del A                                        # a LU não segura a cópia da matriz livre (lu_simetrica, r51)
    return resolve(b), resolve


def _cheio(x: np.ndarray, livre: np.ndarray) -> np.ndarray:
    xc = np.zeros(len(livre))
    xc[livre] = x
    return xc


def negativos(Kt, livre: np.ndarray, resolve, convergiu: bool) -> int | None:
    """Autovalores negativos da K + KG final (nucleo/inercia: densa pela LDLᵀ até GDL_ESPARSO, esparsa pela LU
    simétrica); P-Δ que não convergiu sem a inércia conhecida = acima da carga crítica (1)."""
    from .solver import GDL_ESPARSO
    neg = None
    if isinstance(Kt, np.ndarray) and int(livre.sum()) <= GDL_ESPARSO:
        from .inercia import negativos_densa
        neg = negativos_densa(Kt[np.ix_(livre, livre)])
    elif resolve is not None and getattr(resolve, "negativos", None) is not None:
        neg = resolve.negativos()
    return neg if convergiu or neg else 1
