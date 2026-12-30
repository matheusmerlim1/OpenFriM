"""Malha de quadriláteros para chapa de contorno qualquer (polígono plano com furos e linhas internas).

Usada nas áreas que não são quadriláteros simples (chapa importada do SOLIDWORKS, extrusão de contorno do esboço,
área com viga passando por dentro). Só numpy/scipy (o gmsh é GPL e não vai junto com o programa).

Método:
1. as bordas (contorno, furos) e as linhas internas (eixos de vigas sobre a chapa) viram segmentos; cruzamentos e
   pontos obrigatórios partem os segmentos; cada pedaço é dividido em partes iguais de lado ≤ h;
2. pontos de uma grade quadrada de lado h enchem o interior, longe dos segmentos;
3. triangulação de Delaunay (scipy); pedaço de segmento que não virou aresta é partido ao meio e refaz (Delaunay
   conforme); ficam os triângulos com o centro dentro da chapa e fora dos furos;
4. cada triângulo vira 3 quadriláteros (vértice, meios das arestas, centro) — malha toda de 4 nós, conforme.

Os nós sobre as bordas e as linhas internas são devolvidos junto: as barras são partidas neles na análise, e a chapa
fica ligada à viga ao longo de toda a linha (não só nos cantos).
"""
from __future__ import annotations

import math

import numpy as np

H_TRIANGULO = 1.6            # lado dos triângulos ÷ tamanho pedido (cada um vira 3 quads de lado ≈ 0,8 · tamanho)
H_SO_TRI = 0.88              # forma "tri": grade h, h, h√2 → lado médio ≈ 1,14 h ≈ o tamanho pedido


