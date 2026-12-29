"""Comprimento de corte das peças da lista de detalhamento, como a lista de corte do SOLIDWORKS: a peça é aparada na
face da peça em que ela chega (o banzo, o pilar), pela geometria das duas seções — não vai até o nó (eixo).

Em cada ponta de uma peça (nó onde ela termina), as peças "limite" são as que passam pelo nó (o banzo contínuo, o
pilar) e as que também terminam ali mas são maiores (seção mais alta; empate em esquadro: a mais vertical — o pilar
fica, a viga apara). Peças colineares (emenda de topo) não aparam. Cada fibra do contorno externo da peça (vértices do
contorno, no plano da seção) corre do corpo da peça para o nó; a ponta dela fica onde ela sai do sólido do limite
(contorno convexo da seção do limite, prisma ao longo do eixo dele); a que passa ao lado do limite para no plano
da face virada para a peça, prolongado (o corte plano do Aparar do SOLIDWORKS). O recorte da ponta é o da fibra MAIS
LONGA (menor recuo: o comprimento total da peça cortada, como o SOLIDWORKS dá). Vários limites: vale o mais
distante do nó (a face que a peça encontra primeiro).

Só o detalhamento usa (opção "eixo" do estado volta ao comprimento entre nós); a Lista de material das outras abas
continua com o comprimento do eixo."""
from __future__ import annotations

import numpy as np

MAX_FIBRAS = 32                        # vértices do contorno usados como fibras (tubo: 24)
COLINEAR = 0.995                       # |cos| acima disto: emenda de topo, não apara
TOL_TAM = 0.5                          # mm: seções com altura a menos disto empatam
ESQUADRO = 0.1                         # |cos| abaixo disto: em esquadro (empate decidido pela vertical)


