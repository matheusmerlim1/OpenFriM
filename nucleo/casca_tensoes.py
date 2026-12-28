"""Tensões no centro das cascas EM LOTE (rodada 54 de tempo): o mesmo dicionário de Projeto.cascas, com as mesmas
contas de areas_elemento.tensoes / casca_formulacao.tensoes feitas sobre a pilha de elementos (galpão em cascas,
45 312 elementos: 2,6 s → ~0,3 s a cada desenho de tensão ou deformada).

Bit a bit igual à conta de um elemento por vez: o plano de cada elemento sai de areas_pilha.local e o jacobiano de
areas_pilha._jac (as mesmas operações do numpy, conferidas lá); cada produto de matriz por vetor e cada produto
escalar é feito pelo matmul empilhado com os MESMOS formatos e passos de memória da chamada 2D (o numpy chama a
mesma rotina do BLAS para cada elemento — gemv para matriz × vetor, dot para vetor × vetor, inclusive o passo da
coluna de deslocamentos); as contas de números do Python (von Mises, max, abs) viram as mesmas operações IEEE
elemento a elemento, na mesma ordem. Elementos com deslocamento da superfície (exc), quadriláteros degenerados ou
de outro nº de nós seguem pela conta de um por vez (casca_formulacao.tensoes). Conferido em
testes/test_tempo_r54_casca.py contra o laço."""
from __future__ import annotations

import numpy as np

CHAVES = ("s11", "s22", "s12", "m11", "m22", "m12", "vm_topo", "vm_fundo", "vm_meio", "vm",
          "normal_topo", "normal_fundo", "normal_meio", "normal")


def _vm(a, b, c):
    """math.sqrt(max(a·a − a·b + b·b + 3·c·c, 0.0)) elemento a elemento (max do Python: o 1º, salvo 0.0 > ele)."""
    v = a * a - a * b + b * b + 3 * c * c
    return np.sqrt(np.where(0.0 > v, 0.0, v))


def _maior(a, b):
    """max(a, b) do Python: a, salvo b > a."""
    return np.where(b > a, b, a)


def _grupo(P, d, E, nu, t, tipo, e0=None, giro=False):
    """(dict de arrays CHAVES, ok) — areas_elemento.tensoes de cada elemento de P (m, 4, 3), d (m, 4, 6)."""
    from . import areas_pilha as AP
    xy, R, ok = AP.local(P)
    xy, R, d = xy[ok], R[ok], d[ok]
    m = len(xy)
    dl = np.empty((m, 4, 6))
    dl[:, :, :3] = (R[:, None] @ d[:, :, :3, None])[..., 0]              # R @ v[:3] de cada nó (gemv 3 × 3)
    dl[:, :, 3:] = (R[:, None] @ d[:, :, 3:, None])[..., 0]
    dx = AP._jac(xy, 0.0, 0.0)[2]                                      # (m, 2, 4)
    out = {k: np.zeros(m) for k in CHAVES[:6]}
    D = np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])

    def dot(a, b):                                   # a (m, 4) contígua, b (m, 4) com o passo da coluna de dl
        return (a[:, None, :] @ b[:, :, None])[:, 0, 0]
    if tipo in ("membrana", "casca"):
        u0, u1 = dl[:, :, 0], dl[:, :, 1]
        eps = np.empty((m, 3))
        eps[:, 0], eps[:, 1] = dot(dx[:, 0], u0), dot(dx[:, 1], u1)
        eps[:, 2] = dot(dx[:, 1], u0) + dot(dx[:, 0], u1)
        if giro:                                     # erros-36: média dos Gauss com o giro, como o SAP2000
            from .casca_giro import deformacao_media
            u = np.empty((m, 12))
            u[:, 0::3], u[:, 1::3], u[:, 2::3] = dl[:, :, 0], dl[:, :, 1], dl[:, :, 5]
            with np.errstate(all="ignore"):
                em = deformacao_media(xy, u)
            bom = np.isfinite(em).all(axis=1)
            eps[bom] = em[bom]
        sig = ((E / (1 - nu * nu) * D) @ eps[:, :, None])[..., 0]
        if e0 is not None:                           # temperatura na área (erros-35): σ = D·(ε − e0·[1, 1, 0])
            sig[:, :2] -= (E * e0[ok] / (1.0 - nu))[:, None]
        out.update(s11=sig[:, 0], s22=sig[:, 1], s12=sig[:, 2])
    if tipo in ("placa", "casca"):
        from .areas_pilha import _B_flexao
        u = np.ascontiguousarray(dl[:, :, 2:5]).reshape(m, 12)
        kap = (_B_flexao(dx) @ u[:, :, None])[..., 0]
        Mv = ((E * t ** 3 / (12 * (1 - nu * nu)) * D) @ kap[:, :, None])[..., 0]
        out.update(m11=Mv[:, 0], m22=Mv[:, 1], m12=Mv[:, 2])
    fb = 6.0 / (t * t)
    s11, s22, s12, m11, m22, m12 = (out[k] for k in CHAVES[:6])
    topo = (s11 + fb * m11, s22 + fb * m22, s12 + fb * m12)
    fundo = (s11 - fb * m11, s22 - fb * m22, s12 - fb * m12)
    out["vm_topo"], out["vm_fundo"] = _vm(*topo), _vm(*fundo)
    out["vm_meio"] = _vm(s11, s22, s12)
    out["vm"] = _maior(out["vm_topo"], out["vm_fundo"])
    out["normal_topo"] = _maior(np.abs(topo[0]), np.abs(topo[1]))
    out["normal_fundo"] = _maior(np.abs(fundo[0]), np.abs(fundo[1]))
    out["normal_meio"] = _maior(np.abs(s11), np.abs(s22))
    out["normal"] = _maior(out["normal_topo"], out["normal_fundo"])
    return out, ok


