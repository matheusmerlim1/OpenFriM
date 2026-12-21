"""Identificação dos elementos em várias figuras em ELEVAÇÃO (21/dez): numerar tudo numa vista isométrica amontoa os
números (treliças e pilares treliçados). Duas passadas:
  A) fatias ao longo de X, vista de frente YZ: nós + barras que não correm em X (treliças no plano YZ, pilares);
  B) fatias ao longo de Y, vista de frente XZ: só as barras que correm em X (as que em A ficariam de topo).
Cada passada tem as fatias com o mesmo nº de números (no mínimo 2 no total; mais quando passa de MAX_ROTULOS por
figura); cada figura numera só a sua fatia e enquadra essa fatia."""
from __future__ import annotations

import math

import numpy as np

MAX_ROTULOS = 300          # nós + barras numerados por figura


def _barras(m):
    """(meio (n, 3), dominante em X (n,)) das barras."""
    if not getattr(m, "barras", None):
        return np.zeros((0, 3)), np.zeros(0, bool)
    a = np.array([np.asarray(m.juntas[b["i"]], float) for b in m.barras.values()])
    b = np.array([np.asarray(m.juntas[b["j"]], float) for b in m.barras.values()])
    d = np.abs(b - a)
    return (a + b) / 2, d[:, 0] > np.maximum(d[:, 1], d[:, 2])


def _fatias(c: np.ndarray, n: int) -> list[tuple[float, float]]:
    cortes = sorted(set(float(x) for x in np.quantile(c, np.linspace(0, 1, n + 1)[1:-1]))) if n > 1 else []
    lims = [-math.inf, *cortes, math.inf]
    return list(zip(lims[:-1], lims[1:]))


def metades(m, max_rotulos: int = MAX_ROTULOS) -> list[dict]:
    """[{"eixo", "lo", "hi", "camera", "passada", "k", "n", "caixa"}]; [] com menos de 2 nós."""
    if len(m.juntas) < 2:
        return []
    P = np.array([np.asarray(p, float) for p in m.juntas.values()])
    meio, em_x = _barras(m)
    out = []
    for passada, eixo, cam, pts in (("A", 0, "yz", np.vstack([P, meio[~em_x]])), ("B", 1, "xz", meio[em_x])):
        if not len(pts):
            continue
        n = max(1, math.ceil(len(pts) / max_rotulos))
        for lo, hi in _fatias(pts[:, eixo], n):
            f = {"eixo": eixo, "lo": lo, "hi": hi, "camera": cam, "passada": passada}
            Q = pts[_faixa(pts, f)]
            if not len(Q):
                continue
            a, b = Q.min(axis=0), Q.max(axis=0)
            f["caixa"] = tuple(float(x) for x in (a[0], b[0], a[1], b[1], a[2], b[2]))
            out.append(f)
    for k, f in enumerate(out, 1):
        f["k"], f["n"] = k, len(out)
    return out if len(out) >= 2 else []


def _faixa(pts, parte) -> np.ndarray:
    c = np.asarray(pts, float).reshape(-1, 3)[:, parte["eixo"]]
    return (c > parte["lo"]) & (c <= parte["hi"])


def na_metade(pts, parte: dict | None) -> np.ndarray:
    """Máscara dos NÓS (n, 3) numerados na figura (None = todos; passada B não numera nós)."""
    pts = np.asarray(pts, float).reshape(-1, 3)
    if parte is None:
        return np.ones(len(pts), bool)
    if parte.get("passada") == "B":
        return np.zeros(len(pts), bool)
    return _faixa(pts, parte)


def barras_na_metade(a, b, parte: dict | None) -> np.ndarray:
    """Máscara das BARRAS (pontas a, b: (n, 3)) numeradas na figura."""
    a, b = np.asarray(a, float).reshape(-1, 3), np.asarray(b, float).reshape(-1, 3)
    if parte is None:
        return np.ones(len(a), bool)
    d = np.abs(b - a)
    em_x = d[:, 0] > np.maximum(d[:, 1], d[:, 2])
    dentro = _faixa((a + b) / 2, parte)
    return dentro & (em_x if parte.get("passada") == "B" else ~em_x)


def texto_metade(parte: dict) -> str:
    """'parte 1 de 6 — elevação YZ, X até 2.500 mm' — legenda da figura."""
    eixo = "XY"[parte["eixo"]]

    def mm(v):
        return f"{v:,.0f}".replace(",", ".")
    if parte["lo"] == -math.inf and parte["hi"] == math.inf:
        faixa = "todo o modelo"
    elif parte["lo"] == -math.inf:
        faixa = f"{eixo} até {mm(parte['hi'])} mm"
    elif parte["hi"] == math.inf:
        faixa = f"{eixo} acima de {mm(parte['lo'])} mm"
    else:
        faixa = f"{eixo} de {mm(parte['lo'])} a {mm(parte['hi'])} mm"
    vista = "elevação YZ" if parte["camera"] == "yz" else "elevação XZ"
    o_que = "nós e barras" if parte.get("passada") != "B" else "barras na direção X"
    return f"parte {parte['k']} de {parte['n']} — {vista}, {o_que}, {faixa}"
