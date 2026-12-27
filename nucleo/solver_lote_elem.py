"""Matrizes de cada barra em lote (numpy) para o solver_lote: eixos locais, rigidez elástica local com cortante e
centro de cisalhamento, acoplamento cortante–torção do SAP2000, rigidez geométrica (Timoshenko) e o giro para os
eixos globais. Separado de nucleo/solver_lote na rodada 48 de tempo (27/dez: o arquivo tinha 400 linhas) — as
mesmas funções, sem mudança; o solver_lote as reexporta (solver_lote.k_local etc. continuam valendo)."""
from __future__ import annotations

import numpy as np

_Y = np.array([0.0, 1.0, 0.0])


def eixos(xi: np.ndarray, xj: np.ndarray, beta: np.ndarray) -> np.ndarray:
    """(m, 3, 3) com linhas x', y', z' de cada barra — solver.eixos_locais em lote."""
    d = xj - xi
    ex = d / np.linalg.norm(d, axis=1)[:, None]
    proj = _Y - ex[:, 1:2] * ex
    npj = np.linalg.norm(proj, axis=1)
    vert = npj < 1e-9
    ey = np.where(vert[:, None], np.array([-1.0, 0.0, 0.0]), proj / np.where(vert, 1.0, npj)[:, None])
    ez = np.cross(ex, ey)
    c, s = np.cos(beta)[:, None], np.sin(beta)[:, None]
    tem = (beta != 0)[:, None]
    ey, ez = np.where(tem, c * ey + s * ez, ey), np.where(tem, -s * ey + c * ez, ez)
    return np.stack([ex, ey, ez], axis=1)


def k_local(E, G, A, Iz, Iy, J, L, Ay, Az, ysc=0.0, zsc=0.0, acop=1.0) -> np.ndarray:
    """(m, 12, 12) — solver._k_local em lote (acop: centro_cisalhamento)."""
    def fi(I, Ac):
        ok = np.isfinite(Ac) & (Ac > 0)
        return np.where(ok, 12 * E * I / (G * np.where(ok, Ac, 1.0) * L ** 2), 0.0)
    phy, phz = fi(Iz, Ay), fi(Iy, Az)
    k = np.zeros((len(L), 12, 12))
    ea, gj = E * A / L, G * J / L
    k[:, 0, 0] = k[:, 6, 6] = ea
    k[:, 0, 6] = k[:, 6, 0] = -ea
    k[:, 3, 3] = k[:, 9, 9] = gj
    k[:, 3, 9] = k[:, 9, 3] = -gj
    for I, ph, idx, sg in ((Iz, phy, (1, 5, 7, 11), 1.0), (Iy, phz, (2, 4, 8, 10), -1.0)):
        a = E * I / ((1 + ph) * L ** 3)
        v, t1, w, t2 = idx
        L2 = L ** 2
        val = {(v, v): 12, (v, t1): sg * 6 * L, (v, w): -12, (v, t2): sg * 6 * L,
               (t1, t1): (4 + ph) * L2, (t1, w): -sg * 6 * L, (t1, t2): (2 - ph) * L2,
               (w, w): 12, (w, t2): -sg * 6 * L, (t2, t2): (4 + ph) * L2}
        for (p, q), x in val.items():
            k[:, p, q] += a * x
            if p != q:
                k[:, q, p] += a * x
    return centro_cisalhamento(k, np.broadcast_to(ysc, L.shape), np.broadcast_to(zsc, L.shape),
                               np.broadcast_to(acop, L.shape), L)


def centro_cisalhamento(k: np.ndarray, ysc: np.ndarray, zsc: np.ndarray, acop=None, L=None) -> np.ndarray:
    """(m, 12, 12) com o centro de cisalhamento em (ysc, zsc) do centroide: v_cc = v − zsc·θx, w_cc = w + ysc·θx
    nas duas pontas, K = Tᵀ·k·T (o axial e os momentos continuam no centroide; carga no centroide torce o perfil).
    acop (m,) ≠ 1: flexibilidade cruzada cortante–torção do balanço × acop (acoplamento_sap), L (m,) necessário."""
    if not (np.any(ysc) or np.any(zsc)):
        return k
    T = np.broadcast_to(np.eye(12), k.shape).copy()
    for o in (0, 6):
        T[:, o + 1, o + 3] = -zsc
        T[:, o + 2, o + 3] = ysc
    K = np.swapaxes(T, 1, 2) @ k @ T
    if acop is not None:
        acop = np.asarray(acop, float)
        sel = np.flatnonzero((acop != 1.0) & ((ysc != 0) | (zsc != 0)))
        if len(sel):
            K[sel] = acoplamento_sap(K[sel], np.asarray(L, float)[sel], acop[sel])
    return K


