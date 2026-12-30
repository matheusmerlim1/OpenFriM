"""Linhas ocultas nas vistas ortogonais do detalhamento (como "Linhas ocultas removidas" / "Linhas ocultas visíveis"
do SOLIDWORKS).

Opção "ocultas" do estado: "removidas" (padrão: o trecho de barra que fica atrás de outra não é desenhado),
"tracejadas" (desenhado fino e tracejado) ou "visiveis" (tudo desenhado, como antes). A isométrica fica sempre com
tudo visível.

Cada barra cobre, na vista, o quadrilátero do seu contorno (as 2 bordas e as pontas; de topo, o retângulo da seção);
um trecho de linha (contorno ou eixo) de outra barra que cai dentro dele fica oculto se a face de TRÁS da barra da
frente está mais perto de quem vê que o eixo da linha (folga TOL) — barras que se encontram num nó (mesma
profundidade) não se escondem. Conta em lote (numpy): pares linha × barra pelo retângulo envolvente, recorte do
segmento no quadrilátero e o trecho em que a diferença de profundidade (linear ao longo do segmento) passa da folga;
os trechos ocultos de cada linha são unidos e o resto é o visível."""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from nucleo.detalhe import projecao as P

MODOS = ("removidas", "tracejadas", "visiveis")
PADRAO = "removidas"
TOL = 1.0                       # mm: o que está menos que isto atrás da face de trás não fica oculto
LOTE = 2048                     # barras por lote no teste barra × barra
TRACO = (2.0, 1.0)              # mm do papel: traço e intervalo da linha oculta tracejada


def modo(est: dict) -> str:
    m = (est.get("opcoes") or {}).get("ocultas")
    return m if m in MODOS else PADRAO


def _barras(g3d, fs, nome):
    """Por barra da vista: pontas (2D), profundidades das pontas, recuo da face de trás, quadrilátero e se cobre."""
    idx = {f: k for k, f in enumerate(g3d.barras)}
    ks = [idx.get(f) for f in fs]
    if any(k is None for k in ks):
        return None
    r, u = P.base(nome)
    R = np.stack([r, u], axis=1)
    w = np.cross(r, u)                                               # para quem vê
    xi, xj = g3d.xi[ks], g3d.xj[ks]
    i2, j2 = xi @ R, xj @ R
    di, dj = xi @ w, xj @ w
    n = len(ks)
    tras, quad, ok = np.zeros(n), np.zeros((n, 4, 2)), np.zeros(n, bool)
    a2 = j2 - i2
    L = np.hypot(a2[:, 0], a2[:, 1])
    nn = np.stack([-a2[:, 1], a2[:, 0]], axis=1) / np.maximum(L, 1e-12)[:, None]
    por: dict = {}                                                   # anéis do mesmo tamanho: em lote
    for t, k in enumerate(ks):
        a = g3d.aneis[k]
        if a is not None and len(a):
            por.setdefault(len(a), []).append(t)
    for ts in por.values():
        ts = np.array(ts)
        A = np.stack([g3d.aneis[ks[t]] for t in ts])                 # (m, k, 3)
        p2 = A @ R
        topo = L[ts] < 0.5                                           # de topo: o retângulo da seção, no topo
        lo, hi = p2.min(axis=1), p2.max(axis=1)
        sn = ((p2 - i2[ts][:, None, :]) * nn[ts][:, None, :]).sum(axis=2)
        s0, s1 = sn.min(axis=1)[:, None], sn.max(axis=1)[:, None]
        q = np.stack([i2[ts] + s0 * nn[ts], j2[ts] + s0 * nn[ts], j2[ts] + s1 * nn[ts], i2[ts] + s1 * nn[ts]],
                     axis=1)
        qt = np.stack([lo, np.stack([hi[:, 0], lo[:, 1]], 1), hi, np.stack([lo[:, 0], hi[:, 1]], 1)], axis=1)
        quad[ts] = np.where(topo[:, None, None], qt, q)
        tras[ts] = np.where(topo, 0.0, ((A - xi[ts][:, None, :]) @ w).min(axis=1))
        ok[ts] = np.where(topo, (hi - lo).sum(axis=1), (s1 - s0)[:, 0]) > 0.05
    top = L < 0.5
    di[top] = dj[top] = np.maximum(di[top], dj[top])
    return i2, j2, di, dj, tras, quad, ok


