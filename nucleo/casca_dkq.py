"""Placa fina DKQ (Discrete Kirchhoff Quadrilateral, Batoz–Tahar 1982) — a flexão do Shell-Thin/Plate-Thin do
SAP2000 (caça erros-35).

Medido no SAP2000 26 (testes/bateria_sap_erros35, caso "placa_fina": quadrado de 1 m, t = 10 mm, os 24 GDL presos,
recalque unitário em cada GDL de placa): a matriz 12 × 12 (w, θx, θy) é a DKQ dentro dos dígitos que o SAP2000
imprime (~1e-4 no bloco w-θ, 5 algarismos). O programa analisava o Shell-Thin com a placa espessa (MITC4): 5 % na
placa engastada 8 × 8 (test_erro_casca_sap) e 3 % nas reações de borda da placa8 (test_erro_casca_terceiros).

Formulação (rotações β com βx = θy, βy = −θx, como areas_elemento._B_flexao):
- β = Σ Nᵢ βᵢ + Σₖ Pₖ (Cₖ, Sₖ) Δβₖ — bilinear + incremento quadrático da rotação tangencial no meio de cada lado
  (P5 = ½(1 − r²)(1 − s), …; Cₖ, Sₖ = direção do lado k);
- Kirchhoff discreto no lado (w cúbico, cortante nulo): Δβₖ = −(3/2)·[(wⱼ − wᵢ)/Lₖ + (β_sᵢ + β_sⱼ)/2];
- κ = (βx,x, βy,y, βx,y + βy,x), D de flexão, Gauss 2 × 2. Sem cortante transversal.
Lado degenerado (triângulo = quadrilátero com nó repetido): None (quem chama fica com a MITC4)."""
from __future__ import annotations

import math

import numpy as np

_G = 1 / math.sqrt(3)
_GAUSS = [(-_G, -_G), (_G, -_G), (_G, _G), (-_G, _G)]
_RN = np.array([-1.0, 1.0, 1.0, -1.0])
_SN = np.array([-1.0, -1.0, 1.0, 1.0])
_LADOS = [(0, 1), (1, 2), (2, 3), (3, 0)]


def _dN(r, s):
    return np.array([0.25 * _RN * (1 + _SN * s), 0.25 * _SN * (1 + _RN * r)])


def _dP(r, s):
    return np.array([[-r * (1 - s), 0.5 * (1 - s * s), -r * (1 + s), -0.5 * (1 - s * s)],
                     [-0.5 * (1 - r * r), -s * (1 + r), 0.5 * (1 - r * r), -s * (1 - r)]])


def _base(xy):
    """(Tbx, Tby, A, C, S) — βx, βy dos nós e Δβ dos lados em função dos 12 GDL (w, θx, θy por nó); None se algum
    lado é degenerado."""
    xy = np.asarray(xy, float)
    Tw, Tbx, Tby = np.zeros((4, 12)), np.zeros((4, 12)), np.zeros((4, 12))
    for i in range(4):
        Tw[i, 3 * i], Tbx[i, 3 * i + 2], Tby[i, 3 * i + 1] = 1.0, 1.0, -1.0
    A, C, S = np.zeros((4, 12)), np.zeros(4), np.zeros(4)
    for k, (i, j) in enumerate(_LADOS):
        d = xy[j] - xy[i]
        L = math.hypot(d[0], d[1])
        if L < 1e-9 * max(1.0, float(np.abs(xy).max())):
            return None
        C[k], S[k] = d / L
        A[k] = -1.5 * ((Tw[j] - Tw[i]) / L + 0.5 * (C[k] * (Tbx[i] + Tbx[j]) + S[k] * (Tby[i] + Tby[j])))
    return Tbx, Tby, A, C, S


def _B(xy, base, r, s):
    Tbx, Tby, A, C, S = base
    dn, dp = _dN(r, s), _dP(r, s)
    J = dn @ xy
    det = float(np.linalg.det(J))
    dx, dq = np.linalg.solve(J, dn), np.linalg.solve(J, dp)
    bxx, bxy = dx[0] @ Tbx + (dq[0] * C) @ A, dx[1] @ Tbx + (dq[1] * C) @ A
    byx, byy = dx[0] @ Tby + (dq[0] * S) @ A, dx[1] @ Tby + (dq[1] * S) @ A
    return np.array([bxx, byy, bxy + byx]), det


def placa_dkq(xy, E: float, nu: float, t: float, Db=None) -> np.ndarray | None:
    """Rigidez 12 × 12 (w, θx, θy por nó, eixos locais) da placa DKQ; None se o elemento é degenerado. Db (3, 3):
    D de flexão nos eixos do elemento com os modificadores m11, m22, m12 da área (erros-36); None = a isótropa."""
    xy = np.asarray(xy, float)
    base = _base(xy)
    if base is None:
        return None
    if Db is None:
        Db = E * t ** 3 / (12 * (1 - nu * nu)) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    K = np.zeros((12, 12))
    for r, s in _GAUSS:
        B, det = _B(xy, base, r, s)
        K += B.T @ Db @ B * det
    return K


def curvatura_centro(xy, u12) -> np.ndarray | None:
    """κ (3,) do elemento DKQ para os 12 GDL locais u12 (w, θx, θy por nó) como o SAP2000 o mostra: a média dos 4
    pontos de Gauss (erros-36 — o SAP2000 extrapola os pontos de Gauss aos nós e a média dos nós é a deles; o κ do
    ponto (0, 0) dava 8 % a mais no M12 do caso tens_mod de bateria_sap_erros36); None se degenerado."""
    xy = np.asarray(xy, float)
    base = _base(xy)
    if base is None:
        return None
    u = np.asarray(u12, float)
    return sum(_B(xy, base, r, s)[0] @ u for r, s in _GAUSS) / 4.0
