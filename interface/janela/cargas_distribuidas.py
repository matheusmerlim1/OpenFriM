"""Setas de um trecho de carga distribuída na vista "Cargas" numa conta só (rodada 12 de tempo, 23/dez): eram um
np.linspace e meia dúzia de contas numpy de 3 números por seta (~0,07 s por figura de cargas da memória no andaime
grande, 39 figuras). As mesmas operações, na mesma ordem, elemento a elemento: os mesmos números bit a bit."""
from __future__ import annotations

import numpy as np


def setas_trecho(pi, u, direcao, a: float, bb: float, qa: float, qb: float, fc: float, qmax: float, tam: float):
    """(caudas, vetores) das n setas do trecho [a, bb] da barra (pi = nó i, u = unitário i → j), como o laço de
    antes: q = (qa + (qb − qa)·(s − a)/(bb − a))·fc; comp = (0,04 + 0,06·|q|/qmax)·tam; d = direção·(sinal de q ou 1);
    cauda = (pi + u·s) − d·comp; vetor = d·comp. caudas também é a linha que liga as setas."""
    n = max(2, int(round((bb - a) / (tam / 45))) + 1)
    S = np.linspace(a, bb, n)
    with np.errstate(divide="ignore", invalid="ignore"):
        Q = (qa + (qb - qa) * (S - a) / (bb - a)) * fc
    comp = (0.04 + 0.06 * np.abs(Q) / qmax) * tam
    sg = np.sign(Q)
    sg = np.where(sg == 0, 1.0, sg)                       # "np.sign(q) or 1.0" (0 e −0 viram 1; nan fica nan)
    D = np.asarray(direcao)[None, :] * sg[:, None]
    V = D * comp[:, None]
    P = np.asarray(pi)[None, :] + np.asarray(u)[None, :] * S[:, None]
    return P - V, V