def tensoes(X: np.ndarray, cascas: list, desloc, e0=None) -> dict:
    """{chave: (n,) array} das tensões de cada casca (X = coordenadas dos nós da malha, desloc = (nós, 6)) — as de
    casca_formulacao.tensoes elemento a elemento. e0 = (n,) α·ΔT de cada casca (None: sem temperatura)."""
    from . import casca_formulacao as CF
    d = np.asarray(desloc, float)
    n = len(cascas)
    out = {k: np.zeros(n) for k in CHAVES}
    feito = np.zeros(n, bool)
    grupos: dict = {}
    for i, c in enumerate(cascas):
        if len(c["nos"]) == 4 and not c.get("exc") and not c.get("dkq") and not c.get("mod"):   # DKQ/mod: um a um
            grupos.setdefault((float(c["E"]), float(c["nu"]), float(c["t"]), c["tipo"], bool(c.get("giro"))),
                              []).append(i)
    for (E, nu, t, tipo, giro), idx in grupos.items():
        idx = np.asarray(idx)
        nos = np.array([cascas[i]["nos"] for i in idx]) - 1
        r, ok = _grupo(np.ascontiguousarray(X[nos]), np.ascontiguousarray(d[nos]), E, nu, t, tipo,
                       None if e0 is None or not e0[idx].any() else e0[idx], giro)
        sel = idx[ok]
        for k in CHAVES:
            out[k][sel] = r[k]
        feito[sel] = True
    for i in np.flatnonzero(~feito).tolist():
        c = cascas[i]
        q = np.asarray(c["nos"]) - 1
        r = CF.tensoes(X[q], d[q], c, 0.0 if e0 is None else float(e0[i]))
        for k in CHAVES:
            out[k][i] = r[k]
    from .casca_eixos_area import girar_lote
    girar_lote(out, X, cascas, feito)                                   # erros-38: eixos da área (o laço já vem)
    inv = np.array([bool(c.get("inv")) for c in cascas]) & feito         # as do laço já vêm trocadas
    for a in ("vm", "normal"):
        t_, f_ = out[f"{a}_topo"], out[f"{a}_fundo"]
        t_[inv], f_[inv] = f_[inv].copy(), t_[inv].copy()
    return out


def cascas(proj, combo: str, rod=None, passo: int = -1) -> dict | None:
    """Projeto.cascas em lote: quads (índices 0-based), área de origem, tipo e, com rodada, as tensões no centro."""
    mod = proj.malha_geo(combo)
    cs = getattr(mod, "cascas", None)
    if not cs:
        return None
    out = {"quads": np.array([[n - 1 for n in c["nos"]] for c in cs], int),
           "area": np.array([c["area"] for c in cs], int), "tipo": [c["tipo"] for c in cs]}
    if rod is not None and rod.passos[passo].desloc is not None:
        X = np.array([[n.x, n.y, n.z] for n in mod.nos], float)
        from .sap.temperatura_area import e0_elementos
        e0 = e0_elementos(proj, combo, cs)
        out.update(tensoes(X, cs, rod.passos[passo].desloc, e0 if e0.any() else None))
    return out
