"""Regiões fechadas de um esboço (como os "Contornos selecionados" do SOLIDWORKS na extrusão).

Linhas e arcos do esboço, no plano dele (u, v), viram um grafo plano: cruzamentos partem os segmentos, pontas soltas
saem (linha aberta não fecha região), e cada face limitada do grafo é uma região. Contorno fechado dentro de outra
região (sem tocar nela) vira furo dela. ``padrao`` = as regiões que a extrusão usa sem escolha (profundidade de
aninhamento par: o miolo de um contorno dentro de outro fica vazio, como no SOLIDWORKS).
"""
from __future__ import annotations

import math

import numpy as np

from .malha_poligono import _dentro, _partir

PASSO_ARCO = math.radians(7.5)          # arco/círculo vira polígono com lados de no máximo 7,5°


def _area(anel) -> float:
    x, y = anel[:, 0], anel[:, 1]
    return 0.5 * float(x @ np.roll(y, -1) - y @ np.roll(x, -1))


def segmentos(e: dict, plano, filtro=lambda o: True) -> list:
    """Segmentos 2D (u, v) das linhas (não de construção) e arcos do esboço que estão no plano e passam no filtro."""
    out = []
    for ln in e.get("linhas", []):
        if ln.get("construcao") or not filtro(ln):
            continue
        if abs(plano.distancia(ln["a"])) < 1 and abs(plano.distancia(ln["b"])) < 1:
            out.append((plano.para_2d(ln["a"]), plano.para_2d(ln["b"])))
    for o in e.get("arcos", []):
        if o.get("construcao") or not filtro(o) or abs(plano.distancia(o["c"])) >= 1:
            continue
        c, a, b = plano.para_2d(o["c"]), plano.para_2d(o["a"]), plano.para_2d(o["b"])
        r = float(np.linalg.norm(a - c))
        t0 = math.atan2(a[1] - c[1], a[0] - c[0])
        if o.get("circulo"):
            var = 2 * math.pi
        else:
            t1 = math.atan2(b[1] - c[1], b[0] - c[0])
            sentido = 1.0 if float(np.asarray(o["n"], float) @ plano.normal) >= 0 else -1.0
            var = ((t1 - t0) * sentido) % (2 * math.pi) * sentido
        n = max(2, math.ceil(abs(var) / PASSO_ARCO))
        pts = [c + r * np.array([math.cos(t0 + var * k / n), math.sin(t0 + var * k / n)]) for k in range(n + 1)]
        if not o.get("circulo"):
            pts[-1] = b
        out += list(zip(pts[:-1], pts[1:]))
    return out


def regioes(segs: list, tol: float = 0.5) -> list[dict]:
    """[{"anel": (n, 2) anti-horário, "furos": [(m, 2) horários], "area": A líquida, "nivel": aninhamento}]."""
    if not segs:
        return []
    sub = _partir([(np.asarray(a, float), np.asarray(b, float)) for a, b in segs], [], math.inf, tol)
    idx, P = {}, []

    def no(p):
        k = (round(float(p[0]) / tol), round(float(p[1]) / tol))
        if k not in idx:
            idx[k] = len(P)
            P.append(np.asarray(p, float))
        return idx[k]
    viz: dict[int, set] = {}
    for a, b in sub:
        i, j = no(a), no(b)
        if i != j:
            viz.setdefault(i, set()).add(j)
            viz.setdefault(j, set()).add(i)
    soltas = [v for v, s in viz.items() if len(s) < 2]        # tira pontas soltas (linha aberta não fecha nada)
    while soltas:
        v = soltas.pop()
        for w in viz.pop(v, set()):
            viz[w].discard(v)
            if len(viz[w]) < 2:
                soltas.append(w)
    viz = {v: s for v, s in viz.items() if s}
    P = np.array(P) if P else np.zeros((0, 2))
    ang = {(i, j): math.atan2(*(P[j] - P[i])[::-1]) for i in viz for j in viz[i]}
    usados, faces = set(), []
    for (i0, j0) in ang:
        if (i0, j0) in usados:
            continue
        ciclo, (i, j) = [], (i0, j0)
        while (i, j) not in usados:
            usados.add((i, j))
            ciclo.append(i)
            volta = math.atan2(*(P[i] - P[j])[::-1])            # próxima aresta: a primeira girando no sentido
            cands = [(((volta - ang[(j, w)]) % (2 * math.pi)) or 2 * math.pi, w) for w in viz[j]]   # horário a
            w = min(cands)[1] if len(cands) > 1 else i            # partir da volta = face à esquerda (anti-horária)
            i, j = j, w
        faces.append(P[ciclo])
    limitadas = [f for f in faces if _area(f) > tol * tol]
    externas = [f for f in faces if _area(f) < -tol * tol]    # contorno externo de cada pedaço do desenho
    out = []
    for f in limitadas:
        out.append({"anel": f, "furos": [], "area": _area(f), "bruta": _area(f)})
    for g in externas:                                          # furo: na menor região que contém o pedaço
        donas = [r for r in out if not _toca(r["anel"], g, tol) and _dentro(g[:1], r["anel"])[0]]
        if donas:
            d = min(donas, key=lambda r: r["bruta"])
            d["furos"].append(g)
            d["area"] += _area(g)
    for r in out:
        c = _interior(r)
        r["nivel"] = sum(1 for s in out if s is not r and _dentro(c[None], s["anel"])[0])
    return out


def _toca(anel, g, tol) -> bool:
    """Os dois contornos têm vértice em comum (mesmo pedaço do desenho)?"""
    d = np.sqrt(((anel[:, None, :] - g[None]) ** 2).sum(-1))
    return bool((d <= tol).any())


def _interior(r) -> np.ndarray:
    """Um ponto dentro da região e fora dos furos: meio de um lado, um pouco para dentro (anel anti-horário)."""
    A = r["anel"]
    for k in range(len(A)):
        a, b = A[k], A[(k + 1) % len(A)]
        L = float(np.linalg.norm(b - a))
        if L < 1e-9:
            continue
        c = (a + b) / 2 + np.array([-(b - a)[1], (b - a)[0]]) / L * min(1.0, 0.01 * L)
        if _dentro(c[None], A)[0] and not any(_dentro(c[None], f)[0] for f in r["furos"]):
            return c
    return A.mean(axis=0)


def padrao(rs: list[dict]) -> list[int]:
    """Regiões usadas sem escolha: nível par (o miolo de contorno dentro de contorno fica vazio)."""
    return [k for k, r in enumerate(rs) if r["nivel"] % 2 == 0]