def _prof(P2, b, i2, j2, di, dj):
    """Profundidade, no eixo da barra b (vetor de índices), dos pontos P2 (m × 2)."""
    a2 = j2[b] - i2[b]
    L2 = np.maximum((a2 * a2).sum(axis=1), 1e-12)
    t = np.clip(((P2 - i2[b]) * a2).sum(axis=1) / L2, 0.0, 1.0)
    return di[b] + t * (dj[b] - di[b])


def _pares(S, own, B):
    """Pares (segmento, barra) candidatos: primeiro barra × barra (retângulos envolventes e a barra da frente com a
    face de trás à frente do ponto mais fundo da outra), depois os segmentos da barra de trás."""
    i2, j2, di, dj, tras, quad, ok = B
    nb = len(ok)
    o = np.argsort(own, kind="stable")
    S, own = S[o], own[o]
    ini = np.searchsorted(own, np.arange(nb))
    cnt = np.searchsorted(own, np.arange(nb), side="right") - ini
    lo_s, hi_s = S.min(axis=1), S.max(axis=1)
    tem = cnt > 0
    lo_a = np.full((nb, 2), np.inf)
    hi_a = np.full((nb, 2), -np.inf)
    lo_a[tem] = np.minimum.reduceat(lo_s, ini[tem])
    hi_a[tem] = np.maximum.reduceat(hi_s, ini[tem])
    lo_q, hi_q = quad.min(axis=1), quad.max(axis=1)
    fundo = np.minimum(di, dj)                                       # ponto mais fundo da barra de trás
    frente = np.maximum(di, dj) + tras - TOL                         # face de trás mais à frente da da frente
    pa, pb = [], []
    for c0 in range(0, nb, LOTE):
        sl = slice(c0, c0 + LOTE)
        m = ((lo_a[sl, None, 0] < hi_q[None, :, 0]) & (hi_a[sl, None, 0] > lo_q[None, :, 0])
             & (lo_a[sl, None, 1] < hi_q[None, :, 1]) & (hi_a[sl, None, 1] > lo_q[None, :, 1])
             & ok[None, :] & (frente[None, :] > fundo[sl, None]))
        a, b = np.nonzero(m)
        k = a + c0 != b
        pa.append(a[k] + c0)
        pb.append(b[k])
    a, b = np.concatenate(pa), np.concatenate(pb)
    cheia = _cheias(a, b, B, nb)                                     # barra inteira atrás de uma só: sem pares
    k = ~cheia[a]
    a, b = a[k], b[k]
    n = cnt[a]
    si = np.repeat(ini[a], n) + (np.arange(int(n.sum())) - np.repeat(np.cumsum(n) - n, n))
    bi = np.repeat(b, n)
    k = ((lo_s[si, 0] < hi_q[bi, 0]) & (hi_s[si, 0] > lo_q[bi, 0]) & (lo_s[si, 1] < hi_q[bi, 1])
         & (hi_s[si, 1] > lo_q[bi, 1]))
    return o[si[k]], bi[k], cheia


