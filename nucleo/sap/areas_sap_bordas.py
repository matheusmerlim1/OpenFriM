"""Bordas das áreas do SAP2000 (areas_sap): barras colineares com cada borda, eixos locais da área e a carga de
área repartida nas bordas (one way em faixas, two way do retângulo com linhas de ruptura a 45°). Os nomes continuam
importáveis de nucleo.sap.areas_sap."""
from __future__ import annotations
import math
import numpy as np
from nucleo.sap.modelo_sap import CargaBarra, ModeloSAP


def _geometria_barras(m: ModeloSAP):
    """Nomes e extremidades (arrays nb×3) das barras — calculado uma vez por leitura para _barras_na_borda."""
    nomes = list(m.barras)
    XI = np.array([m.juntas[m.barras[f]["i"]] for f in nomes], float).reshape(-1, 3)
    XJ = np.array([m.juntas[m.barras[f]["j"]] for f in nomes], float).reshape(-1, 3)
    return nomes, XI, XJ


def _barras_na_borda(m: ModeloSAP, pa: np.ndarray, pb: np.ndarray, geo=None):
    """Barras colineares com a borda pa→pb: [(frame, s_ini, s_fim)] em coordenada s ao longo da borda.
    Vetorizado: com 16 mil nós e 1 mil barras a versão laço levava ~11 min por arquivo (P68, 08/dez)."""
    nomes, XI, XJ = geo[:3] if geo is not None else _geometria_barras(m)
    if geo is not None and len(geo) > 3:              # cache por borda (áreas vizinhas e vários padrões repetem bordas)
        ka, kb = tuple(np.round(pa, 3)), tuple(np.round(pb, 3))
        if (kb, ka) in geo[3]:
            res, L = geo[3][(kb, ka)]
            return [(f, L - si, L - sj) for f, si, sj in res], L
        if (ka, kb) not in geo[3]:
            geo[3][(ka, kb)] = _barras_na_borda(m, pa, pb, geo[:3])
        return geo[3][(ka, kb)]
    L = float(np.linalg.norm(pb - pa))
    u = (pb - pa) / L
    tol = 1e-3 * max(L, 1)
    di = np.linalg.norm(np.cross(XI - pa, u), axis=1)
    dj = np.linalg.norm(np.cross(XJ - pa, u), axis=1)
    si, sj = (XI - pa) @ u, (XJ - pa) @ u
    ok = (di <= tol) & (dj <= tol) & (np.maximum(si, sj) > 1e-6) & (np.minimum(si, sj) < L - 1e-6)
    return [(nomes[k], float(si[k]), float(sj[k])) for k in np.flatnonzero(ok)], L


def eixos_area(cantos: list, angulo: float = 0.0):
    """Eixos locais 1, 2, 3 de uma área do SAP2000: 3 normal (regra da mão direita na ordem dos nós); 2 com
    componente +Z (área horizontal: 2 = +Y); 1 = 2 × 3; girados de `angulo` graus em torno de 3."""
    P = np.array(cantos, float)
    n = np.zeros(3)
    for k in range(len(P)):
        n += np.cross(P[k], P[(k + 1) % len(P)])
    e3 = n / np.linalg.norm(n)
    if math.hypot(float(e3[0]), float(e3[1])) < 1e-3:     # horizontal como o SAP2000: sen(3, Z) < 10⁻³
        e2 = np.array([0, 1.0, 0])
    else:
        z = np.array([0, 0, 1.0])
        e2 = z - (z @ e3) * e3
        e2 /= np.linalg.norm(e2)
    e1 = np.cross(e2, e3)
    a = math.radians(angulo)
    if a:
        e1, e2 = math.cos(a) * e1 + math.sin(a) * e2, -math.sin(a) * e1 + math.cos(a) * e2
    return e1, e2, e3


