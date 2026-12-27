"""Perfil composto (nucleo.perfil_composto): área sobreposta e distância entre os contornos das partes e os
grupos de partes ligadas. Saiu de perfil_composto na rodada 53 de organização (o mesmo texto;
perfil_composto reexporta os nomes)."""
from __future__ import annotations

import numpy as np

from . import perfis_sw as PS


# ---------------------------------------------------------------- sobreposição e contato

def _clip_convexo(sujeito: np.ndarray, corte: np.ndarray) -> np.ndarray:
    """Sutherland–Hodgman: polígono ∩ polígono convexo anti-horário."""
    out = sujeito
    n = len(corte)
    for i in range(n):
        if len(out) == 0:
            break
        a, b = corte[i], corte[(i + 1) % n]
        d = b - a
        lado = d[0] * (out[:, 1] - a[1]) - d[1] * (out[:, 0] - a[0])
        novo = []
        m = len(out)
        for k in range(m):
            p, q, lp, lq = out[k], out[(k + 1) % m], lado[k], lado[(k + 1) % m]
            if lp >= 0:
                novo.append(p)
            if (lp >= 0) != (lq >= 0):
                novo.append(p + (q - p) * (lp / (lp - lq)))
        out = np.array(novo) if novo else np.zeros((0, 2))
    return out


def _triangulos(r: np.ndarray):
    """Leque a partir do 1º vértice: [(triângulo anti-horário, sinal)] — 1_polígono = Σ sinal·1_triângulo."""
    out = []
    for i in range(1, len(r) - 1):
        t = np.array([r[0], r[i], r[i + 1]])
        a = PS.area_assinada(t)
        if abs(a) > 1e-12:
            out.append((t if a > 0 else t[::-1], 1 if a > 0 else -1))
    return out


def _area_comum(r1: np.ndarray, r2: np.ndarray) -> float:
    """Área de r1 ∩ r2 (polígonos simples quaisquer): soma com sinal das interseções dos triângulos dos leques."""
    t1, t2 = _triangulos(r1), _triangulos(r2)
    tot = 0.0
    for a, sa in t1:
        alo, ahi = a.min(axis=0), a.max(axis=0)
        for b, sb in t2:
            if np.any(b.min(axis=0) >= ahi) or np.any(b.max(axis=0) <= alo):
                continue
            c = _clip_convexo(a, b)
            if len(c) >= 3:
                tot += sa * sb * abs(PS.area_assinada(c))
    return tot


def area_sobreposta(ra: list, rb: list) -> float:
    """Área comum de duas partes (cada uma: anéis com sinal pelo sentido; furos descontados)."""
    tot = 0.0
    for a in ra:
        for b in rb:
            alo, ahi, blo, bhi = a.min(axis=0), a.max(axis=0), b.min(axis=0), b.max(axis=0)
            if np.any(blo >= ahi - 1e-9) or np.any(bhi <= alo + 1e-9):
                continue                                      # caixas só se tocam: nada em comum
            sa = 1 if PS.area_assinada(a) > 0 else -1
            sb = 1 if PS.area_assinada(b) > 0 else -1
            tot += sa * sb * _area_comum(a, b)
    return tot


def _dist_pts_segs(P: np.ndarray, r: np.ndarray) -> float:
    A, B = r, np.roll(r, -1, axis=0)
    d = B - A
    L2 = np.maximum((d ** 2).sum(axis=1), 1e-30)
    t = np.clip(((P[:, None, :] - A[None]) * d[None]).sum(axis=2) / L2, 0, 1)
    Q = A[None] + t[..., None] * d[None]
    return float(np.sqrt(((P[:, None, :] - Q) ** 2).sum(axis=2)).min())


def distancia(ra: list, rb: list) -> float:
    """Menor distância entre os contornos de duas partes (0 = se tocam)."""
    return min(min(_dist_pts_segs(a, b), _dist_pts_segs(b, a)) for a in ra for b in rb)


def _grupos_ligados(n: int, ligado) -> list[list[int]]:
    vistos, grupos = set(), []
    for i in range(n):
        if i in vistos:
            continue
        pilha, g = [i], []
        vistos.add(i)
        while pilha:
            k = pilha.pop()
            g.append(k)
            for j in range(n):
                if j not in vistos and ligado(k, j):
                    vistos.add(j)
                    pilha.append(j)
        grupos.append(sorted(g))
    return grupos
