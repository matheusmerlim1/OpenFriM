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
Triângulo (quadrilátero com nó repetido, casca-4): a placa DKT (Batoz–Bathe–Ho 1980) — o mesmo Kirchhoff discreto
nos 3 lados, β linear + incremento quadrático 4·Lᵢ·Lⱼ da rotação tangencial; é a do Shell-Thin triangular do SAP2000
26 (bateria_sap_casca4 "tri_s": a placa apoiada em triângulos dava 0,9 % na flecha com a MITC4 degenerada; com a
DKT, igual ao SAP2000). Outro elemento degenerado: None (quem chama fica com a MITC4)."""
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


def _triangulo(xy):
    """Índices (i, j, k) dos 3 nós distintos do quadrilátero com UM lado degenerado (nó repetido); None se não é."""
    tol = 1e-9 * max(1.0, float(np.abs(xy).max()))
    rep = [k for k, (i, j) in enumerate(_LADOS) if math.hypot(*(xy[j] - xy[i])) < tol]
    if len(rep) != 1:
        return None
    i0 = _LADOS[rep[0]][1]                       # o 2º do lado repetido sai; os outros 3 na ordem do contorno
    return tuple(q for q in range(4) if q != i0)


_GT = ((0.5, 0.5, 0.0), (0.0, 0.5, 0.5), (0.5, 0.0, 0.5))     # pontos dos meios dos lados (exato p/ grau 2)


def _dkt(xy3):
    """[(B (3, 9), peso)] da DKT nos 3 pontos; None sem área."""
    x, y = xy3[:, 0], xy3[:, 1]
    A2 = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
    if abs(A2) < 1e-12 * max(1.0, float(np.abs(xy3).max())) ** 2:
        return None
    dLx = np.array([y[(i + 1) % 3] - y[(i + 2) % 3] for i in range(3)]) / A2
    dLy = np.array([x[(i + 2) % 3] - x[(i + 1) % 3] for i in range(3)]) / A2
    Tw, Tbx, Tby = np.zeros((3, 9)), np.zeros((3, 9)), np.zeros((3, 9))
    for i in range(3):
        Tw[i, 3 * i], Tbx[i, 3 * i + 2], Tby[i, 3 * i + 1] = 1.0, 1.0, -1.0
    lados = ((0, 1), (1, 2), (2, 0))
    A, C, S = np.zeros((3, 9)), np.zeros(3), np.zeros(3)
    for k, (i, j) in enumerate(lados):
        d = xy3[j] - xy3[i]
        L = math.hypot(d[0], d[1])
        C[k], S[k] = d / L
        A[k] = -1.5 * ((Tw[j] - Tw[i]) / L + 0.5 * (C[k] * (Tbx[i] + Tbx[j]) + S[k] * (Tby[i] + Tby[j])))
    out = []
    for Lp in _GT:
        dPx = np.array([4 * (dLx[i] * Lp[j] + Lp[i] * dLx[j]) for i, j in lados])
        dPy = np.array([4 * (dLy[i] * Lp[j] + Lp[i] * dLy[j]) for i, j in lados])
        bxx, bxy = dLx @ Tbx + (dPx * C) @ A, dLy @ Tbx + (dPy * C) @ A
        byx, byy = dLx @ Tby + (dPx * S) @ A, dLy @ Tby + (dPy * S) @ A
        out.append((np.array([bxx, byy, bxy + byx]), abs(A2) / 6.0))
    return out


def _gdl(tri) -> np.ndarray:
    return np.array([3 * q + g for q in tri for g in range(3)])


def placa_dkq(xy, E: float, nu: float, t: float, Db=None) -> np.ndarray | None:
    """Rigidez 12 × 12 (w, θx, θy por nó, eixos locais) da placa DKQ; None se o elemento é degenerado. Db (3, 3):
    D de flexão nos eixos do elemento com os modificadores m11, m22, m12 da área (erros-36); None = a isótropa."""
    xy = np.asarray(xy, float)
    base = _base(xy)
    if Db is None:
        Db = E * t ** 3 / (12 * (1 - nu * nu)) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    K = np.zeros((12, 12))
    if base is None:                              # casca-4: triângulo → DKT (o nó repetido fica sem rigidez)
        tri = _triangulo(xy)
        pts = None if tri is None else _dkt(xy[list(tri)])
        if pts is None:
            return None
        g = _gdl(tri)
        K[np.ix_(g, g)] = sum(B.T @ Db @ B * w for B, w in pts)
        return K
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
    u = np.asarray(u12, float)
    if base is None:                              # triângulo: a DKT (κ linear: a média dos 3 pontos = o centro)
        tri = _triangulo(xy)
        pts = None if tri is None else _dkt(xy[list(tri)])
        return None if pts is None else sum(B @ u[_gdl(tri)] for B, _ in pts) / 3.0
    return sum(_B(xy, base, r, s)[0] @ u for r, s in _GAUSS) / 4.0
