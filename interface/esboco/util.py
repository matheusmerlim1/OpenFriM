"""Funções auxiliares do controle do esboço."""
from __future__ import annotations
import numpy as np


# ---- controle -------------------------------------------------------------------------------------------------------
def _tracejar(a, b, centro=False, n: int = 24) -> list:
    """Segmentos de uma linha tracejada (construção) ou traço-ponto (linha de centro)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    out = []
    padrao = (0.6, 0.15, 0.08, 0.17) if centro else (0.6, 0.4)      # frações de cada período: traço, vão, (ponto, vão)
    t = 0.0
    passo = 1.0 / n
    while t < 1.0 - 1e-9:
        s = t
        for i, f in enumerate(padrao):
            e = min(s + f * passo, 1.0)
            if i % 2 == 0 and e > s:
                out.append((a + (b - a) * s, a + (b - a) * e))
            s = e
        t += passo
    return out


def _txt_ponto(p):
    return "(" + ", ".join(f"{x:.0f}" for x in p) + ")"
