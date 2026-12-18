"""Busca do tubo de cada barra (nucleo.abracadeiras, nucleo.tubos_en12811): o primeiro tubo cujo eixo contém as duas
pontas da barra (tolerância _TOL mm)."""
from __future__ import annotations

import numpy as np

_TOL = 1.0                                       # mm (= nucleo.abracadeiras._TOL)


def tubos_das_barras(m, fs: list, tubos: list, bloco: int = 256) -> list:
    """Tubo (índice em `tubos`) de cada barra de fs — o primeiro cujo eixo contém as duas pontas — ou None. Em blocos
    de barras × tubos (numpy): a busca barra a barra levava ~2 min num andaime de 17 mil barras (16/dez). Blocos de
    barras vizinhas (ordenadas por célula) e só os tubos cuja caixa (folga 2·_TOL) toca a do bloco — os demais não
    passam no teste (18/dez: 1,9 s → 0,2 s no modelo grande); a conta de cada par é a mesma."""
    if not fs or not tubos:
        return [None] * len(fs)
    A = np.array([a for a, _, _ in tubos], float)
    B = np.array([b for _, b, _ in tubos], float)
    D = B - A
    L = np.linalg.norm(D, axis=1)
    U = D / L[:, None]
    folga = 2 * _TOL + 1e-3
    lo, hi = np.minimum(A, B) - folga, np.maximum(A, B) + folga
    P = np.array([[m.juntas[m.barras[f][q]] for q in ("i", "j")] for f in fs], float)      # (nb, 2, 3)
    cel = np.floor(P.mean(axis=1) / 2000.0)                                                 # células de 2 m
    ordem = np.lexsort((cel[:, 2], cel[:, 1], cel[:, 0]))
    out: list = [None] * len(fs)
    for c in range(0, len(fs), bloco):
        bl = ordem[c:c + bloco]
        Pb = P[bl]
        pmin, pmax = Pb.min(axis=(0, 1)), Pb.max(axis=(0, 1))
        sub = np.flatnonzero(((lo <= pmax) & (hi >= pmin)).all(axis=1))   # em ordem: o 1º válido continua o 1º
        if not len(sub):
            continue
        As, Us, Ls = A[sub], U[sub], L[sub]
        ok = np.ones((len(bl), len(sub)), bool)
        for q in (0, 1):
            d = Pb[:, q, None, :] - As[None]                                               # (nb, nt, 3)
            s = np.einsum("bkx,kx->bk", d, Us)
            perp = np.linalg.norm(np.cross(d, Us[None]), axis=2)
            ok &= (perp <= _TOL) & (s >= -_TOL) & (s <= Ls[None] + _TOL)
        tem = ok.any(axis=1)
        for b, k, t in zip(bl.tolist(), ok.argmax(axis=1).tolist(), tem.tolist()):
            if t:
                out[b] = int(sub[k])
    return out
