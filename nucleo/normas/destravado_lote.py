"""Partes em lote dos comprimentos destravados (nucleo.normas.destravado, Tempo r60).

direcoes: direção unitária e comprimento de cada barra com UMA norma por barra (np.linalg.norm, a mesma conta de
antes, que fazia duas). travados: os nós travados de todos os membros de uma vez — os produtos escalares das peças
que chegam a cada nó com a direção do membro e com os eixos 2 e 3 em lote (einsum); os que caem perto dos limites
(ALINHADO, SENO_MIN) são refeitos com o produto de antes (`dg @ d`, um por vez), para que a decisão seja a mesma
bit a bit da conta barra a barra.
"""
from __future__ import annotations

import numpy as np

PERTO = 1e-9                # |produto| a menos disso do limite: refeito como antes (o lote erra ~1e-16)


def direcoes(J: dict, barras: dict) -> tuple[np.ndarray, list[float]]:
    """(D, comp): D (n, 3) = (xj − xi)/‖xj − xi‖ (a própria diferença se o comprimento é 0) e comp[k] = ‖xj − xi‖."""
    n = len(barras)
    if not n:
        return np.zeros((0, 3)), []
    PI = np.array([np.asarray(J[b["i"]], float) for b in barras.values()], float)
    PJ = np.array([np.asarray(J[b["j"]], float) for b in barras.values()], float)
    V = PJ - PI
    N = np.array([np.linalg.norm(v) for v in V], float)
    D = V.copy()
    ok = N > 0
    D[ok] = V[ok] / N[ok, None]
    return D, N.tolist()


def travados(membros: list, nos: dict, D: np.ndarray, restr: dict, alinhado: float, seno_min: float) -> list:
    """[(tx, ty)] por membro: posições (0 = 1º nó) dos nós travados na direção e2 (tx) e e3 (ty) do membro.
    membros = [(k0, cadeia [(barra, nó i, nó j)], juntas, (x1, e2, e3))]; nos = {nó: [(barra, ±1)]}."""
    if not membros:
        return []
    idx = {no: i for i, no in enumerate(nos)}
    deg = np.fromiter((len(v) for v in nos.values()), np.int64, len(nos))
    ini = np.zeros(len(nos) + 1, np.int64)
    np.cumsum(deg, out=ini[1:])
    G_all = np.fromiter((g for v in nos.values() for g, _ in v), np.int64, int(ini[-1]))
    S_all = np.fromiter((s for v in nos.values() for _, s in v), float, int(ini[-1]))
    memb_de = np.empty(len(D), np.int64)
    for m, (_, cadeia, _, _) in enumerate(membros):
        for c in cadeia:
            memb_de[c[0]] = m
    nj = [len(m[2]) for m in membros]
    slot_no = np.fromiter((idx[no] for m in membros for no in m[2]), np.int64, sum(nj))
    slot_m = np.repeat(np.arange(len(membros)), nj)
    ds = deg[slot_no]
    row_slot = np.repeat(np.arange(len(slot_no)), ds)
    pri = np.zeros(len(slot_no) + 1, np.int64)
    np.cumsum(ds, out=pri[1:])
    row = ini[slot_no][row_slot] + (np.arange(int(pri[-1])) - pri[:-1][row_slot])
    G, S = G_all[row], S_all[row]
    row_m = slot_m[row_slot]
    d1 = D[[m[0] for m in membros]]
    E2 = np.array([np.asarray(m[3][1], float) for m in membros], float).reshape(-1, 3)
    E3 = np.array([np.asarray(m[3][2], float) for m in membros], float).reshape(-1, 3)
    DG = S[:, None] * D[G]
    a1 = np.abs(np.einsum("ij,ij->i", DG, d1[row_m]))
    a2 = np.abs(np.einsum("ij,ij->i", DG, E2[row_m]))
    a3 = np.abs(np.einsum("ij,ij->i", DG, E3[row_m]))
    perto = ((np.abs(a1 - alinhado) < PERTO) | (np.abs(a2 - seno_min) < PERTO) | (np.abs(a3 - seno_min) < PERTO) |
             ~np.isfinite(a1) | ~np.isfinite(a2) | ~np.isfinite(a3))
    for r in np.flatnonzero(perto).tolist():           # perto do limite: o produto de antes, um por vez
        g, m = int(G[r]), int(row_m[r])
        dg = D[g] if S[r] > 0 else -D[g]
        a1[r] = abs(float(dg @ D[membros[m][0]]))
        a2[r] = abs(float(dg @ membros[m][3][1]))
        a3[r] = abs(float(dg @ membros[m][3][2]))
    livre = (memb_de[G] != row_m) & ~(a1 >= alinhado)
    tr2 = np.bincount(row_slot[livre & (a2 >= seno_min)], minlength=len(slot_no)) > 0
    tr3 = np.bincount(row_slot[livre & (a3 >= seno_min)], minlength=len(slot_no)) > 0
    if restr:
        nos_l = list(nos)
        for s in np.flatnonzero([nos_l[i] in restr for i in slot_no.tolist()]).tolist():
            r = restr[nos_l[int(slot_no[s])]]
            _, e2, e3 = membros[int(slot_m[s])][3]
            tr2[s] |= any(r[k] and abs(e2[k]) >= seno_min for k in range(3))
            tr3[s] |= any(r[k] and abs(e3[k]) >= seno_min for k in range(3))
    pri_m = np.zeros(len(membros) + 1, np.int64)
    np.cumsum(nj, out=pri_m[1:])
    out = []
    for tr in (tr2, tr3):
        f = np.flatnonzero(tr)
        cortes = np.searchsorted(f, pri_m)
        out.append([(f[cortes[m]:cortes[m + 1]] - pri_m[m]).tolist() for m in range(len(membros))])
    return list(zip(*out))
