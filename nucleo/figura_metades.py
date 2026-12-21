"""Identificação dos elementos em duas figuras (21/dez): o modelo é cortado ao meio na direção horizontal mais
comprida (mediana das coordenadas dos nós); cada figura numera só os nós e as barras de uma metade e enquadra essa
metade — os números ficam maiores e sem amontoar."""
from __future__ import annotations

import numpy as np


def metades(m) -> list[dict]:
    """[{"eixo", "corte", "lado", "caixa"}] das duas metades; [] com menos de 2 nós."""
    if len(m.juntas) < 2:
        return []
    P = np.array([np.asarray(p, float) for p in m.juntas.values()])
    eixo = int(np.argmax(np.ptp(P[:, :2], axis=0)))
    corte = float(np.median(P[:, eixo]))
    out = []
    for lado in (0, 1):
        sel = P[:, eixo] <= corte if lado == 0 else P[:, eixo] > corte
        if not sel.any():
            return []
        Q = P[sel]
        lo, hi = Q.min(axis=0), Q.max(axis=0)
        out.append({"eixo": eixo, "corte": corte, "lado": lado,
                    "caixa": tuple(float(x) for x in (lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))})
    return out


def na_metade(pts, metade: dict | None) -> np.ndarray:
    """Máscara dos pontos (n, 3) que caem na metade (None = todos)."""
    pts = np.asarray(pts, float).reshape(-1, 3)
    if metade is None:
        return np.ones(len(pts), bool)
    c = pts[:, metade["eixo"]]
    return c <= metade["corte"] if metade["lado"] == 0 else c > metade["corte"]


def texto_metade(metade: dict) -> str:
    """'metade com X ≤ 3.000 mm' — legenda da figura."""
    eixo = "XY"[metade["eixo"]]
    sinal = "≤" if metade["lado"] == 0 else ">"
    return f"{eixo} {sinal} {metade['corte']:,.0f} mm".replace(",", ".")
