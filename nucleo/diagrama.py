"""Diagrama de esforços como o SAP2000 (Display › Show Forces/Stresses › Frames: "Fill diagram"): cada barra vira
uma faixa preenchida a partir do eixo, com a largura proporcional ao esforço em cada estação, pintada pelo valor
(09/dez: "no sap ao analisar um perfil ele mostra de forma diferente o momento fletor e força cortante").

Planos e lados (convenção do SAP2000, CSI Analysis Reference 7.22):
- P, V2, T e M3 no plano 1-2; V3 e M2 no plano 1-3;
- momentos do lado TRACIONADO: M3 > 0 comprime a face +2 → desenhado para −2; M2 > 0 comprime a face +3 → para −3;
- P, V2, V3, T: valor positivo para o lado + do eixo do plano.
Saída sem dependência de tela: pontos (n, 3), faces no formato do VTK [3, a, b, c, …] e o valor em cada ponto.
"""
from __future__ import annotations

import numpy as np

PLANO = {"P": (2, 1.0), "V2": (2, 1.0), "T": (2, 1.0), "M3": (2, -1.0), "V3": (3, 1.0), "M2": (3, -1.0)}


def estacoes_por_barra(linhas: list[dict], comp: str) -> dict:
    """{barra: [(x mm, valor)]} na ordem das estações (as duplicadas por carga concentrada ficam as duas)."""
    out: dict = {}
    for r in linhas:
        out.setdefault(int(r["Frame"]), []).append((float(r["Station"]), float(r[comp])))
    return out


def faixa(base_i, u, w, est: list[tuple[float, float]], escala: float):
    """Faixa de uma barra: base no eixo (ponto I + x·u), ponta em base + valor·escala·w. Troca de sinal entre duas
    estações: corta no zero (dois triângulos), como o SAP."""
    pts, faces, vals = [], [], []

    def ponto(p, v):
        pts.append(p)
        vals.append(v)
        return len(pts) - 1

    for (x0, v0), (x1, v1) in zip(est[:-1], est[1:]):
        b0, b1 = base_i + x0 * u, base_i + x1 * u
        if abs(x1 - x0) < 1e-9:                                  # salto (carga concentrada): só a linha vertical
            continue
        if v0 * v1 < 0:                                          # cruza o zero
            xz = x0 + (x1 - x0) * v0 / (v0 - v1)
            bz = base_i + xz * u
            a, b, c = ponto(b0, v0), ponto(b0 + v0 * escala * w, v0), ponto(bz, 0.0)
            faces += [3, a, b, c]
            a, b, c = ponto(bz, 0.0), ponto(b1 + v1 * escala * w, v1), ponto(b1, v1)
            faces += [3, a, b, c]
            continue
        a, b = ponto(b0, v0), ponto(b1, v1)
        c, d = ponto(b1 + v1 * escala * w, v1), ponto(b0 + v0 * escala * w, v0)
        faces += [3, a, b, c, 3, a, c, d]
    return pts, faces, vals