def _cheias(a, b, B, nb):
    """Barras inteiramente escondidas por UMA outra: o quadrilátero dentro do da frente e a barra toda atrás da face
    de trás dela (planta de treliça: diagonais e montantes embaixo do banzo) — os segmentos delas saem ocultos sem
    testar par a par."""
    i2, j2, di, dj, tras, quad, ok = B
    cheia = np.zeros(nb, bool)
    if not len(a):
        return cheia
    k = np.maximum(di, dj)[a] < np.minimum(di, dj)[b] + tras[b] - TOL
    a, b = a[k], b[k]
    Q, C = quad[b], quad[a]                                          # C: cantos da de trás
    cen = Q.mean(axis=1)
    dentro = np.ones(len(a), bool)
    for e in range(4):
        p, q = Q[:, e], Q[:, (e + 1) % 4]
        N = np.stack([q[:, 1] - p[:, 1], p[:, 0] - q[:, 0]], axis=1)
        N *= np.where(((cen - p) * N).sum(axis=1) > 0, -1.0, 1.0)[:, None]
        dentro &= (((C - p[:, None, :]) * N[:, None, :]).sum(axis=2) <= 1e-6).all(axis=1)
    cheia[a[dentro]] = True
    return cheia


def intervalos(S, own, B):
    """Trechos ocultos (segmento, t0, t1) dos segmentos S (n × 2 × 2) com dono own (índice da barra na vista)."""
    i2, j2, di, dj, tras, quad, ok = B
    si, bi, cheia = _pares(S, own, B)
    sc = np.nonzero(cheia[own])[0]                                   # segmentos das barras inteiras escondidas
    if not len(si):
        return sc, np.zeros(len(sc)), np.ones(len(sc))
    p0, d = S[si, 0], S[si, 1] - S[si, 0]
    Q = quad[bi]
    cen = Q.mean(axis=1)
    t0, t1 = np.zeros(len(si)), np.ones(len(si))
    for e in range(4):                                               # recorte no quadrilátero (convexo)
        a, b = Q[:, e], Q[:, (e + 1) % 4]
        N = np.stack([b[:, 1] - a[:, 1], a[:, 0] - b[:, 0]], axis=1)
        N *= (np.where(((cen - a) * N).sum(axis=1) > 0, -1.0, 1.0)
              / np.maximum(np.hypot(N[:, 0], N[:, 1]), 1e-12))[:, None]   # para fora, unitária
        num = ((a - p0) * N).sum(axis=1) + 1e-3                      # N·(a − p0) (+ folga: a borda é dentro)
        den = (d * N).sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            tt = num / den
        t1 = np.where(den > 1e-12, np.minimum(t1, tt), t1)
        t0 = np.where(den < -1e-12, np.maximum(t0, tt), t0)
        t1 = np.where((np.abs(den) <= 1e-12) & (num < 0), -1.0, t1)
    k = t1 - t0 > 1e-6
    si, bi, p0, d, t0, t1 = si[k], bi[k], p0[k], d[k], t0[k], t1[k]
    f0, f1 = (_prof(X, bi, i2, j2, di, dj) + tras[bi] - _prof(X, own[si], i2, j2, di, dj) - TOL
              for X in (p0, p0 + d))
    with np.errstate(divide="ignore", invalid="ignore"):
        tz = np.where(np.abs(f0 - f1) > 1e-12, f0 / (f0 - f1), 0.0)
    a_ = np.where(f0 > 0, 0.0, np.where(f1 > 0, tz, 2.0))
    b_ = np.where(f0 > 0, np.where(f1 > 0, 1.0, tz), np.where(f1 > 0, 1.0, -1.0))
    a_, b_ = np.maximum(a_, t0), np.minimum(b_, t1)
    k = b_ - a_ > 1e-6
    return np.r_[si[k], sc], np.r_[a_[k], np.zeros(len(sc))], np.r_[b_[k], np.ones(len(sc))]


