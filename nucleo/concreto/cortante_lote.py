"""Cortante das barras de concreto em lote (rodada 5 de tempo, 23/dez): a conta de verificacao._cortante — uma
chamada de norma.cortante por estação, ~1,4 milhão no prédio de 2 076 barras e 17 combinações (~5 s) — feita para
todas as combinações da barra de uma vez. norma.cortante é chamada uma vez por (espaçamento, sinal de N) quando a
norma declara CORTANTE_N_SINAL (N só entra pelo sinal); as razões são as mesmas contas por estação e a governante
de cada combinação é a mesma do laço (a última estação que iguala o máximo, V2 antes de V3)."""
from __future__ import annotations

import math

import numpy as np

from . import armadura as AR


def _dirs(ctx):
    e = ctx["conc"].get("estribo") or {}
    b, h = ctx["b"], ctx["h"]
    if ctx["forma"] == "Circle":
        return e, ((h, 0.8 * h, 2), (h, 0.8 * h, 2))
    from .verificacao import _altura_util_z
    ramos2 = int(e.get("ramos2", 2)) + int(e.get("grampos", 0) or 0)            # grampos somam ramos em V2
    return e, ((b, ctx["d"], ramos2), (h, _altura_util_z(ctx), int(e.get("ramos3", 2))))


def cortantes(ctx, nm, pre: list, L: float) -> list:
    """[(razões por estação, governante)] de cada combinação de pre (tuplas de verificacao._preparar) — o mesmo
    que _cortante(ctx, nm, V2, V3, N, xs, L) combinação a combinação."""
    from .verificacao import _cortante
    tam = [len(p[1]) for p in pre]
    if not pre or min(tam) == 0:
        return [_cortante(ctx, nm, p[5], p[6], p[2], p[1], L) for p in pre]
    e, dirs = _dirs(ctx)
    s, s_ext, L_ext = float(e.get("s", 150)), float(e.get("s_ext") or 0), float(e.get("L_ext") or 0)
    xs = np.concatenate([np.asarray(p[1], float) for p in pre])
    N = np.concatenate([np.asarray(p[2], float) for p in pre])
    Vs = (np.concatenate([np.asarray(p[5], float) for p in pre]), np.concatenate([np.asarray(p[6], float) for p in pre]))
    ss = np.where(((xs < L_ext) | (xs > L - L_ext)) & (s_ext > 0), s_ext if s_ext else s, s)
    a = AR.area(float(e.get("d", 6.3)))
    so_sinal = getattr(nm, "CORTANTE_N_SINAL", False)
    ini = np.r_[0, np.cumsum(tam)[:-1]]
    r = np.zeros(len(xs))
    info: list = [None] * len(pre)
    for k, ((bw, d, ramos), V) in enumerate(zip(dirs, Vs)):
        cs, ks = {}, []
        for sv, n in zip(ss.tolist(), N.tolist()):
            ch = (sv, n >= 0) if so_sinal else (sv, n)
            if ch not in cs:
                cs[ch] = nm.cortante(ctx["fck"], ctx["fywk"], bw, d, ramos * a / sv, n)
            ks.append(ch)
        vmax = np.array([cs[ch]["VRd_max"] for ch in ks], float)
        vrd = np.array([cs[ch]["VRd"] for ch in ks], float)
        av = np.abs(V)
        with np.errstate(divide="ignore", invalid="ignore"):
            q = np.maximum(np.where(vmax != 0, av / np.where(vmax != 0, vmax, 1.0), math.inf),
                           np.where(vrd != 0, av / np.where(vrd != 0, vrd, 1.0), math.inf))
        sobe = q > r
        qm = np.maximum.reduceat(np.where(sobe, q, -math.inf), ini)            # máximo das que sobem, por combinação
        for c in np.flatnonzero(qm > -math.inf).tolist():
            m = float(qm[c])
            if info[c] is None or m >= info[c]["razao"]:
                i0, i1 = int(ini[c]), int(ini[c]) + tam[c]
                i = int(np.flatnonzero(sobe[i0:i1] & (q[i0:i1] == m))[-1])
                info[c] = {"razao": m, "V": float(av[i0 + i]), "eixo": "V2" if k == 0 else "V3", "estacao": i,
                           "s": ss[i0 + i], **cs[ks[i0 + i]]}
        r = np.where(sobe, q, r)
    return [(r[int(i0):int(i0) + t], inf) for i0, t, inf in zip(ini, tam, info)]

