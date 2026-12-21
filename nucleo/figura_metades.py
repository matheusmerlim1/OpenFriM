"""Identificação dos elementos em várias figuras (21/dez): o modelo é fatiado na direção horizontal mais comprida em
partes com o mesmo número de nós (no mínimo 2; mais quando passa de MAX_ROTULOS números por figura). Cada figura
numera só os nós e as barras da sua fatia e enquadra essa fatia — os números ficam maiores e sem amontoar."""
from __future__ import annotations

import math

import numpy as np

MAX_ROTULOS = 450          # nós + barras numerados por figura


def metades(m, max_rotulos: int = MAX_ROTULOS) -> list[dict]:
    """[{"eixo", "lo", "hi", "k", "n", "caixa"}] das fatias; [] com menos de 2 nós."""
    if len(m.juntas) < 2:
        return []
    P = np.array([np.asarray(p, float) for p in m.juntas.values()])
    eixo = int(np.argmax(np.ptp(P[:, :2], axis=0)))
    n = max(2, math.ceil((len(m.juntas) + len(getattr(m, "barras", {}))) / max_rotulos))
    cortes = sorted(set(float(x) for x in np.quantile(P[:, eixo], np.linspace(0, 1, n + 1)[1:-1])))
    lims = [-math.inf, *cortes, math.inf]
    out = []
    for k in range(len(lims) - 1):
        f = {"eixo": eixo, "lo": lims[k], "hi": lims[k + 1], "k": k + 1, "n": len(lims) - 1}
        Q = P[na_metade(P, f)]
        if not len(Q):
            continue
        lo, hi = Q.min(axis=0), Q.max(axis=0)
        f["caixa"] = tuple(float(x) for x in (lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
        out.append(f)
    for k, f in enumerate(out, 1):
        f["k"], f["n"] = k, len(out)
    return out if len(out) >= 2 else []


def na_metade(pts, parte: dict | None) -> np.ndarray:
    """Máscara dos pontos (n, 3) que caem na fatia (lo < c ≤ hi; None = todos)."""
    pts = np.asarray(pts, float).reshape(-1, 3)
    if parte is None:
        return np.ones(len(pts), bool)
    c = pts[:, parte["eixo"]]
    return (c > parte["lo"]) & (c <= parte["hi"])


def texto_metade(parte: dict) -> str:
    """'parte 1 de 4 (X até 2.500 mm)' — legenda da figura."""
    eixo = "XY"[parte["eixo"]]

    def mm(v):
        return f"{v:,.0f}".replace(",", ".")
    if parte["lo"] == -math.inf:
        faixa = f"{eixo} até {mm(parte['hi'])} mm"
    elif parte["hi"] == math.inf:
        faixa = f"{eixo} acima de {mm(parte['lo'])} mm"
    else:
        faixa = f"{eixo} de {mm(parte['lo'])} a {mm(parte['hi'])} mm"
    return f"parte {parte['k']} de {parte['n']} ({faixa})"
