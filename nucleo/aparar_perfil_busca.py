"""Aparar/Estender de perfil (nucleo.aparar_perfil): a barra de cada corpo/limite pela referência guardada (barra
e eixo original) — reencontrada depois de regenerar ou partir — e o encontro de duas retas. Saiu de
aparar_perfil na rodada 53 de organização (o mesmo texto; aparar_perfil reexporta os nomes)."""
from __future__ import annotations

import numpy as np

from .aparar import _eixo                      # pontas da barra (a mesma função do aparar)

TOL = 1.0                                                          # mm


# ---- barras: referência e reencontro -------------------------------------------------------------------------------
def ref(m, f: int) -> dict:
    """Referência de um corpo: a barra e o eixo dela agora (o eixo ORIGINAL quando a feature nasce)."""
    A, B = _eixo(m, f)
    return {"barra": int(f), "a": [float(x) for x in A], "b": [float(x) for x in B]}


def _colinear(m, f, a, b, tol=TOL) -> bool:
    A, B = _eixo(m, f)
    u = (b - a) / max(np.linalg.norm(b - a), 1e-12)
    return all(np.linalg.norm(np.cross(q - a, u)) <= tol for q in (A, B))


def candidatas(m, r: dict, tol: float = TOL, todas: bool = False) -> list[int]:
    """Barras que são o corpo da referência: a própria (se continua na mesma reta) ou, depois de regenerar ou partir,
    as barras na reta do eixo original que se sobrepõem a ele (todas=True: sempre todas — o limite partido)."""
    a, b = np.asarray(r["a"], float), np.asarray(r["b"], float)
    f = r["barra"]
    if not todas and f in m.barras and _colinear(m, f, a, b, tol):
        return [f]
    L = float(np.linalg.norm(b - a))
    u = (b - a) / max(L, 1e-12)
    out = []
    for g in m.barras:
        if not _colinear(m, g, a, b, tol):
            continue
        s = sorted(float((q - a) @ u) for q in _eixo(m, g))
        if s[1] > tol and s[0] < L - tol:
            out.append(g)
    return out or ([f] if f in m.barras else [])


def _dist_reta(P, C, v):
    """Distância do ponto P à reta C + t v (v unitário)."""
    return float(np.linalg.norm(np.cross(P - C, v)))


def achar(m, r: dict, perto=None, tol: float = TOL) -> int | None:
    """Barra do corpo; com várias (corpo partido), a que tem a ponta mais perto de `perto` (função ponto → distância
    ao limite)."""
    cs = candidatas(m, r, tol)
    if not cs:
        return None
    if perto is None or len(cs) == 1:
        return cs[0]
    return min(cs, key=lambda g: min(perto(q) for q in _eixo(m, g)))


def encontro_retas(A, u, C, v) -> tuple[np.ndarray, np.ndarray] | None:
    """(ponto na reta A + s u, ponto na reta C + t v) mais próximos; None se paralelas."""
    b = float(u @ v)
    den = 1.0 - b * b
    if den < 1e-9:
        return None
    w0 = A - C
    d, e = float(u @ w0), float(v @ w0)
    s, t = (b * e - d) / den, (e - b * d) / den
    return A + s * u, C + t * v
