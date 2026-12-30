"""Cargas geradas pelo SAP2000 a partir dos resultados do modelo engastado (nucleo.sap_api.cargas_aplicadas):
barras = q = −dV/dx do ajuste do diagrama de cada elemento; nós = −reação + forças dos elementos no nó.

Rodada 63 de tempo (29/dez): o ajuste era np.polyfit + np.polyder + 2 np.polyval por componente (P, V2, V3) de
cada elemento — 387 mil polyfit (~10 s) no modelo real de vento automático. Agora as MESMAS contas do numpy sem os
invólucros: a matriz de Vandermonde escalada uma vez por conjunto de estações (igual nas 3 componentes e em todos os
elementos com as mesmas estações relativas), np.linalg.lstsq com os mesmos argumentos que o polyfit passa (rcond =
n·eps) e a derivada/valores pela mesma regra de Horner em float64. Resultado igual bit a bit (o mesmo tipo:
np.float64); o aviso de mal condicionado do polyfit também."""
from __future__ import annotations

import collections
import warnings

import numpy as np

COMPS = ("P", "V2", "V3")
REACOES = ("F1", "F2", "F3", "M1", "M2", "M3")


def _matriz(xr: np.ndarray, ordem: int):
    """lhs escalada e escala — como np.polyfit(xr, ·, ordem − 1)."""
    lhs = np.vander(xr, ordem)
    escala = np.sqrt((lhs * lhs).sum(axis=0))
    lhs /= escala
    return lhs, escala


def _ajuste(lhs, escala, rcond, V: np.ndarray, ordem: int) -> np.ndarray:
    c, _, rank, _ = np.linalg.lstsq(lhs, V, rcond)
    c = (c.T / escala).T
    if rank != ordem:
        warnings.warn("Polyfit may be poorly conditioned", np.exceptions.RankWarning, stacklevel=3)
    return c


def _q(c: np.ndarray, L) -> tuple:
    """(q0, q1) = −V'(0), −V'(L) — np.polyder e np.polyval (Horner a partir de zero) nas mesmas operações, em float
    do Python (a mesma aritmética IEEE do float64, sem os escalares do numpy) e devolvidos como np.float64."""
    n = len(c) - 1
    Lf = float(L)
    y0 = y1 = 0.0
    for pv in (c[:-1] * np.arange(n, 0, -1)).tolist():
        y0 = y0 * 0.0 + pv
        y1 = y1 * Lf + pv
    return np.float64(-y0), np.float64(-y1)


def barras(casos: dict, F: list[dict]) -> list[dict]:
    """[{"LoadPat", "Frame", "Comp", "X0", "X1", "Q0", "Q1"}] da tabela ELEMENT FORCES - FRAMES dos casos."""
    grupos = collections.defaultdict(list)
    for r in F:
        if r.get("OutputCase") in casos:
            grupos[(r["OutputCase"], r["Frame"], r.get("FrameElem", ""))].append(r)
    out, memo = [], {}
    for (c, f, _), rs in grupos.items():
        rs.sort(key=lambda r: r["Station"])
        x = np.array([r["Station"] for r in rs], float)
        if len(x) < 2 or x[-1] - x[0] < 1e-9:
            continue
        g = min(2, len(x) - 1)
        xr = np.asarray(x - x[0]) + 0.0                     # o que o polyfit recebe
        ch = (g, xr.tobytes())
        if ch not in memo:
            memo[ch] = _matriz(xr, g + 1)
        lhs, escala = memo[ch]
        rcond = len(xr) * np.finfo(xr.dtype).eps
        L = x[-1] - x[0]
        for comp in COMPS:
            V = np.array([r.get(comp, 0.0) for r in rs], float) + 0.0
            q0, q1 = _q(_ajuste(lhs, escala, rcond, V, g + 1), L)
            if max(abs(q0), abs(q1)) > 1e-9:
                out.append({"LoadPat": casos[c], "Frame": f, "Comp": comp, "X0": x[0], "X1": x[-1], "Q0": q0, "Q1": q1})
    return out


def nos(casos: dict, R: list[dict], J: list[dict]) -> list[dict]:
    """[{"LoadPat", "Joint", F1…M3}] = −reação + forças dos elementos no nó (resto numérico fora)."""
    soma = collections.defaultdict(lambda: np.zeros(6))
    for r in R:
        if r.get("OutputCase") in casos:
            soma[(r["OutputCase"], r["Joint"])] -= [r[k] for k in REACOES]
    for r in J:
        if r.get("OutputCase") in casos:
            soma[(r["OutputCase"], r["Joint"])] += [r[k] for k in REACOES]
    out = []
    for (c, j), v in soma.items():
        if np.abs(v[:3]).max() > 1e-3 or np.abs(v[3:]).max() > 1e-1:      # N e N·mm: resto numérico fora
            out.append({"LoadPat": casos[c], "Joint": j, **dict(zip(REACOES, v.tolist()))})
    return out
