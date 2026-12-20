"""Célula fechada do perfil composto (20/dez: banzo de U com cantoneira soldada por cima, vértice para cima).

Quando as partes cercam um vazio e a solda é contínua, a seção trabalha FECHADA à torção (Bredt):
    J = 4·Am² / ∮ ds/t    (Am = área cercada pela linha média das paredes da célula)
e o resto das partes (abas que saem da célula) soma o J aberto delas.

Como se acha a célula (exato, sem malha): todos os lados dos anéis das partes viram um grafo plano — cada lado é
partido onde um vértice de outra parte encosta nele (contato até TOL mm, como a solda) e onde dois lados se cruzam;
as faces do grafo que não são material de nenhuma parte e têm área relevante são as células. A linha média sai de
deslocar cada lado da célula para dentro da parede por meia espessura (espessura medida na normal, atravessando o
material) e cortar os lados vizinhos entre si — o mesmo que se faz à mão num caixão.

Centro de cisalhamento (aproximado): o da própria célula de paredes finas (fluxo aberto + correção de fechamento),
sem as abas que saem dela — boa aproximação quando a célula domina a rigidez (seção fechada). Seção aberta: não é
calculado aqui (entrada x0, y0 do perfil composto).

celula_fechada (malha) é a detecção antiga, mantida como reserva se o grafo falhar.
"""
from __future__ import annotations

import math

import numpy as np

from . import perfis_sw as PS

TOL = 0.05                       # mm — mesmo contato do perfil composto (TOL_CONTATO)
AREA_MIN = 1.0                   # mm² — face menor que isto é fresta de contato, não célula


# ---------------------------------------------------------------- grafo plano dos contornos

def _segmentos(por: list[list[np.ndarray]]) -> np.ndarray:
    segs = [np.c_[r, np.roll(r, -1, axis=0)] for rs in por for r in rs]
    return np.vstack(segs) if segs else np.zeros((0, 4))


def _cortes(S: np.ndarray, tol: float) -> list[list[float]]:
    """Parâmetros (0–1) onde cada lado é partido: vértices encostados e cruzamentos."""
    a, b = S[:, :2], S[:, 2:]
    d = b - a
    L2 = np.maximum((d ** 2).sum(axis=1), 1e-30)
    V = np.unique(np.round(np.vstack([a, b]), 9), axis=0)
    t = ((V[None, :, :] - a[:, None, :]) * d[:, None, :]).sum(axis=2) / L2[:, None]
    q = a[:, None, :] + np.clip(t, 0, 1)[..., None] * d[:, None, :]
    dist = np.sqrt(((V[None] - q) ** 2).sum(axis=2))
    eps = 1e-7
    out = [sorted(set(np.round(t[i][(dist[i] <= tol) & (t[i] > eps) & (t[i] < 1 - eps)], 12))) for i in range(len(S))]
    for i in range(len(S)):                                    # cruzamentos próprios (partes não se sobrepõem, mas
        for j in range(i + 1, len(S)):                         # contornos podem se cruzar num ponto)
            den = d[i, 0] * d[j, 1] - d[i, 1] * d[j, 0]
            if abs(den) < 1e-12:
                continue
            w = a[j] - a[i]
            ti = (w[0] * d[j, 1] - w[1] * d[j, 0]) / den
            tj = (w[0] * d[i, 1] - w[1] * d[i, 0]) / den
            if eps < ti < 1 - eps and eps < tj < 1 - eps:
                out[i].append(ti)
                out[j].append(tj)
    return [sorted(set(c)) for c in out]


def _nos(pts: np.ndarray, tol: float) -> tuple[np.ndarray, np.ndarray]:
    """Junta pontos a menos de tol: (coordenadas dos nós, nó de cada ponto)."""
    nos, idx = [], np.empty(len(pts), int)
    for k, p in enumerate(pts):
        for n, q in enumerate(nos):
            if abs(p[0] - q[0]) <= tol and abs(p[1] - q[1]) <= tol:
                idx[k] = n
                break
        else:
            idx[k] = len(nos)
            nos.append(p)
    return np.array(nos), idx