def _casco(P: np.ndarray) -> np.ndarray:
    """Contorno convexo (anti-horário) de pontos 2D."""
    P = np.unique(np.round(np.asarray(P, float), 6), axis=0)
    if len(P) < 3:
        return P

    def lado(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    baixo, cima = [], []
    for p in P:
        while len(baixo) >= 2 and lado(baixo[-2], baixo[-1], p) <= 0:
            baixo.pop()
        baixo.append(p)
    for p in P[::-1]:
        while len(cima) >= 2 and lado(cima[-2], cima[-1], p) <= 0:
            cima.pop()
        cima.append(p)
    return np.array(baixo[:-1] + cima[:-1])


class _Secoes:
    """Contorno externo de cada (seção, ponto de inserção) no plano (a3, a2) em volta do eixo: casco, semiplanos
    (normais e distâncias) e fibras — calculado uma vez por seção."""

    def __init__(self, m):
        self.m, self.cache = m, {}

    def chave(self, f) -> tuple:
        b = self.m.barras[f]
        return b.get("secao"), int(b.get("cardinal", 10) or 10)

    def __call__(self, f):
        k = self.chave(f)
        if k not in self.cache:
            from nucleo.perfil_3d import aneis_locais
            rs, c = aneis_locais(self.m.secoes[k[0]], k[1])
            H = _casco(np.asarray(rs[0], float) + c)
            E = np.roll(H, -1, axis=0) - H
            N = np.column_stack([E[:, 1], -E[:, 0]])                # normal para fora (casco anti-horário)
            N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
            fib = H[np.linspace(0, len(H) - 1, min(len(H), MAX_FIBRAS)).astype(int)]
            ext = H.max(axis=0) - H.min(axis=0) if len(H) else np.zeros(2)
            self.cache[k] = (N, np.einsum("ij,ij->i", N, H), fib, float(max(ext)) if len(H) else 0.0)
        return self.cache[k]


def eixos(m, fs) -> dict:
    """{barra: (x1, e2, e3)} — os eixos locais de perfil_3d.eixos_barra (SAP2000), em lote."""
    from nucleo.sap.constantes import SENO_VERTICAL
    fs = list(fs)
    if not fs:
        return {}
    J = np.array([[m.juntas[m.barras[f]["i"]], m.juntas[m.barras[f]["j"]]] for f in fs], float)
    x1 = J[:, 1] - J[:, 0]
    x1 /= np.maximum(np.linalg.norm(x1, axis=1, keepdims=True), 1e-12)
    vert = np.hypot(x1[:, 0], x1[:, 1]) < SENO_VERTICAL
    e2 = np.where(vert[:, None], [1.0, 0.0, 0.0], np.array([0.0, 0.0, 1.0]) - x1[:, 2:3] * x1)
    e2 /= np.maximum(np.linalg.norm(e2, axis=1, keepdims=True), 1e-12)
    e3 = np.cross(x1, e2)
    a = np.radians([float(m.barras[f].get("ang", 0.0) or 0.0) for f in fs])[:, None]
    e2, e3 = np.cos(a) * e2 + np.sin(a) * e3, -np.sin(a) * e2 + np.cos(a) * e3
    return {f: (x1[k], e2[k], e3[k]) for k, f in enumerate(fs)}


def recuo(fibras: np.ndarray, u: np.ndarray, N: np.ndarray, h: np.ndarray) -> float:
    """Recuo (mm, ≥ 0) da ponta: fibras = pontos (k × 2) da peça no plano da seção do limite (relativos ao eixo dele),
    u = direção da peça (do nó para dentro dela) no mesmo plano; N, h = semiplanos do limite (N·x ≤ h dentro). A
    fibra que atravessa o limite termina onde sai dele (min sobre as faces de frente); a que passa ao lado, no plano
    da face virada para a peça, prolongado (corte plano do SOLIDWORKS). A ponta é a da fibra mais longa (menor s)."""
    return float(recuo_lote(np.asarray(fibras, float)[None], np.asarray(u, float)[None], N, h)[0])


def recuo_lote(F: np.ndarray, U: np.ndarray, N: np.ndarray, h: np.ndarray) -> np.ndarray:
    """recuo de M pontas de uma vez (mesma seção de peça e de limite): F (M × k × 2), U (M × 2) → (M,)."""
    if not F.shape[1] or not len(N):
        return np.zeros(len(F))
    nu = U @ N.T                                                     # (M, j)
    folga = h[None, None, :] - F @ N.T                               # (M, k, j): h − N·q0
    with np.errstate(divide="ignore", invalid="ignore"):
        s = folga / nu[:, None, :]
    frente, tras = (nu > 1e-9)[:, None, :], (nu < -1e-9)[:, None, :]
    s_sai = np.where(frente, s, np.inf).min(axis=2)                  # (M, k)
    s_ent = np.where(tras, s, -np.inf).max(axis=2)
    paralelas_fora = (~frente & ~tras & (folga < 0)).any(axis=2)
    toca = (s_ent <= s_sai) & ~paralelas_fora & np.isfinite(s_sai)
    jf = np.argmax(nu, axis=1)                                       # face virada para a peça
    plano = np.take_along_axis(s, np.broadcast_to(jf[:, None, None], s.shape[:2] + (1,)), axis=2)[:, :, 0]
    sk = np.where(toca, s_sai, plano)
    out = np.maximum(sk.min(axis=1), 0.0)
    return np.where(nu.max(axis=1) > 1e-9, np.nan_to_num(out, posinf=0.0), 0.0)


def recuos(m, pecas: list[list[int]]) -> list[float]:
    """Recuo total (mm: soma das 2 pontas) de cada peça (lista de barras alinhadas, nucleo/lista_material.pecas)."""
    sec = _Secoes(m)
    nos: dict = {}                                                   # nó → [(peça, barra, ponta?)]
    pontas = []
    for k, g in enumerate(pecas):
        cont: dict = {}
        for f in g:
            for n in (m.barras[f]["i"], m.barras[f]["j"]):
                cont[n] = cont.get(n, 0) + 1
        for f in g:
            for n, o in ((m.barras[f]["i"], m.barras[f]["j"]), (m.barras[f]["j"], m.barras[f]["i"])):
                nos.setdefault(n, []).append((k, f, cont[n] == 1))
                if cont[n] == 1:
                    pontas.append((k, n, o, f))
    tam = [sec(g[0])[3] for g in pecas]
    ex = eixos(m, (f for g in pecas for f in g))
    if not pontas:
        return [0.0] * len(pecas)
    X = np.array([m.juntas[n] for _k, n, _o, _f in pontas], float)
    U = np.array([m.juntas[o] for _k, _n, o, _f in pontas], float) - X
    U /= np.maximum(np.linalg.norm(U, axis=1, keepdims=True), 1e-12)   # do nó para dentro da peça
    lotes: dict = {}                                                 # (seção da peça, do limite) → pares
    for e, (k, n, _o, f) in enumerate(pontas):
        u = U[e]
        kp = sec.chave(f)
        for q, fq, ponta_q in nos.get(n, ()):
            if q == k:
                continue
            x1q = ex[fq][0]
            if abs(float(u @ x1q)) > COLINEAR or (ponta_q and not _ganha(tam[q], x1q, tam[k], u)):
                continue
            lotes.setdefault((kp, sec.chave(fq)), []).append((e, f, fq))
    por_ponta = np.zeros(len(pontas))
    for pares in lotes.values():
        es = [p[0] for p in pares]
        fib = sec(pares[0][1])[2]                                    # (k × 2): a3, a2 da peça
        E2 = np.array([ex[p[1]][1] for p in pares])
        E3 = np.array([ex[p[1]][2] for p in pares])
        off = fib[None, :, :1] * E3[:, None, :] + fib[None, :, 1:2] * E2[:, None, :]   # (M, k, 3) em volta do nó
        B = np.stack([np.column_stack([ex[p[2]][2], ex[p[2]][1]]) for p in pares])   # 3D → plano do limite
        Nq, hq = sec(pares[0][2])[:2]
        r = recuo_lote(np.einsum("mki,mij->mkj", off, B), np.einsum("mi,mij->mj", U[es], B), Nq, hq)
        np.maximum.at(por_ponta, es, r)                              # vários limites: o mais distante do nó
    out = [0.0] * len(pecas)
    for e, (k, *_r) in enumerate(pontas):
        out[k] += float(por_ponta[e])
    return out


def _ganha(tam_q: float, dir_q, tam_p: float, dir_p) -> bool:
    """O limite que também termina no nó só apara a peça se é maior; empate, só em esquadro (pilar e viga num canto:
    o mais vertical fica) — diagonais e emendas que só se encontram não aparam uma na outra."""
    if abs(tam_q - tam_p) > TOL_TAM:
        return tam_q > tam_p
    return abs(float(dir_q @ dir_p)) < ESQUADRO and abs(float(dir_q[2])) > abs(float(dir_p[2])) + 0.1
