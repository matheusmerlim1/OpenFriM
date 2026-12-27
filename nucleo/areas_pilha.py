"""Rigidez das cascas em pilha, BIT A BIT igual à conta de um elemento por vez (rodada 52 de tempo).

nucleo/areas_lote faz a mesma conta com einsum (difere do laço no arredondamento, ~1e-15). Na análise em CASCAS de
perfis (nucleo/casca_conversao) o giro relativo (casca_formulacao._giro_relativo) tira a mola do giro normal da
rigidez de areas.k_casca: esse ~1e-15 vira ~1e-8 nos deslocamentos (mola pequena, quase cancelada). Aqui cada passo
de areas_elemento (_local_calc/plano, _jac, _membrana, _placa, _gamas_cov, drill, rotação) é repetido com as MESMAS
operações do numpy sobre a pilha (m, …) — produto de matrizes, solve, det e inv empilhados fazem a conta de cada
matriz como a chamada 2D; normas e produtos escalares de 3 termos somados na ordem do numpy (x0² + x1²) + x2². O
resultado é igual ao do laço (conferido em testes/test_tempo_casca_pilha.py).

Só quadriláteros com os 4 nós distintos em sequência e normal não nula; os outros ficam com ok = False (laço)."""
from __future__ import annotations

import numpy as np

from . import areas_elemento as AE


def _norma(v: np.ndarray) -> np.ndarray:
    """np.linalg.norm de cada vetor de 3 (m, 3) → (m,), na ordem de soma do numpy."""
    return np.sqrt((v[:, 0] * v[:, 0] + v[:, 1] * v[:, 1]) + v[:, 2] * v[:, 2])