def _aplicar_borda(m, pad, dirg, pa, pb, perfil, nos_canto, modo, aviso, geo=None):
    """perfil = [(s0, s1, q0, q1)] força/comprimento ao longo da borda pa→pb → cargas nas barras da borda; borda sem
    barra: resultante para os nós dos cantos (modo 'canto')."""
    fr, L = _barras_na_borda(m, pa, pb, geo)
    if not fr:
        tot = sum((q0 + q1) / 2 * (s1 - s0) for s0, s1, q0, q1 in perfil)
        mom = sum((s1 - s0) * (q0 * (2 * s0 + s1) + q1 * (s0 + 2 * s1)) / 6 for s0, s1, q0, q1 in perfil)
        if abs(tot) < 1e-12:
            return
        xb = mom / tot if L > 0 else 0.0
        for j, peso in ((nos_canto[0], 1 - xb / L), (nos_canto[1], xb / L)):
            pad.nos.append((j, np.r_[dirg * tot * peso, 0, 0, 0]))
        aviso("carga de área em borda sem barra foi para os nós dos cantos")
        return
    for f, si, sj in fr:
        lo, hi = sorted((si, sj))
        trechos = []
        for s0, s1, q0, q1 in perfil:
            a, b = max(lo, s0), min(hi, s1)
            if b <= a + 1e-9:
                continue
            q = lambda s: q0 + (q1 - q0) * (s - s0) / (s1 - s0) if s1 > s0 else q0   # noqa: E731
            da, db = abs(a - si), abs(b - si)
            trechos.append((min(da, db), max(da, db), q(a) if da <= db else q(b), q(b) if da <= db else q(a)))
        if trechos:
            pad.barras.append(CargaBarra(f, dirg, trechos))


def _um_sentido(cantos, e1, e2, w):
    """One way: faixas paralelas ao eixo 1; metade da carga de cada faixa vai para cada borda onde a faixa termina.
    Devolve {k_borda: [(s0, s1, q0, q1)]} — exato (linear por partes) para polígono convexo."""
    P = np.array(cantos, float)
    n = len(P)
    u, v = P @ e1, P @ e2
    cortes = sorted(set(np.round(v, 9)))
    perfis = {k: [] for k in range(n)}
    for t0, t1 in zip(cortes[:-1], cortes[1:]):
        if t1 - t0 < 1e-9:
            continue
        tm = (t0 + t1) / 2
        cruz = []
        for k in range(n):
            va, vb = v[k], v[(k + 1) % n]
            if min(va, vb) - 1e-12 <= tm <= max(va, vb) + 1e-12 and abs(vb - va) > 1e-12:
                cruz.append(k)
        if len(cruz) < 2:
            continue

        def ponto(k, t):
            va, vb = v[k], v[(k + 1) % n]
            r = (t - va) / (vb - va)
            return u[k] + r * (u[(k + 1) % n] - u[k]), r

        lado = sorted(cruz, key=lambda k: ponto(k, tm)[0])
        k_in, k_out = lado[0], lado[-1]
        for k in (k_in, k_out):
            Lk = float(np.linalg.norm(P[(k + 1) % n] - P[k]))
            dv_ds = abs(v[(k + 1) % n] - v[k]) / Lk
            vals = []
            for t in (t0, t1):
                larg = ponto(k_out, t)[0] - ponto(k_in, t)[0]
                vals.append((ponto(k, t)[1] * Lk, w * larg / 2 * dv_ds))
            (sa, qa), (sb, qb) = sorted(vals)
            perfis[k].append((sa, sb, qa, qb))
    return perfis


def _dois_sentidos_retangulo(cantos, w):
    lados = [np.linalg.norm(cantos[(k + 1) % 4] - cantos[k]) for k in range(4)]
    h = min(lados) / 2                         # linhas de ruptura a 45°
    perfis = {}
    for k in range(4):
        L = lados[k]
        pts = sorted({0.0, min(h, L / 2), max(L - h, L / 2), L})
        q = lambda s, L=L: w * min(s, L - s, h)     # noqa: E731
        perfis[k] = [(a, b, q(a), q(b)) for a, b in zip(pts[:-1], pts[1:]) if b > a]
    return perfis


def _retangulo(cantos) -> bool:
    if len(cantos) != 4:
        return False
    lados = [np.linalg.norm(cantos[(k + 1) % 4] - cantos[k]) for k in range(4)]
    d1, d2 = np.linalg.norm(cantos[2] - cantos[0]), np.linalg.norm(cantos[3] - cantos[1])
    return abs(lados[0] - lados[2]) < 1e-3 * lados[0] and abs(lados[1] - lados[3]) < 1e-3 * lados[1] and \
        abs(d1 - d2) < 1e-3 * d1


def _local2d(cantos) -> np.ndarray:
    """Cantos no plano da área (coordenadas 2D em dois eixos do plano, sentido anti-horário)."""
    P = np.array(cantos, float)
    e1, e2, _ = eixos_area(P)
    Q = np.c_[(P - P[0]) @ e1, (P - P[0]) @ e2]
    return Q


def _cr(a, b) -> float:
    """Produto vetorial 2D (escalar)."""
    return float(a[0] * b[1] - a[1] * b[0])


def convexa(cantos) -> bool:
    """Polígono convexo (sem vértice reentrante; colinear conta como convexo)."""
    Q = _local2d(cantos)
    n = len(Q)
    cr = [_cr(Q[(k + 1) % n] - Q[k], Q[(k + 2) % n] - Q[(k + 1) % n]) for k in range(n)]
    esc = max(float(np.ptp(Q, axis=0).max()), 1.0) ** 2
    return all(c >= -1e-9 * esc for c in cr) or all(c <= 1e-9 * esc for c in cr)