def acoplamento_sap(K: np.ndarray, L: np.ndarray, s: np.ndarray) -> np.ndarray:
    """U com modificador de torção (JMod ≠ 1, p. ex. perfil de catálogo: J tabelado ÷ J das dimensões) como o SAP2000
    26 (balanço C150X12.2, 25/dez): as flexibilidades do balanço cortante V2 → V2 e torção → torção são as da barra
    com o centro de cisalhamento (Tᵀ·k·T), mas a cruzada V2 ↔ T sai × √JMod (e ÷ √A2Mod, já no zsc de mastan) —
    giro sob V2 e deslocamento sob T 11 % maiores com JMod = 1,23, iguais com JMod = 1. Aqui: F = (K_jj)⁻¹ da ponta
    j com i engastada, F[v|w, θx] × s, K_jj' = F⁻¹ e K = Bᵀ·K_jj'·B, B = [−Γ | I] (movimento de corpo rígido)."""
    F = np.linalg.inv(K[:, 6:, 6:])
    for a, b in ((1, 3), (2, 3)):
        F[:, a, b] *= s
        F[:, b, a] *= s
    Kjj = np.linalg.inv(F)
    m = len(L)
    B = np.zeros((m, 6, 12))
    B[:, :, 6:] = np.eye(6)
    B[:, :, :6] = -np.eye(6)
    B[:, 1, 5] = -L                                  # v_j de corpo rígido = v_i + L·θz_i
    B[:, 2, 4] = L                                   # w_j = w_i − L·θy_i
    return np.swapaxes(B, 1, 2) @ Kjj @ B


def kg_timoshenko(L, sg: float, ph):
    """Termos (4 × 4) da rigidez geométrica de flexão num plano (v, θ, v', θ'), ÷ P/L. Com deformação por cortante
    (φ = 12·E·I/(G·As·L²) > 0) a consistente com o elemento de Timoshenko (Przemieniecki), como o SAP2000 26 — 23/dez:
    o U (AS2 com o centro de cisalhamento) saía com λ até 15 % abaixo do SAP2000 na treliça do galpão; coluna U3
    em balanço engastada: 17,40 × 20,42 (SAP2000) com malha de 100 mm. Sem cortante (φ = 0): os termos de antes,
    as mesmas contas (bit a bit)."""
    a, b, c, d = 6 / 5, L / 10, 2 * L ** 2 / 15, -L ** 2 / 30
    ph = np.asarray(ph, float)
    if np.any(ph):
        q = (1 + ph) ** 2
        a = np.where(ph > 0, (36 + 60 * ph + 30 * ph ** 2) / 30 / q, a)
        b = np.where(ph > 0, L / 10 / q, b)
        c = np.where(ph > 0, (4 + 5 * ph + 2.5 * ph ** 2) * L ** 2 / 30 / q, c)
        d = np.where(ph > 0, -(1 + 5 * ph + 2.5 * ph ** 2) * L ** 2 / 30 / q, d)
    return [[a, sg * b, -a, sg * b], [sg * b, c, -sg * b, d], [-a, -sg * b, a, -sg * b], [sg * b, d, -sg * b, c]]


def kg_local(P, L, A, Iz, Iy, phy=0.0, phz=0.0) -> np.ndarray:
    """(m, 12, 12) — solver._kg_local em lote (P > 0 = tração); phy, phz = φ de cada plano (kg_timoshenko)."""
    k = np.zeros((len(L), 12, 12))
    c = P / L
    for v, t, sg, ph in ((1, 5, 1.0, phy), (2, 4, -1.0, phz)):
        idx = (v, t, v + 6, t + 6)
        sub = kg_timoshenko(L, sg, ph)
        for a in range(4):
            for b in range(4):
                k[:, idx[a], idx[b]] += c * sub[a][b]
    r2 = (Iy + Iz) / A
    k[:, 3, 3] = k[:, 9, 9] = c * r2
    k[:, 3, 9] = k[:, 9, 3] = -c * r2
    return k


def girar(R: np.ndarray, k: np.ndarray) -> np.ndarray:
    """Tᵀ·k·T com T = blocos 3×3 de R (4 por barra), sem montar a 12×12."""
    m = len(R)
    k4 = k.reshape(m, 4, 3, 4, 3)
    out = np.einsum("mpi,mapbq->maibq", R, k4)
    return np.einsum("maibq,mqj->maibj", out, R).reshape(m, 12, 12)