def diagrama(m, linhas: list[dict], comp: str, tamanho: float, fracao: float = 0.08):
    """Diagrama de todas as barras: (pontos, faces, valores, extremos). A maior |esforço| vira fracao × tamanho do
    modelo (mm). extremos = [(ponto da ponta, valor, barra)] do máximo e do mínimo de cada barra (rótulos)."""
    if comp not in PLANO:
        raise ValueError(f"esforço '{comp}' sem diagrama")
    por = estacoes_por_barra(linhas, comp)
    vmax = max((abs(v) for est in por.values() for _, v in est), default=0.0)
    escala = fracao * tamanho / vmax if vmax > 0 else 0.0
    eixo, lado = PLANO[comp]
    ext = []
    from nucleo.sap.eixos_lote import eixos_sap_lote
    fs = [f for f, est in sorted(por.items()) if f in m.barras and len(est) >= 2]
    X1, E2, E3 = eixos_sap_lote(m, fs)        # = m.eixos_sap(f) barra a barra (SAP2000: no U, 2 e 3 invertidos)
    W = lado * (E2 if eixo == 2 else E3)
    B = np.array([m.juntas[m.barras[f]["i"]] for f in fs], float).reshape(-1, 3)
    lim = 0.05 * vmax
    for ib, f in enumerate(fs):                # máximo e mínimo de cada barra, na ordem do conjunto (como antes)
        est = por[f]
        for x, v in {max(est, key=_valor), min(est, key=_valor)}:
            if abs(v) > lim:
                ext.append((ib, x, v, f))
    if ext:                                    # ponta = (I + x·u) + (v·escala)·w, a conta de antes, em lote
        ib, x, v = (np.array(c) for c in list(zip(*ext))[:3])
        pts = B[ib] + x[:, None] * X1[ib] + (v * escala)[:, None] * W[ib]
        ext = [(p, e[2], e[3]) for p, e in zip(pts, ext)]
    return faixas_lote(B, X1, W, [por[f] for f in fs], escala) + (ext,)


def _valor(t):
    return t[1]


def eixos_barras(m, fs: list) -> tuple:
    """(X1, E2, E3, B) das barras fs: eixos do SAP2000 (eixos_sap_lote) e o ponto I — só dependem do modelo."""
    from nucleo.sap.eixos_lote import eixos_sap_lote
    X1, E2, E3 = eixos_sap_lote(m, fs)        # = m.eixos_sap(f) barra a barra (SAP2000: no U, 2 e 3 invertidos)
    return X1, E2, E3, np.array([m.juntas[m.barras[f]["i"]] for f in fs], float).reshape(-1, 3)


def diagrama_colunas(m, frames, xs, vs, comp: str, tamanho: float, fracao: float = 0.08, eixos=None):
    """diagrama() com a tabela em colunas (barra, estação e o esforço de cada linha, na ordem da tabela) — Tempo
    r60: sem as ~50 mil linhas em dict, o dict por barra nem o max/min do Python por barra (andaime de 11 mil
    barras: ~130 → ~40 ms por combinação nova). O mesmo resultado bit a bit (valores não finitos: pela conta de
    antes). eixos(fs) = eixos_barras(m, fs) (a vista o guarda por versão do modelo)."""
    if comp not in PLANO:
        raise ValueError(f"esforço '{comp}' sem diagrama")
    fr = np.asarray(frames, np.int64)
    xs, vs = np.asarray(xs, float), np.asarray(vs, float)
    if not np.all(np.isfinite(vs)) or not np.all(np.isfinite(xs)):
        linhas = [{"Frame": f, "Station": x, comp: v} for f, x, v in zip(fr.tolist(), xs.tolist(), vs.tolist())]
        return diagrama(m, linhas, comp, tamanho, fracao)
    o = np.argsort(fr, kind="stable")                  # estações de cada barra na ordem da tabela
    fr, xs, vs = fr[o], xs[o], vs[o]
    vmax = float(np.abs(vs).max()) if len(vs) else 0.0
    escala = fracao * tamanho / vmax if vmax > 0 else 0.0
    eixo, lado = PLANO[comp]
    uni, ini, cont = np.unique(fr, return_index=True, return_counts=True)
    sel = np.array([c >= 2 and f in m.barras for f, c in zip(uni.tolist(), cont.tolist())], bool).reshape(-1)
    uni, ini, cont = uni[sel], ini[sel], cont[sel]
    fs = uni.tolist()
    X1, E2, E3, B = (eixos or (lambda fs: eixos_barras(m, fs)))(fs)
    W = lado * (E2 if eixo == 2 else E3)
    linha = np.concatenate([np.arange(a, a + c) for a, c in zip(ini.tolist(), cont.tolist())]) if fs else \
        np.zeros(0, np.int64)
    xg, vg = xs[linha], vs[linha]
    ext = []
    if fs:
        g0 = np.r_[0, np.cumsum(cont)[:-1]]
        grupo = np.repeat(np.arange(len(fs)), cont)
        pos = np.arange(len(vg))
        big = len(vg)
        imax = np.minimum.reduceat(np.where(vg == np.maximum.reduceat(vg, g0)[grupo], pos, big), g0)
        imin = np.minimum.reduceat(np.where(vg == np.minimum.reduceat(vg, g0)[grupo], pos, big), g0)
        lim = 0.05 * vmax
        xl, vl = xg.tolist(), vg.tolist()
        for ib, a, b in zip(range(len(fs)), imax.tolist(), imin.tolist()):   # o 1º máximo e o 1º mínimo, como
            if abs(vl[a]) > lim or abs(vl[b]) > lim:                          # max/min do Python, num set
                for x, v in {(xl[a], vl[a]), (xl[b], vl[b])}:
                    if abs(v) > lim:
                        ext.append((ib, x, v, fs[ib]))
    if ext:
        ib, x, v = (np.array(c) for c in list(zip(*ext))[:3])
        pts = B[ib] + x[:, None] * X1[ib] + (v * escala)[:, None] * W[ib]
        ext = [(p, e[2], e[3]) for p, e in zip(pts, ext)]
    return _faixas(B, X1, W, cont, xg, vg, escala) + (ext,)