def _escalar(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return (a[:, 0] * b[:, 0] + a[:, 1] * b[:, 1]) + a[:, 2] * b[:, 2]


def local(P: np.ndarray):
    """(xy (m, 4, 2), R (m, 3, 3), ok (m,)) — areas_elemento._local_calc de cada elemento."""
    m = len(P)
    ok = np.ones(m, bool)
    for k in range(1, 4):                                          # nós repetidos em sequência: laço
        ok &= _norma(P[:, k] - P[:, k - 1]) > 1e-9
    c = P.mean(axis=1)
    n = np.zeros((m, 3))
    for k in range(4):
        n += np.cross(P[:, k] - c, P[:, (k + 1) % 4] - c)
    nn = _norma(n)
    ok &= nn >= 1e-12
    e3 = n / np.where(ok, nn, 1.0)[:, None]
    e1 = P[:, 1] - P[:, 0]
    e1 -= _escalar(e1, e3)[:, None] * e3
    ne1 = _norma(e1)
    ok &= ne1 > 0
    e1 /= np.where(ok, ne1, 1.0)[:, None]
    R = np.stack([e1, np.cross(e3, e1), e3], axis=1)
    xy = (P - c[:, None, :]) @ R[:, :2].transpose(0, 2, 1)
    return xy, R, ok


def _jac(xy, r, s):
    dn = AE._dN(r, s)
    J = dn @ xy
    return J, np.linalg.det(J), np.linalg.solve(J, np.broadcast_to(dn, (len(xy), 2, 4)))


def _membrana(xy, E, nu, t):
    m = len(xy)
    D = E * t / (1 - nu * nu) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    J0, det0, _ = _jac(xy, 0.0, 0.0)
    J0i = np.linalg.inv(J0)
    Kcc, Kci, Kii = np.zeros((m, 8, 8)), np.zeros((m, 8, 4)), np.zeros((m, 4, 4))
    for r, s in AE._GAUSS:
        _, det, dx = _jac(xy, r, s)
        B = np.zeros((m, 3, 8))
        B[:, 0, 0::2], B[:, 1, 1::2] = dx[:, 0], dx[:, 1]
        B[:, 2, 0::2], B[:, 2, 1::2] = dx[:, 1], dx[:, 0]
        dP = J0i @ np.array([[-2 * r, 0.0], [0.0, -2 * s]]) * (det0 / det)[:, None, None]
        Bi = np.zeros((m, 3, 4))
        Bi[:, 0, 0::2], Bi[:, 1, 1::2] = dP[:, 0], dP[:, 1]
        Bi[:, 2, 0::2], Bi[:, 2, 1::2] = dP[:, 1], dP[:, 0]
        Bt = B.transpose(0, 2, 1)
        w = det[:, None, None]
        Kcc += Bt @ D @ B * w
        Kci += Bt @ D @ Bi * w
        Kii += Bi.transpose(0, 2, 1) @ D @ Bi * w
    return Kcc - Kci @ np.linalg.solve(Kii, Kci.transpose(0, 2, 1))


def _gamas_cov(xy, r, s):
    dn, n = AE._dN(r, s), AE._N(r, s)
    J = dn @ xy
    out = np.zeros((len(xy), 2, 12))
    for a in range(2):
        out[:, a, 0::3] = dn[a]
        out[:, a, 2::3] = J[:, a, 0][:, None] * n
        out[:, a, 1::3] = -J[:, a, 1][:, None] * n
    return out


def _B_flexao(dx):
    B = np.zeros((len(dx), 3, 12))
    B[:, 0, 2::3] = dx[:, 0]
    B[:, 1, 1::3] = -dx[:, 1]
    B[:, 2, 2::3] = dx[:, 1]
    B[:, 2, 1::3] = -dx[:, 0]
    return B


def _placa(xy, E, nu, t):
    Db = E * t ** 3 / (12 * (1 - nu * nu)) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    Ds = AE.KAPPA * E / (2 * (1 + nu)) * t * np.eye(2)
    gA, gC = _gamas_cov(xy, 0.0, 1.0)[:, 0], _gamas_cov(xy, 0.0, -1.0)[:, 0]
    gB, gD = _gamas_cov(xy, -1.0, 0.0)[:, 1], _gamas_cov(xy, 1.0, 0.0)[:, 1]
    K = np.zeros((len(xy), 12, 12))
    for r, s in AE._GAUSS:
        J, det, dx = _jac(xy, r, s)
        Bb = _B_flexao(dx)
        gcov = np.stack([0.5 * (1 + s) * gA + 0.5 * (1 - s) * gC, 0.5 * (1 + r) * gD + 0.5 * (1 - r) * gB], axis=1)
        Bs = np.linalg.solve(J, gcov)
        K += (Bb.transpose(0, 2, 1) @ Db @ Bb + Bs.transpose(0, 2, 1) @ Ds @ Bs) * det[:, None, None]
    return K


def k_pilha(P: np.ndarray, E: float, nu: float, t: float, tipo: str = "casca"):
    """(K (m, 24, 24) global, xy, R, ok) — areas_elemento._k_casca de cada elemento de P (m, 4, 3); K só vale onde
    ok (os outros: conta de um por vez)."""
    P = np.ascontiguousarray(P, float)
    xy, R, ok = local(P)
    xy, R = xy[ok], R[ok]
    m = len(xy)
    K = np.zeros((m, 24, 24))
    if not m:
        return K, xy, R, ok
    mem = [6 * k + d for k in range(4) for d in (0, 1)]
    pla = [6 * k + d for k in range(4) for d in (2, 3, 4)]
    if tipo in ("membrana", "casca"):
        K[:, np.array(mem)[:, None], np.array(mem)[None, :]] += _membrana(xy, E, nu, t)
    if tipo in ("placa", "casca"):
        K[:, np.array(pla)[:, None], np.array(pla)[None, :]] += _placa(xy, E, nu, t)
    A = abs(np.linalg.det(_jac(xy, 0, 0)[0])) * 4
    for k in range(4):
        K[:, 6 * k + 5, 6 * k + 5] += AE.DRILL * E * t * A
    if tipo == "membrana":
        for k in range(4):
            for d in (2, 3, 4):
                K[:, 6 * k + d, 6 * k + d] += AE.DRILL * E * t * A * (1 if d > 2 else 1 / A)
    if tipo == "placa":
        for k in range(4):
            for d in (0, 1):
                K[:, 6 * k + d, 6 * k + d] += AE.DRILL * E * t
    T = np.zeros((m, 24, 24))
    for k in range(8):
        T[:, 3 * k:3 * k + 3, 3 * k:3 * k + 3] = R
    return T.transpose(0, 2, 1) @ K @ T, xy, R, ok