def faces(por: list[list[np.ndarray]], tol: float = TOL) -> list[np.ndarray]:
    """Faces limitadas (anti-horárias) do grafo plano dos contornos de todas as partes."""
    S = _segmentos(por)
    if not len(S):
        return []
    cortes = _cortes(S, tol)
    pts, arestas = [], []
    for s, cs in zip(S, cortes):
        a, b = s[:2], s[2:]
        ts = [0.0, *cs, 1.0]
        for t0, t1 in zip(ts[:-1], ts[1:]):
            arestas.append((len(pts), len(pts) + 1))
            pts += [a + (b - a) * t0, a + (b - a) * t1]
    nos, idx = _nos(np.array(pts), tol)
    viz: dict[int, set] = {}
    for u, v in arestas:
        u, v = int(idx[u]), int(idx[v])
        if u != v:
            viz.setdefault(u, set()).add(v)
            viz.setdefault(v, set()).add(u)
    ordem = {u: sorted(vs, key=lambda w: math.atan2(*(nos[w] - nos[u])[::-1])) for u, vs in viz.items()}
    usadas, out = set(), []
    for u0, vs in ordem.items():
        for v0 in vs:
            if (u0, v0) in usadas:
                continue
            face, u, v = [], u0, v0
            while (u, v) not in usadas and len(face) <= 4 * len(nos):
                usadas.add((u, v))
                face.append(u)
                lst = ordem[v]
                w = lst[(lst.index(u) - 1) % len(lst)]            # próximo lado: o primeiro no sentido horário
                u, v = v, w
            f = nos[face]
            if len(f) >= 3 and PS.area_assinada(f) > 0:
                out.append(f)
    return out


def _material(p, por) -> bool:
    return any(sum(PS.dentro(p, r) for r in rs) % 2 for rs in por)


def _ponto_interno(f: np.ndarray) -> np.ndarray:
    """Ponto logo à esquerda (dentro) do maior lado da face anti-horária."""
    d = np.roll(f, -1, axis=0) - f
    k = int(np.argmax((d ** 2).sum(axis=1)))
    n = np.array([-d[k, 1], d[k, 0]]) / max(np.linalg.norm(d[k]), 1e-30)
    return f[k] + d[k] / 2 + n * 1e-3


def celulas(por: list[list[np.ndarray]], tol: float = TOL) -> list[np.ndarray]:
    """Vazios cercados pelas partes (polígonos anti-horários), sem as frestas de contato."""
    out = []
    for f in faces(por, tol):
        if PS.area_assinada(f) >= AREA_MIN and not _material(_ponto_interno(f), por):
            out.append(_sem_colineares(f))
    return out


def _sem_colineares(f: np.ndarray) -> np.ndarray:
    keep = []
    n = len(f)
    for i in range(n):
        a, b, c = f[i - 1], f[i], f[(i + 1) % n]
        u, v = b - a, c - b
        if abs(u[0] * v[1] - u[1] * v[0]) > 1e-9 * max(np.linalg.norm(u) * np.linalg.norm(v), 1e-30):
            keep.append(b)
    return np.array(keep)


# ---------------------------------------------------------------- linha média e Bredt

def _espessura(p, n, por, limite: float) -> float:
    """Comprimento do trecho de material (união das partes) a partir de p na direção n."""
    S = _segmentos(por)
    a, d = S[:, :2], S[:, 2:] - S[:, :2]
    den = n[0] * d[:, 1] - n[1] * d[:, 0]
    ok = np.abs(den) > 1e-12
    w = a - p
    s = np.where(ok, (w[:, 0] * d[:, 1] - w[:, 1] * d[:, 0]) / np.where(ok, den, 1), -1)
    u = np.where(ok, (w[:, 0] * n[1] - w[:, 1] * n[0]) / np.where(ok, den, 1), -1)
    cs = np.sort(s[ok & (s > 1e-6) & (u >= -1e-9) & (u <= 1 + 1e-9)])
    cs = np.r_[cs[cs < limite], limite]
    ini = fim = ant = 0.0
    for c in cs:
        if c - ant > 1e-6:
            if not _material(p + n * (ant + c) / 2, por):
                if fim == 0.0 and c <= TOL:                    # fresta de contato antes da parede (solda)
                    ini = ant = c
                    continue
                break
            fim = c
        ant = c
    return max(fim - ini, 0.0)


def linha_media(cel: np.ndarray, por) -> tuple[np.ndarray, np.ndarray]:
    """(vértices da linha média, espessura de cada lado) da célula anti-horária."""
    n = len(cel)
    tam = float(np.ptp(np.vstack([r for rs in por for r in rs]), axis=0).max())
    pts, dirs, ts, nor = [], [], [], []
    for i in range(n):
        a, b = cel[i], cel[(i + 1) % n]
        d = (b - a) / np.linalg.norm(b - a)
        fora = np.array([d[1], -d[0]])                         # direita do lado = parede (célula à esquerda)
        t = _espessura((a + b) / 2, fora, por, tam)
        if t <= 0:
            raise ValueError("lado da célula sem parede")
        pts.append((a + b) / 2 + fora * t / 2)
        dirs.append(d)
        ts.append(t)
        nor.append(fora * t / 2)
    vs = []
    for i in range(n):
        p0, d0, p1, d1 = pts[i - 1], dirs[i - 1], pts[i], dirs[i]
        den = d0[0] * d1[1] - d0[1] * d1[0]
        if abs(den) < 1e-6:                                    # lados quase alinhados: vértice deslocado pela média
            vs.append(cel[i] + (nor[i - 1] + nor[i]) / 2)
            continue
        w = p1 - p0
        vs.append(p0 + d0 * (w[0] * d1[1] - w[1] * d1[0]) / den)
    return np.array(vs), np.array(ts)