def faixas_lote(B, U, W, ests: list, escala: float) -> tuple:
    """faixa() de todas as barras de uma vez (rodada 6 de tempo, 23/dez: ~0,6 s por desenho de esforço no andaime
    de 17 mil barras): (pontos, faces VTK, valores) iguais aos da faixa de cada barra em sequência — as mesmas
    contas por linha (base + x·u, base + (v·escala)·w, o zero xz = x0 + (x1 − x0)·v0 / (v0 − v1)), os pontos de cada
    trecho na ordem de faixa() e os índices das faces somados ao nº de pontos antes (testes/test_tempo_diagrama_lote).
    B, U, W: (barras, 3) ponto I, eixo 1 e direção da faixa; ests: [(x, valor)] de cada barra (≥ 2)."""
    n_est = np.array([len(e) for e in ests], int)
    xs = np.array([x for e in ests for x, _ in e], float)
    vs = np.array([v for e in ests for _, v in e], float)
    return _faixas(B, U, W, n_est, xs, vs, escala)


def _faixas(B, U, W, n_est, xs, vs, escala: float) -> tuple:
    """faixas_lote com as estações já em arrays: n_est por barra, xs e vs de todas em sequência (r60)."""
    barra = np.repeat(np.arange(len(n_est)), n_est)
    s = np.flatnonzero(barra[:-1] == barra[1:]) if len(barra) > 1 else np.zeros(0, int)
    x0, x1, v0, v1, b = xs[s], xs[s + 1], vs[s], vs[s + 1], barra[s]
    ok = ~(np.abs(x1 - x0) < 1e-9)                       # salto (carga concentrada): só a linha vertical
    x0, x1, v0, v1, b = x0[ok], x1[ok], v0[ok], v1[ok], b[ok]
    cruza = v0 * v1 < 0
    npt = np.where(cruza, 6, 4)
    p = np.cumsum(npt) - npt                             # 1º ponto de cada trecho
    base, u, w = B[b], U[b], W[b]
    b0, b1 = base + x0[:, None] * u, base + x1[:, None] * u
    t0, t1 = b0 + (v0 * escala)[:, None] * w, b1 + (v1 * escala)[:, None] * w
    P = np.zeros((int(npt.sum()), 3))
    V = np.zeros(len(P))
    n, c = np.flatnonzero(~cruza), np.flatnonzero(cruza)
    for k, (pt, val) in enumerate(((b0, v0), (b1, v1), (t1, v1), (t0, v0))):     # retângulo: a, b, c, d
        P[p[n] + k], V[p[n] + k] = pt[n], val[n]
    if len(c):
        with np.errstate(divide="ignore", invalid="ignore"):
            xz = x0[c] + (x1[c] - x0[c]) * v0[c] / (v0[c] - v1[c])
        bz = base[c] + xz[:, None] * u[c]
        zero = np.zeros(len(c))
        for k, (pt, val) in enumerate(((b0[c], v0[c]), (t0[c], v0[c]), (bz, zero), (bz, zero), (t1[c], v1[c]),
                                       (b1[c], v1[c]))):
            P[p[c] + k], V[p[c] + k] = pt, val
    F = np.empty((len(p), 8), int)
    F[:, 0] = F[:, 4] = 3
    F[:, 1], F[:, 2], F[:, 3] = p, p + 1, p + 2
    F[:, 5] = np.where(cruza, p + 3, p)
    F[:, 6] = np.where(cruza, p + 4, p + 2)
    F[:, 7] = np.where(cruza, p + 5, p + 3)
    return P, F.reshape(-1).astype(int), V