def two_way_do_sap(cantos) -> bool:
    """Área em que dois_sentidos reproduz o SAP2000 26: triângulo ou quadrilátero convexo. Fora disso (côncavo: o
    SAP2000 reparte MAIS que q·A — dardo de 41,25 kN dava 41,6 kN; 5+ nós: a carga vai aos nós dos cantos, sem
    carga nas barras) fica a aproximação de antes, com aviso (erros-32, pendente)."""
    return len(cantos) == 3 or (len(cantos) == 4 and convexa(cantos))


def _cortar(R: list, nrm: np.ndarray, c: float) -> list:
    """Sutherland–Hodgman: parte do polígono R com nrm·p ≤ c."""
    out = []
    for k in range(len(R)):
        p, q = R[k], R[(k + 1) % len(R)]
        fp, fq = float(nrm @ p) - c, float(nrm @ q) - c
        if fp <= 0:
            out.append(p)
        if fp * fq < 0:
            out.append(p + (q - p) * (fp / (fp - fq)))
    return out


def _perfil_regiao(R: list, a: np.ndarray, u: np.ndarray, L: float, w: float) -> list:
    """[(s0, s1, q0, q1)] ao longo da borda a + s·u: q = w × a corda da região convexa R perpendicular à borda."""
    if len(R) < 3:
        return []
    v = np.array([-u[1], u[0]])
    S = sorted({min(max(float((p - a) @ u), 0.0), L) for p in R})

    def corda(s):
        ts = []
        for k in range(len(R)):
            p, q = R[k], R[(k + 1) % len(R)]
            sp, sq = float((p - a) @ u), float((q - a) @ u)
            if abs(sq - sp) < 1e-12:                         # lado perpendicular à borda
                if abs(s - sp) <= 1e-9:
                    ts += [float((p - a) @ v), float((q - a) @ v)]
            elif min(sp, sq) - 1e-9 <= s <= max(sp, sq) + 1e-9:
                r = min(max((s - sp) / (sq - sp), 0.0), 1.0)
                ts.append(float((p + (q - p) * r - a) @ v))
        return max(ts) - min(ts) if ts else 0.0
    return [(s0, s1, w * corda(s0), w * corda(s1)) for s0, s1 in zip(S, S[1:]) if s1 - s0 > 1e-9]


def dois_sentidos(cantos, w: float) -> dict:
    """Two way do SAP2000 26 em área convexa não retangular (erros-32, medido em testes/bateria_sap_erros32): no
    triângulo cada borda recebe o triângulo dela com o centroide (1/3 da carga em cada uma, até no obtuso: q linear
    de 0 nas pontas a w·hc no pé do centroide, levado à ponta mais próxima quando cai fora da borda); no
    quadrilátero cada ponto vai para a borda mais próxima (bissetrizes dos cantos — o retângulo de 45° é o caso
    particular): carga em cada ponto da borda = w × a corda da região perpendicular à borda."""
    Q = _local2d(cantos)
    n = len(Q)
    sinal = 1.0 if sum(_cr(Q[k], Q[(k + 1) % n]) for k in range(n)) > 0 else -1.0

    def normal(k):                                            # normal interna da borda k (unitária) e o ponto dela
        d = Q[(k + 1) % n] - Q[k]
        d = d / np.linalg.norm(d)
        return sinal * np.array([-d[1], d[0]]), Q[k]
    perfis = {}
    for k in range(n):
        a, b = Q[k], Q[(k + 1) % n]
        L = float(np.linalg.norm(b - a))
        u = (b - a) / L
        if n == 3:                       # triângulo com o centroide: q de 0 a w·hc (no pé do centroide) e a 0
            c = Q.mean(axis=0) - a
            sc, hc = min(max(float(c @ u), 0.0), L), abs(_cr(u, c))
            perfis[k] = [(s0, s1, w * q0, w * q1) for s0, s1, q0, q1 in ((0.0, sc, 0.0, hc), (sc, L, hc, 0.0))
                         if s1 - s0 > 1e-9]
            continue
        R = [p.copy() for p in Q]
        nk, _ = normal(k)
        for j in range(n):
            if j != k and len(R) >= 3:
                nj, aj = normal(j)
                R = _cortar(R, nk - nj, float(nk @ a - nj @ aj))         # d_k(p) ≤ d_j(p), d = n·(p − a)
        perfis[k] = _perfil_regiao(R, a, u, L, w)
    return perfis
