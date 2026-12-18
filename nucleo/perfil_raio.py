"""Clique no SÓLIDO do perfil (como clicar numa face no SOLIDWORKS): o raio do cursor contra as paredes 3D dos perfis
(perfil_3d.solido) — devolve a barra, o ponto e a normal da face acertada (virada para quem olha). Usado pelo
Aparar/Estender de perfil para escolher corpos e a face-limite."""
from __future__ import annotations

import numpy as np

N_CANDIDATAS = 40          # barras mais perto do raio testadas exatamente


def _dist_raio_segmentos(r0, d, A, B) -> np.ndarray:
    """Distância (aprox., por amostras) da reta r0 + t d aos segmentos A–B (n, 3)."""
    out = np.full(len(A), np.inf)
    for s in np.linspace(0.0, 1.0, 9):
        P = A + s * (B - A)
        w = P - r0
        out = np.minimum(out, np.linalg.norm(w - (w @ d)[:, None] * d[None, :], axis=1))
    return out


def _triangulos(aneis, vet):
    V0, V1, V2 = [], [], []
    for r in aneis:
        r = np.asarray(r, float)
        q = np.roll(r, -1, axis=0)
        V0 += [r, r]
        V1 += [q, q + vet]
        V2 += [q + vet, r + vet]
    return np.vstack(V0), np.vstack(V1), np.vstack(V2)


def _acerto(r0, d, V0, V1, V2):
    """Möller–Trumbore vetorizado: (t, índice) do triângulo mais perto à frente; None se nenhum."""
    e1, e2 = V1 - V0, V2 - V0
    p = np.cross(d, e2)
    det = np.einsum("ij,ij->i", e1, p)
    ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    s = r0 - V0
    u = np.einsum("ij,ij->i", s, p) * inv
    q = np.cross(s, e1)
    v = (q @ d) * inv
    t = np.einsum("ij,ij->i", e2, q) * inv
    hit = ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (t > 0)
    if not hit.any():
        return None
    k = int(np.argmin(np.where(hit, t, np.inf)))
    return float(t[k]), k


def perfil_no_raio(m, r0, r1, barras=None) -> dict | None:
    """{"barra", "ponto", "normal", "t"} do primeiro perfil que o raio r0 → r1 acerta; None se nenhum."""
    from .perfil_3d import solido
    r0, r1 = np.asarray(r0, float), np.asarray(r1, float)
    d = r1 - r0
    L = float(np.linalg.norm(d))
    if L < 1e-12:
        return None
    d /= L
    fs = [f for f in (barras if barras is not None else m.barras) if f in m.barras]
    if not fs:
        return None
    A = np.array([m.juntas[m.barras[f]["i"]] for f in fs], float)
    B = np.array([m.juntas[m.barras[f]["j"]] for f in fs], float)
    ordem = np.argsort(_dist_raio_segmentos(r0, d, A, B))[:N_CANDIDATAS]
    melhor = None
    for k in ordem:
        f = fs[int(k)]
        try:
            rs, vet = solido(m, f)
        except (KeyError, ZeroDivisionError, ValueError, FloatingPointError):
            continue
        V0, V1, V2 = _triangulos(rs, np.asarray(vet, float))
        r = _acerto(r0, d, V0, V1, V2)
        if r is None or (melhor is not None and r[0] >= melhor["t"]):
            continue
        n = np.cross(V1[r[1]] - V0[r[1]], V2[r[1]] - V0[r[1]])
        n /= max(np.linalg.norm(n), 1e-12)
        if n @ d > 0:
            n = -n
        melhor = {"barra": f, "t": r[0], "ponto": r0 + r[0] * d, "normal": n}
    return melhor