def partir(S, si, a, b):
    """((visíveis, origem), (ocultos, origem)): os segmentos S partidos pelos trechos ocultos (si, a, b) — união dos
    trechos de cada segmento em lote (máximo acumulado com o nº do segmento somado: não passa de um para outro)."""
    def pts(s, x, y):
        d = S[s, 1] - S[s, 0]
        return np.stack([S[s, 0] + x[:, None] * d, S[s, 0] + y[:, None] * d], axis=1).reshape(-1, 2, 2), s
    tem = np.zeros(len(S), bool)
    tem[si] = True
    livres = np.nonzero(~tem)[0]
    if not len(si):
        return (S[livres], livres), (np.zeros((0, 2, 2)), np.zeros(0, int))
    o = np.lexsort((a, si))
    si, a, b = si[o], a[o], b[o]
    acc = np.maximum.accumulate(si * 4.0 + b) - si * 4.0             # fim do trecho unido até aqui (no segmento)
    novo = np.ones(len(si), bool)
    novo[1:] = (si[1:] != si[:-1]) | (a[1:] > acc[:-1] + 1e-9)
    ini = np.nonzero(novo)[0]
    fim = np.r_[ini[1:] - 1, len(si) - 1]
    gs, ga, gb = si[ini], a[ini], acc[fim]                           # trechos ocultos unidos
    prim = np.r_[True, gs[1:] != gs[:-1]]
    ult = np.r_[gs[1:] != gs[:-1], True]
    vs = np.concatenate([gs[prim], gs[~prim], gs[ult]])             # visíveis: antes do 1º, entre, depois do último
    vx = np.concatenate([np.zeros(int(prim.sum())), gb[np.nonzero(~prim)[0] - 1], gb[ult]])
    vy = np.concatenate([ga[prim], ga[~prim], np.ones(int(ult.sum()))])
    k = vy - vx > 1e-6
    V, VK = pts(vs[k], vx[k], vy[k])
    return (np.concatenate([S[livres], V]), np.concatenate([livres, VK])), pts(gs, ga, gb)


def aplicar(geo, g3d, md: str, cache: dict | None = None):
    """A vista com as linhas ocultas removidas (ou separadas para o tracejado) — a mesma geo se nada muda."""
    if md not in ("removidas", "tracejadas") or geo.nome == "iso" or not len(geo.barras) or \
            not (geo.nome in P.NOMES or geo.nome.startswith("lig:")):          # detalhe de ligação também
        return geo
    g3d = geo.fonte or g3d
    cont = np.asarray(geo.contorno, float).reshape(-1, 2, 2)
    dono = np.asarray(geo.dono, int)
    if len(dono) != len(cont) or g3d is None:
        return geo
    eix = np.asarray(geo.eixos, float).reshape(-1, 2, 2)
    ch = (geo.nome, md, id(g3d), hash(cont.tobytes()), hash(eix.tobytes()), tuple(geo.barras))
    if cache is not None and ch in cache:
        return cache[ch]
    B = _barras(g3d, geo.barras, geo.nome)
    if B is None:
        return geo
    S = np.concatenate([cont, eix])
    own = np.concatenate([dono, np.arange(len(geo.barras))])
    (V, VK), (O, OK) = partir(S, *intervalos(S, own, B))
    nc = len(cont)
    vc = VK < nc
    novo = replace(geo, contorno=V[vc], dono=own[VK[vc]], eixos_vis=V[~vc],
                   ocultas=O[OK < nc] if md == "tracejadas" else np.zeros((0, 2, 2)))
    if cache is not None:
        cache[ch] = novo
    return novo


def tracejar(seg) -> np.ndarray:
    """Segmentos (mm do papel) → traços de TRACO, em lote."""
    seg = np.asarray(seg, float).reshape(-1, 2, 2)
    if not len(seg):
        return seg
    d = seg[:, 1] - seg[:, 0]
    L = np.hypot(d[:, 0], d[:, 1])
    per = TRACO[0] + TRACO[1]
    n = np.maximum(np.ceil(L / per).astype(int), 1)
    k = np.repeat(np.arange(len(seg)), n)
    s0 = (np.arange(len(k)) - np.repeat(np.cumsum(n) - n, n)) * per
    s1 = np.minimum(s0 + TRACO[0], L[k])
    u = d[k] / np.maximum(L[k], 1e-12)[:, None]
    ok = s1 > s0
    return np.stack([seg[k, 0] + u * s0[:, None], seg[k, 0] + u * s1[:, None]], axis=1)[ok]
