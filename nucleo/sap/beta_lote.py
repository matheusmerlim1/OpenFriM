"""β e eixos do elemento de todas as barras de uma vez (rodada 8 de tempo, 23/dez) — o que montar_mastan fazia barra
a barra com beta_eixos(SAP_PARA_MASTAN @ e1, SAP_PARA_MASTAN @ e2, θ) (~16 % do tempo dele no andaime grande).

As mesmas operações IEEE, na mesma ordem, em colunas numpy:
- M @ v (3×3 · 3) do numpy = ((0 + m₀v₀) + m₁v₁) + m₂v₂ por linha — conferido em todas as combinações de ±0 e
  valores (testes/test_tempo_beta_lote.py: o sinal do zero importa no atan2);
- _eixos_base(0, xm) e beta_alvo de nucleo.solver: subtrações, produtos, somas na ordem escrita e √ (correta nos dois);
- atan2 continua o math.atan2 de cada barra e o giro (_girar: np.cos/np.sin do β) também, barra a barra.
Igual bit a bit a nucleo.solver.beta_eixos."""
from __future__ import annotations

import math

import numpy as np

from nucleo.sap.constantes import SAP_PARA_MASTAN


def matvec(M: np.ndarray, V: np.ndarray) -> np.ndarray:
    """Linha k = M @ V[k] (3×3 · 3), com a soma do numpy: ((0 + m₀v₀) + m₁v₁) + m₂v₂."""
    V = np.asarray(V, float).reshape(-1, 3)
    return np.column_stack([((0.0 + M[i, 0] * V[:, 0]) + M[i, 1] * V[:, 1]) + M[i, 2] * V[:, 2] for i in range(3)])


def eixos_base_lote(XM: np.ndarray, XI: np.ndarray | None = None) -> list[tuple]:
    """nucleo.solver._eixos_base(xi, xm) de cada linha (xi = (0, 0, 0) sem XI): os 9 floats x', y', z' antes do
    giro."""
    XM = np.asarray(XM, float).reshape(-1, 3)
    XI = np.zeros_like(XM) if XI is None else np.asarray(XI, float).reshape(-1, 3)
    d0, d1, d2 = XM[:, 0] - XI[:, 0], XM[:, 1] - XI[:, 1], XM[:, 2] - XI[:, 2]
    with np.errstate(invalid="ignore", divide="ignore"):
        n = np.sqrt((d0 * d0 + d1 * d1) + d2 * d2)
        x0, x1, x2 = d0 / n, d1 / n, d2 / n
        t = (0.0 * x0 + 1.0 * x1) + 0.0 * x2
        p0, p1, p2 = 0.0 - t * x0, 1.0 - t * x1, 0.0 - t * x2
        npr = np.sqrt((p0 * p0 + p1 * p1) + p2 * p2)
        vert = npr < 1e-9                              # barra vertical: y' = −X (o MASTAN2, nucleo.solver)
        y0 = np.where(vert, -1.0, p0 / npr)
        y1 = np.where(vert, 0.0, p1 / npr)
        y2 = np.where(vert, 0.0, p2 / npr)
    z0, z1, z2 = x1 * y2 - x2 * y1, x2 * y0 - x0 * y2, x0 * y1 - x1 * y0
    return list(zip(*(c.tolist() for c in (x0, x1, x2, y0, y1, y2, z0, z1, z2))))


def beta_alvo_lote(es: list[tuple], YA: np.ndarray) -> list[float]:
    """nucleo.solver.beta_alvo(e, y_alvo) de cada linha: atan2(y_alvo·z', y_alvo·y'), produtos na ordem do numpy."""
    if not es:
        return []
    YA = np.asarray(YA, float).reshape(-1, 3)
    a0, a1, a2 = (YA[:, k] for k in range(3))
    E = np.array(es, float).reshape(-1, 9)
    num = (((0.0 + a0 * E[:, 6]) + a1 * E[:, 7]) + a2 * E[:, 8]).tolist()
    den = (((0.0 + a0 * E[:, 3]) + a1 * E[:, 4]) + a2 * E[:, 5]).tolist()
    return [math.atan2(y, x) for y, x in zip(num, den)]


def beta_eixos_lote(E1: np.ndarray, E2: np.ndarray, thetas: list[float]) -> tuple[list[float], list[np.ndarray]]:
    """([β], [R 3×3]) de cada barra = beta_eixos(SAP_PARA_MASTAN @ e1, SAP_PARA_MASTAN @ e2, θ)."""
    from nucleo.solver import _girar
    if not len(thetas):
        return [], []
    XM, YA = matvec(SAP_PARA_MASTAN, E1), matvec(SAP_PARA_MASTAN, E2)
    es = eixos_base_lote(XM)
    betas = [b + th for b, th in zip(beta_alvo_lote(es, YA), thetas)]
    return betas, [np.array(_girar(e, b)).reshape(3, 3) for e, b in zip(es, betas)]