def contorno(F, n_pontos: int):
    """Linhas (formato VTK [2, a, b, …]) do contorno das faixas de faixas_lote/diagrama_elementos — as arestas de
    borda que o extract_feature_edges(boundary_edges=True) do VTK acha (tempo-58: ~1/4 de cada desenho de esforço
    no andaime), sem a busca de vizinhos: as faixas vêm em pares de triângulos sem pontos em comum entre os pares;
    retângulo (a, b, c) + (a, c, d) → ab, bc, cd, da (a diagonal ac é interna); cruzando o zero, dois triângulos
    soltos → as 6 arestas. Os mesmos segmentos (o VTK junta os pontos repetidos; aqui ficam os da malha) — a figura
    é a mesma, pixel a pixel (teste). None = F fora desse formato (quem chama usa o VTK)."""
    F = np.asarray(F)
    if not len(F) or len(F) % 8:
        return None
    T = F.reshape(-1, 4)
    if not (T[:, 0] == 3).all():
        return None
    t1, t2 = T[0::2, 1:], T[1::2, 1:]
    ret = (t2[:, 0] == t1[:, 0]) & (t2[:, 1] == t1[:, 2])
    r, c = np.flatnonzero(ret), np.flatnonzero(~ret)
    usados = np.concatenate([t1[r].ravel(), t2[r, 2], t1[c].ravel(), t2[c].ravel()])
    if len(usados) != n_pontos or usados.min() < 0 or usados.max() >= n_pontos \
            or (np.bincount(usados, minlength=n_pontos) != 1).any():
        return None                                       # algum ponto em dois pares: arestas vizinhas (VTK)
    pares = [t1[r][:, [0, 1]], t1[r][:, [1, 2]], t2[r][:, [1, 2]], t2[r][:, [2, 0]]]
    pares += [t[c][:, [i, j]] for t in (t1, t2) for i, j in ((0, 1), (1, 2), (2, 0))]
    e = np.concatenate(pares)
    return np.column_stack([np.full(len(e), 2), e]).ravel().astype(int)


def _eixos2(m, barras, k) -> dict:
    """{barra: eixo 2 (ou None)} das barras dos trechos k: todas de uma vez (eixos_lote, igual bit a bit a m.eixos;
    rodada 6 de tempo: ~0,3 s por desenho no andaime de 17 mil barras); a que der erro sozinha fica sem eixos, como
    antes."""
    if barras is None:
        return {}
    fs = list(dict.fromkeys(int(f) for f in np.asarray(barras)[k].tolist()))
    ok = [f for f in fs if f in m.barras]
    out: dict = dict.fromkeys(fs)
    try:
        from nucleo.sap.eixos_lote import eixos_lote
        out.update(zip(ok, eixos_lote(m, ok)[1]))
    except Exception:  # noqa: BLE001 — barra com dado ruim: uma a uma, como antes
        for f in ok:
            try:
                out[f] = m.eixos(f)[1]
            except Exception:  # noqa: BLE001
                out[f] = None
    return out