def _dentro(p: np.ndarray, anel: np.ndarray) -> np.ndarray:
    """Pontos (n, 2) dentro do anel (m, 2) — paridade de cruzamentos, vetorizado."""
    x, y = p[:, 0][:, None], p[:, 1][:, None]
    a, b = anel, np.roll(anel, -1, axis=0)
    cruza = (a[:, 1] > y) != (b[:, 1] > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        xc = a[:, 0] + (y - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
    return (cruza & (x < xc)).sum(axis=1) % 2 == 1


def _dist_segmentos(p: np.ndarray, S: np.ndarray) -> np.ndarray:
    """Menor distância de cada ponto (n, 2) aos segmentos S (m, 2, 2)."""
    if not len(S):
        return np.full(len(p), np.inf)
    a, d = S[:, 0], S[:, 1] - S[:, 0]
    L2 = np.maximum((d * d).sum(1), 1e-30)
    t = np.clip(((p[:, None, :] - a[None]) * d[None]).sum(-1) / L2, 0, 1)
    q = a[None] + t[..., None] * d[None]
    return np.sqrt(((p[:, None, :] - q) ** 2).sum(-1)).min(axis=1)


def _cruzamento(a, b, c, d, tol):
    """Ponto de cruzamento dos segmentos a–b e c–d (2D) ou None."""
    r, s = b - a, d - c
    den = r[0] * s[1] - r[1] * s[0]
    if abs(den) < 1e-12:
        return None
    t = ((c - a)[0] * s[1] - (c - a)[1] * s[0]) / den
    u = ((c - a)[0] * r[1] - (c - a)[1] * r[0]) / den
    lr, ls = np.linalg.norm(r), np.linalg.norm(s)
    if -tol / lr <= t <= 1 + tol / lr and -tol / ls <= u <= 1 + tol / ls:
        return a + t * r
    return None


def _recortar(a, b, anel, furos, tol) -> list:
    """Trechos do segmento a–b que ficam dentro da chapa (fora dos furos)."""
    ts = [0.0, 1.0]
    for r in [anel] + list(furos):
        for k in range(len(r)):
            x = _cruzamento(a, b, r[k], r[(k + 1) % len(r)], tol)
            if x is not None:
                ts.append(float(np.clip((x - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)))
    ts = sorted(set(ts))
    out = []
    for t0, t1 in zip(ts[:-1], ts[1:]):
        if (t1 - t0) * np.linalg.norm(b - a) <= tol:
            continue
        m = (a + (b - a) * (t0 + t1) / 2)[None]
        if _dentro(m, anel)[0] and not any(_dentro(m, f)[0] for f in furos):
            out.append((a + (b - a) * t0, a + (b - a) * t1))
    return out


def _canonico(tol: float):
    """Função p → ponto canônico: pontos a menos de tol viram o MESMO ponto (o primeiro visto). Assim um cruzamento
    perto da ponta de um lado curto (furo pequeno: lados de ~1 mm) é o mesmo vértice nos dois segmentos."""
    grade: dict = {}

    def canon(p):
        p = np.asarray(p, float)
        gx, gy = int(math.floor(p[0] / tol)), int(math.floor(p[1] / tol))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for q in grade.get((gx + dx, gy + dy), ()):
                    if np.linalg.norm(q - p) <= tol:
                        return q
        grade.setdefault((gx, gy), []).append(p)
        return p
    return canon


def _partir(segs: list, pontos: list, h: float, tol: float, hf=None) -> list:
    """Segmentos → pedaços de lado ≤ h, partidos nos cruzamentos e nos pontos obrigatórios que caem neles. Pontas e
    cruzamentos a menos de tol uns dos outros viram um só ponto (o mesmo nos dois segmentos que se cruzam)."""
    canon = _canonico(tol)
    for p in pontos:
        canon(p)
    cortes = [[] for _ in segs]
    for i, (a, b) in enumerate(segs):
        for j in range(i + 1, len(segs)):
            c, d = segs[j]
            x = _cruzamento(a, b, c, d, tol)
            if x is not None:
                cortes[i].append(x)
                cortes[j].append(x)
        L = np.linalg.norm(b - a)
        for p in pontos:
            t = (p - a) @ (b - a) / L ** 2
            if 0 <= t <= 1 and np.linalg.norm(a + t * (b - a) - p) <= tol:
                cortes[i].append(np.asarray(p, float))
    out = []
    for (a, b), xs in zip(segs, cortes):
        d = b - a
        L2 = float(d @ d)
        if L2 <= 0:
            continue
        ts = sorted({0.0, 1.0} | {float(np.clip((x - a) @ d / L2, 0, 1)) for x in xs})
        cad = []
        for t in ts:
            q = canon(a + d * t)
            if not cad or q is not cad[-1]:
                cad.append(q)
        for p0, p1 in zip(cad[:-1], cad[1:]):
            Lp = float(np.linalg.norm(p1 - p0))
            if Lp <= 0:
                continue
            if hf is not None:                           # casca-4: controle de malha (nucleo.casca_controle)
                from .casca_controle import posicoes
                u = posicoes(Lp, lambda s_: hf(p0 + np.outer(s_ / Lp, p1 - p0))) / Lp
                out += [(p0 if k == 0 else p0 + (p1 - p0) * u[k], p1 if k == len(u) - 2 else p0 + (p1 - p0) * u[k + 1])
                        for k in range(len(u) - 1)]
                continue
            n = max(1, math.ceil(Lp / h - 1e-9))
            for k in range(n):
                out.append((p0 if k == 0 else p0 + (p1 - p0) * k / n, p1 if k == n - 1 else p0 + (p1 - p0) * (k + 1) / n))
    return out


def malha_2d(anel, furos=(), linhas=(), pontos=(), tamanho: float = 250.0, tol: float = 0.5, forma: str = "quad",
             campo=None):
    """Malha 2D: (pontos (k, 2), quads [(a, b, c, d)] anti-horários, índices dos nós sobre bordas/linhas).
    forma (nucleo.casca_forma): "quad" = 3 quadriláteros por triângulo; "tri" = os triângulos (a, b, c, c) de lado
    ≈ tamanho; "misto" = pares de triângulos juntados em quadriláteros onde fica bom. campo = tamanho pedido em cada
    ponto ((n, 2) → (n,), nucleo.casca_controle) — o controle de malha; None = tamanho uniforme."""
    from scipy.spatial import Delaunay
    anel = np.asarray(anel, float)
    furos = [np.asarray(f, float) for f in furos]
    fator = {"quad": H_TRIANGULO, "tri": H_SO_TRI}.get(forma, 1.0)
    h = fator * float(tamanho)
    hf = (lambda X: fator * np.minimum(np.asarray(campo(np.atleast_2d(X)), float), float(tamanho))) if campo else None
    segs = []
    for r in [anel] + furos:
        segs += [(r[k], r[(k + 1) % len(r)]) for k in range(len(r))]
    for a, b in linhas:
        segs += _recortar(np.asarray(a, float), np.asarray(b, float), anel, furos, tol)
    pts_obr = [np.asarray(p, float) for p in pontos]
    sub = _partir(segs, pts_obr, h, tol, hf)

    def chave(p):
        return (round(float(p[0]) / tol), round(float(p[1]) / tol))
    idx, P = {}, []

    def no(p):
        k = chave(p)
        if k not in idx:
            idx[k] = len(P)
            P.append(np.asarray(p, float))
        return idx[k]
    arestas = {(min(no(a), no(b)), max(no(a), no(b))) for a, b in sub}
    for p in pts_obr:
        no(p)
    # grade interior
    lo, hi = anel.min(axis=0), anel.max(axis=0)
    if hf is not None:
        from .casca_controle import pontos_quadtree
        G = pontos_quadtree(lo, hi, h, hf)
    else:
        xs = np.arange(lo[0] + h / 2, hi[0], h)
        ys = np.arange(lo[1] + h / 2, hi[1], h)
        G = np.array(np.meshgrid(xs, ys)).reshape(2, -1).T if len(xs) and len(ys) else np.zeros((0, 2))
    if len(G):
        ok = _dentro(G, anel)
        for f in furos:
            ok &= ~_dentro(G, f)
        G = G[ok]
        S = np.array([[P[i], P[j]] for i, j in arestas])
        G = G[_dist_segmentos(G, S) > 0.55 * (hf(G) if hf is not None else h)]
        for g in G:
            no(g)
    for _ in range(12):                                   # Delaunay conforme: parte o que não virou aresta
        XY = np.array(P)
        tri = Delaunay(XY).simplices
        tem = {(min(a, b), max(a, b)) for t in tri for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))}
        faltam = arestas - tem
        if not faltam:
            break
        for i, j in faltam:
            arestas.discard((i, j))
            k = no((XY[i] + XY[j]) / 2)
            arestas |= {(min(i, k), max(i, k)), (min(k, j), max(k, j))}
    else:
        raise ValueError("malha da chapa não fechou nas bordas (contorno muito irregular?)")
    XY = np.array(P)
    cen = XY[tri].mean(axis=1)
    ok = _dentro(cen, anel)
    for f in furos:
        ok &= ~_dentro(cen, f)
    tri = tri[ok]
    u, w = XY[tri[:, 1]] - XY[tri[:, 0]], XY[tri[:, 2]] - XY[tri[:, 0]]
    ar = 0.5 * (u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0])
    tri = tri[np.abs(ar) > 1e-9 * h * h]
    ar = ar[np.abs(ar) > 1e-9 * h * h]
    tri[ar < 0] = tri[ar < 0][:, [0, 2, 1]]               # todos anti-horários
    if forma != "quad":                                   # casca-4: triângulos / misto (nucleo.casca_forma)
        from .casca_forma import juntar
        el = juntar(XY, tri, frozenset(arestas)) if forma == "misto" else [(int(a), int(b), int(c), int(c))
                                                                            for a, b, c in tri]
        return XY, el, sorted({i for ar_ in arestas for i in ar_})
    # cada triângulo → 3 quadriláteros
    quads = []
    for t in tri:
        c = no(XY[t].mean(axis=0))
        m = [no((XY[t[k]] + XY[t[(k + 1) % 3]]) / 2) for k in range(3)]
        for k in range(3):
            quads.append((int(t[k]), m[k], c, m[k - 1]))
    XY = np.array(P)
    na_linha = set()
    for i, j in arestas:                                  # nós das bordas/linhas (vértices e meios das arestas)
        na_linha |= {i, j, idx[chave((XY[i] + XY[j]) / 2)]} if chave((XY[i] + XY[j]) / 2) in idx else {i, j}
    return XY, quads, sorted(na_linha)


def malha_3d(anel3, furos3=(), linhas3=(), pontos3=(), tamanho: float = 250.0, tol: float = 0.5, forma: str = "quad",
             campo=None):
    """Mesma malha para polígono no espaço: (pontos (k, 3), quads com a normal da ordem do anel, nós das linhas)."""
    from .areas import plano
    anel3 = np.asarray(anel3, float)
    c, e1, e2, _ = plano(anel3)
    B = np.array([e1, e2]).T

    def p2(X):
        return (np.asarray(X, float) - c) @ B
    XY, quads, borda = malha_2d(p2(anel3), [p2(f) for f in furos3], [(p2(a), p2(b)) for a, b in linhas3],
                                [p2(p) for p in pontos3], tamanho, tol, forma,
                                (lambda XY: campo(c + np.asarray(XY, float) @ B.T)) if campo else None)
    return c + XY @ B.T, quads, borda