def bredt(cel: np.ndarray, por) -> dict:
    """{"Am", "ds_t", "J", "comprimento", "linha", "t", "ab"} da célula; ab = Σ ℓ·t³/3 das paredes (o J aberto
    delas, que sai do J aberto das partes para não contar duas vezes)."""
    m, t = linha_media(cel, por)
    lad = np.linalg.norm(np.roll(m, -1, axis=0) - m, axis=1)
    Am = abs(PS.area_assinada(m))
    ds_t = float((lad / t).sum())
    return {"Am": Am, "ds_t": ds_t, "J": 4 * Am ** 2 / ds_t, "comprimento": float(lad.sum()), "linha": m, "t": t,
            "ab": float((lad * t ** 3 / 3).sum())}


def centro_cisalhamento(m: np.ndarray, t: np.ndarray, n: int = 400) -> tuple[float, float]:
    """Centro de cisalhamento da célula de paredes finas (linha média m, espessura t de cada lado)."""
    P, T = [], []
    for i in range(len(m)):
        a, b = m[i], m[(i + 1) % len(m)]
        for k in range(n):
            P.append(a + (b - a) * k / n)
            T.append(t[i])
    P, T = np.array(P), np.array(T)
    Q = np.roll(P, -1, axis=0)
    ds = np.linalg.norm(Q - P, axis=1)
    c = (P + Q) / 2
    dA = ds * T
    cg = (c * dA[:, None]).sum(axis=0) / dA.sum()
    x, y = (c - cg).T
    Ixx, Iyy, Ixy = (y * y * dA).sum(), (x * x * dA).sum(), (x * y * dA).sum()
    det = Ixx * Iyy - Ixy ** 2
    Qx, Qy = np.cumsum(y * dA), np.cumsum(x * dA)               # momentos estáticos do corte até o fim do trecho
    out = []
    for Vx, Vy in ((0.0, 1.0), (1.0, 0.0)):
        q = -((Vy * Iyy - Vx * Ixy) * Qx + (Vx * Ixx - Vy * Ixy) * Qy) / det
        q = q - (q * ds / T).sum() / (ds / T).sum()            # fechamento: giro nulo
        dr = Q - P
        R = (q[:, None] * dr).sum(axis=0)
        Mz = (q * ((c - cg)[:, 0] * dr[:, 1] - (c - cg)[:, 1] * dr[:, 0])).sum()
        out.append((Mz, R))
    (M1, R1), (M2, R2) = out
    xs = M1 / R1[1] if abs(R1[1]) > 1e-12 else 0.0
    ys = -M2 / R2[0] if abs(R2[0]) > 1e-12 else 0.0
    return float(cg[0] + xs), float(cg[1] + ys)


# ---------------------------------------------------------------- detecção por malha (reserva)

def celula_fechada(rs: list[np.ndarray], n: int = 160) -> bool:
    """A união das partes cerca um vazio (caixão)? Malha n × n na caixa: vazio que não chega à borda = célula."""
    tudo = np.vstack(rs)
    lo, hi = tudo.min(axis=0), tudo.max(axis=0)
    xs = lo[0] + (np.arange(n) + 0.5) * (hi[0] - lo[0]) / n
    ys = lo[1] + (np.arange(n) + 0.5) * (hi[1] - lo[1]) / n
    X, Y = np.meshgrid(xs, ys)
    pts = np.c_[X.ravel(), Y.ravel()]
    cheio = np.zeros(len(pts), int)
    for r in rs:                                              # paridade: conta quantos anéis contêm o ponto
        x0, y0 = r[:, 0], r[:, 1]
        x1, y1 = np.roll(x0, -1), np.roll(y0, -1)
        dentro = np.zeros(len(pts), bool)
        for a, b, c, d in zip(x0, y0, x1, y1):
            if b == d:
                continue
            cruza = (b > pts[:, 1]) != (d > pts[:, 1])
            xi = a + (pts[:, 1] - b) * (c - a) / (d - b)
            dentro ^= cruza & (pts[:, 0] < xi)
        cheio += dentro
    vazio = (cheio % 2 == 0).reshape(n, n)
    fora = np.zeros_like(vazio)
    fora[0, :], fora[-1, :], fora[:, 0], fora[:, -1] = vazio[0, :], vazio[-1, :], vazio[:, 0], vazio[:, -1]
    while True:                                               # inundação a partir da borda (4 vizinhos)
        viz = fora.copy()
        viz[1:, :] |= fora[:-1, :]
        viz[:-1, :] |= fora[1:, :]
        viz[:, 1:] |= fora[:, :-1]
        viz[:, :-1] |= fora[:, 1:]
        viz &= vazio
        if (viz == fora).all():
            break
        fora = viz
    return bool((vazio & ~fora).sum() > 4)
