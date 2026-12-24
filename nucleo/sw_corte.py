"""Corte do sólido de um membro do SOLIDWORKS num plano perpendicular à linha (saiu de nucleo/sw_com.py, que tinha
396 linhas — rodada 9 de organização): só numpy, sem COM. Com o contorno do corte o leitor (nucleo.leitor_sw) acha a
rotação, o espelhamento e a posição da linha no perfil. nucleo.sw_com reexporta corte e corte_corpos."""
from __future__ import annotations

import math

import numpy as np


def caixas(corpos: list[np.ndarray]) -> list[tuple[np.ndarray, np.ndarray]]:
    """(mínimo, máximo) dos vértices de cada corpo — para corte_corpos pular de cara os corpos longe do corte."""
    return [(tri.reshape(-1, 3).min(axis=0), tri.reshape(-1, 3).max(axis=0)) if len(tri) else
            (np.full(3, np.inf), np.full(3, -np.inf)) for tri in corpos]


def corte_corpos(corpos: list[np.ndarray], a, b, raio: float, t: float = 0.5, cx=None) -> np.ndarray:
    """Corte no meio da linha só do corpo que está nela (o mais perto da linha): membro paralelo vizinho do mesmo
    recurso não entra. cx = caixas(corpos): corpo cuja caixa fica a mais de `raio` do meio da linha não tem ponto do
    corte a até `raio` da linha (os pontos do corte estão no plano pelo meio, onde a distância à linha é a distância
    ao meio) — pulado sem mudar o resultado (rodada 24 de tempo: membro de 36 barras, 35 corpos cortados à toa por
    corte, 3 vezes por barra)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    e1 = (b - a) / np.linalg.norm(b - a)
    meio = a + (b - a) * t
    melhor, dist = np.zeros((0, 3)), np.inf
    for k, tri in enumerate(corpos):
        if cx is not None:
            lo, hi = cx[k]
            if float(np.linalg.norm(np.maximum(np.maximum(lo - meio, meio - hi), 0.0))) > raio * (1 + 1e-9) + 1e-9:
                continue
        P = corte(tri, a, b, raio, t)
        if not len(P):
            continue
        r = P - meio
        r -= (r @ e1)[:, None] * e1
        d = float(np.linalg.norm(r, axis=1).min())
        if d < dist:
            melhor, dist = P, d
    return melhor


def corte(tri: np.ndarray, a, b, raio: float, t: float = 0.5) -> np.ndarray:
    """Pontos do contorno do sólido no plano perpendicular à linha a–b no meio dela (só a até `raio` da linha)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    e1 = (b - a) / np.linalg.norm(b - a)
    meio = a + (b - a) * t
    if not len(tri):
        return np.zeros((0, 3))
    d = (tri - meio) @ e1                                               # (n, 3) distância dos vértices ao plano
    cruza = (d.min(axis=1) < 0) & (d.max(axis=1) > 0)
    T, D = tri[cruza], d[cruza]
    # cada triângulo que cruza o plano dá um segmento do contorno (2 arestas cortadas); face plana comprida vira
    # poucos triângulos longos → os segmentos são reamostrados (senão o corte teria só os cantos)
    cortes = np.full((len(T), 3, 3), np.nan)
    for k, (p0, p1) in enumerate(((0, 1), (1, 2), (2, 0))):
        m = (D[:, p0] * D[:, p1]) < 0
        s = D[m, p0] / (D[m, p0] - D[m, p1])
        cortes[m, k] = T[m, p0] + (T[m, p1] - T[m, p0]) * s[:, None]
    ok = ~np.isnan(cortes[:, :, 0])
    segs = [cortes[i][ok[i]][:2] for i in range(len(T)) if ok[i].sum() >= 2]
    passo = max(raio / 80, 0.5)
    pts = []
    for p, q in segs:
        n = max(1, int(math.ceil(np.linalg.norm(q - p) / passo)))
        pts.append(p + (q - p) * (np.arange(n + 1)[:, None] / n))
    P = np.vstack(pts) if pts else np.zeros((0, 3))
    if len(P):
        r = P - meio
        r -= (r @ e1)[:, None] * e1
        P = P[np.linalg.norm(r, axis=1) <= raio]
    return P
