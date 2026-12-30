"""Estações e cargas da malha das barras convertidas em cascas (separadas de nucleo/casca_conversao no casca-5,
sem mudar as contas): face onde a carga chega, forças equivalentes nas estações e estações ao longo da barra."""
from __future__ import annotations

import math

import numpy as np


def _face(pts3: np.ndarray, d: np.ndarray, e1: np.ndarray) -> np.ndarray:
    """Índices dos pontos da seção na face onde chega a carga de direção d."""
    dn = d - (d @ e1) * e1
    if np.linalg.norm(dn) < 1e-9 * max(np.linalg.norm(d), 1e-12):
        return np.arange(len(pts3))
    h = -(pts3 @ dn)
    return np.flatnonzero(h >= h.max() - 1e-6 * max(np.ptp(h), 1.0))


def _forcas_estacoes(x: np.ndarray, trechos, L: float) -> np.ndarray:
    """Forças equivalentes nas estações x (funções lineares) da carga distribuída [(a, b, qa, qb)]."""
    F = np.zeros(len(x))
    for a, b, qa, qb in trechos:
        a, b = max(0.0, float(a)), min(L, float(b))
        if b <= a:
            continue
        s = np.linspace(a, b, 2 * max(8, int(64 * (b - a) / max(L, 1e-9))) + 1)
        q = qa + (qb - qa) * (s - a) / (b - a)
        for k in range(len(x)):
            lo, hi = x[max(k - 1, 0)], x[min(k + 1, len(x) - 1)]
            phi = np.interp(s, [lo, x[k], hi], [0.0 if k else 1.0, 1.0, 0.0 if k < len(x) - 1 else 1.0])
            F[k] += np.trapezoid(q * phi, s) if hasattr(np, "trapezoid") else np.trapz(q * phi, s)
    return F


def _estacoes(L: float, tam: float, meio: list, x0=None) -> np.ndarray:
    """Estações ao longo da barra: passo ≤ tam, nº par de trechos (sempre há estação no meio do vão) e uma estação
    em cada junta do meio do vão (a estação mais perto vai até ela; perto de outra já usada, entra uma nova)."""
    if x0 is None:
        n = max(2, math.ceil(L / tam - 1e-9))
        n += n % 2
        x = np.linspace(0.0, L, n + 1)
    else:
        x = np.asarray(x0, float)                       # casca-4: controle de malha (nucleo.casca_controle)
    if not meio:
        return x
    fixas = [0.0, L]                                    # estações que não podem sair do lugar
    for c in sorted(meio):
        k = int(np.argmin(np.abs(x - c)))
        if abs(x[k] - c) > 1e-6 and min(abs(x[k] - v) for v in fixas) > 1e-6:
            x[k] = c                                    # a estação mais perto vai até a junta
        elif abs(x[k] - c) > 1e-6:
            x = np.sort(np.r_[x, c])                    # a mais perto já é de outra junta: estação nova
        fixas.append(float(c))
    return np.sort(x)
