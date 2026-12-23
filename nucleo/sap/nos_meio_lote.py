"""Filtro em lote para nos_no_meio (rodada 6 de tempo, 23/dez): quais barras PODEM ter um nó no meio.

nos_no_meio testava cada barra com a grade de pontos (células perto do segmento + contas numpy por barra): ~1,2 s
por chamada no andaime de 17 mil barras, duas vezes por F5, para achar uma barra só. Aqui, todas de uma vez: as
células da caixa de cada barra (a caixa alargada de r contém a cápsula inteira, logo todo ponto a ≤ r dela), os
pontos dessas células por chave inteira ordenada e o mesmo teste (distância ao eixo ≤ tol, tol < s < L − tol) com
uma folga de ~10⁻⁹ das coordenadas. É um SUPERCONJUNTO: a barra marcada segue para a conta exata de sempre
(nos_no_meio), a não marcada não teria nó nenhum — o resultado é o mesmo bit a bit (testes/test_tempo_nos_no_meio).
"""
from __future__ import annotations

import numpy as np

from nucleo.esboco_modelo.grade import limites_celulas

CAIXA_MAX = 64            # células na caixa da barra; acima disso (barra longa e inclinada) vai direto à conta exata


def comprimentos(A, B) -> np.ndarray:
    """|B − A| de cada barra: √(((0 + d₀²) + d₁²) + d₂²), a soma do produto escalar que np.linalg.norm usa num
    vetor — o mesmo valor bit a bit, sem 17 mil chamadas (nucleo.grafico.comprimentos faz o mesmo para m.barras)."""
    d = (np.asarray(B, float) - np.asarray(A, float)).reshape(-1, 3)
    return np.sqrt(((0.0 + d[:, 0] * d[:, 0]) + d[:, 1] * d[:, 1]) + d[:, 2] * d[:, 2])


def comprimentos_barras(m, barras=None) -> list[float]:
    """[float(np.linalg.norm(xj − xi)) de cada barra] (todas, na ordem de m.barras, sem barras) numa conta só
    (comprimentos): a árvore e as resultantes do peso próprio faziam 17 mil np.linalg.norm (rodada 7 de tempo)."""
    bs = list(m.barras.values()) if barras is None else [m.barras[f] for f in barras]
    if not bs:
        return []
    J = m.juntas
    return comprimentos([J[b["i"]] for b in bs], [J[b["j"]] for b in bs]).tolist()


def barras_suspeitas(P, A, B, h: float, tol: float, r: float) -> np.ndarray:
    """bool por barra (pontas A[k], B[k]): True = pode haver ponto de P a ≤ tol do eixo, longe das pontas."""
    P = np.asarray(P, float).reshape(-1, 3)
    A = np.asarray(A, float).reshape(-1, 3)
    B = np.asarray(B, float).reshape(-1, 3)
    n_b = len(A)
    if not n_b or not len(P):
        return np.zeros(n_b, bool)
    lo, hi = limites_celulas(A, B, h, r)
    nn = hi - lo + 1
    n = np.prod(nn, axis=1)
    susp = n > CAIXA_MAX
    CP = np.floor(P / h).astype(np.int64)
    mn = np.minimum(CP.min(0), lo.min(0))
    D = np.maximum(CP.max(0), hi.max(0)) - mn + 1
    if float(D[0]) * float(D[1]) * float(D[2]) > 2.0 ** 62:      # chave não cabe em int64: tudo na conta exata
        return np.ones(n_b, bool)

    def chave(c):
        return ((c[:, 0] - mn[0]) * D[1] + (c[:, 1] - mn[1])) * D[2] + (c[:, 2] - mn[2])
    ordem = np.argsort(chave(CP), kind="stable")
    kp = chave(CP)[ordem]
    pq = np.flatnonzero(~susp)
    rep = n[pq]
    barra = np.repeat(pq, rep)
    t = np.arange(len(barra)) - np.repeat(np.cumsum(rep) - rep, rep)
    ny, nz = nn[barra, 1], nn[barra, 2]
    cel = lo[barra] + np.stack([t // (ny * nz), (t // nz) % ny, t % nz], axis=1)
    kc = chave(cel)
    ini = np.searchsorted(kp, kc, "left")
    cnt = np.searchsorted(kp, kc, "right") - ini
    pb = np.repeat(barra, cnt)
    pp = ordem[np.repeat(ini, cnt) + np.arange(int(cnt.sum())) - np.repeat(np.cumsum(cnt) - cnt, cnt)]
    with np.errstate(divide="ignore", invalid="ignore"):
        V = B - A
        L = np.sqrt(np.einsum("ij,ij->i", V, V))
        U = V / L[:, None]
        d = P[pp] - A[pb]
        s = np.einsum("ij,ij->i", d, U[pb])
        q = d - s[:, None] * U[pb]
        dist = np.sqrt(np.einsum("ij,ij->i", q, q))
    folga = 1e-9 * (1.0 + float(max(np.abs(P).max(), np.abs(A).max(), np.abs(B).max())))
    ok = (dist <= tol + folga) & (s > tol - folga) & (s < L[pb] - tol + folga)
    susp[pb[ok]] = True
    return susp