def _direcoes(U, cache: dict, chaves) -> np.ndarray:
    """Direção da faixa de cada trecho: o eixo 2 da barra (cache) ou, sem eixos, uma perpendicular qualquer —
    u × z (ou x, se u quase vertical) / |·|, em lote com as contas de np.cross e np.linalg.norm de um vetor (soma
    ((0 + w0²) + w1²) + w2², a do produto escalar; 23/dez, testes/test_tempo_diagrama_lote)."""
    ws = [cache.get(int(f)) for f in chaves] if chaves is not None else [None] * len(U)
    W = np.empty_like(U)
    tem = np.array([w is not None for w in ws], bool).reshape(-1)
    if tem.any():
        W[tem] = np.array([w for w in ws if w is not None], float).reshape(-1, 3)
    j = np.flatnonzero(~tem)
    if len(j):
        u = U[j]
        w = np.where((np.abs(u[:, 2]) < 0.99)[:, None], np.cross(u, [0, 0, 1.0]), np.array([1.0, 0, 0]))
        n = np.sqrt(((0.0 + w[:, 0] * w[:, 0]) + w[:, 1] * w[:, 1]) + w[:, 2] * w[:, 2])
        W[j] = w / n[:, None]
    return W


def geometria_elementos(m, pontos, elementos, barras):
    """A parte de diagrama_elementos que só depende da geometria (Tempo r60: guardada pela vista por versão do modelo
    — interface.janela.diagrama_vista; trocar a combinação ou selecionar uma barra não refaz eixos e direções):
    (k = trechos com comprimento, W = direção da faixa, b0, b1 = pontas, F = faces) ou None sem trechos."""
    P0 = np.asarray(pontos, float)
    E = np.asarray(elementos, int)
    if not len(E):
        return None
    # em lote (23/dez: ~0,5 s por desenho no andaime de 37 mil elementos): cada trecho tem o mesmo valor nas duas
    # pontas, então faixa() dá sempre o retângulo b0, b1, b1 + v·e·w, b0 + v·e·w — as mesmas contas, por linha
    A, B = E[:, 0], E[:, 1]
    U = P0[B] - P0[A]
    L = np.linalg.norm(U, axis=1)
    ok = L >= 1e-9
    k = np.flatnonzero(ok)
    U = U[k] / L[k][:, None]
    W = _direcoes(U, _eixos2(m, barras, k), np.asarray(barras)[k].tolist() if barras is not None else None)
    base = P0[A[k]]
    b0, b1 = base + 0.0 * U, base + L[k][:, None] * U
    n0 = 4 * np.arange(len(k))[:, None]
    F = (np.array([3, 0, 1, 2, 3, 0, 2, 3])[None, :] + n0 * np.array([0, 1, 1, 1, 0, 1, 1, 1])[None, :]).ravel()
    return k, W, b0, b1, F.astype(int)


def diagrama_elementos(m, pontos, elementos, valores, barras, tamanho: float, fracao: float = 0.08, geo=None):
    """Diagrama preenchido de um resultado por trecho de barra (tensão, deslocamento…), como o "Frame stresses" do
    SAP2000 em modo diagrama: em cada trecho, faixa no plano 1-2 da barra com altura proporcional ao valor (sinal
    mantido). Devolve (pontos, faces, valores). geo = geometria_elementos(m, pontos, elementos, barras) já feita."""
    v = np.asarray(valores, float)
    vmax = float(np.max(np.abs(v))) if len(v) else 0.0
    escala = fracao * tamanho / vmax if vmax > 0 else 0.0
    if geo is None:
        geo = geometria_elementos(m, pontos, elementos, barras)
    if geo is None:
        return np.zeros((0, 3)), np.zeros(0, int), np.zeros(0)
    k, W, b0, b1, F = geo
    h = (v[k] * escala)[:, None] * W
    P = np.stack([b0, b1, b1 + h, b0 + h], axis=1).reshape(-1, 3)
    return P, F.copy(), np.repeat(v[k], 4)
