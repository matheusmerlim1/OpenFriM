"""Geometria de arcos e interseções (reta × círculo, círculo × círculo)."""
from __future__ import annotations
import math
import numpy as np
from nucleo.esboco import Plano, esboco_do_modelo


def eixos_arco(o):
    n = np.asarray(o["n"], float)
    u = np.asarray(o["a"], float) - np.asarray(o["c"], float)
    u /= np.linalg.norm(u)
    return u, np.cross(n, u)


def varredura(o) -> float:
    """Ângulo do arco (rad), de a até b no sentido anti-horário em torno de n; círculo = 2π."""
    if o.get("circulo"):
        return 2 * math.pi
    u, v = eixos_arco(o)
    d = np.asarray(o["b"], float) - np.asarray(o["c"], float)
    return math.atan2(d @ v, d @ u) % (2 * math.pi) or 2 * math.pi


def pontos_arco(o, passo_graus: float = 5.0) -> np.ndarray:
    u, v = eixos_arco(o)
    r = float(np.linalg.norm(np.asarray(o["a"]) - np.asarray(o["c"])))
    th = varredura(o)
    n = max(2, int(math.ceil(math.degrees(th) / passo_graus)) + 1)
    t = np.linspace(0, th, n)
    return np.asarray(o["c"], float) + r * (np.outer(np.cos(t), u) + np.outer(np.sin(t), v))


def ponto_no_arco(o, ang: float) -> np.ndarray:
    u, v = eixos_arco(o)
    r = float(np.linalg.norm(np.asarray(o["a"]) - np.asarray(o["c"])))
    return np.asarray(o["c"], float) + r * (math.cos(ang) * u + math.sin(ang) * v)


def angulo_no_arco(o, p) -> float:
    u, v = eixos_arco(o)
    d = np.asarray(p, float) - np.asarray(o["c"], float)
    return math.atan2(d @ v, d @ u) % (2 * math.pi)


def _no_plano(plano: Plano, *P) -> bool:
    return all(abs(plano.distancia(q)) < 1.0 for q in P)


def _entidades_plano(m, plano: Plano, excluir: str | None = None):
    e = esboco_do_modelo(m)
    out = []
    for o in e["linhas"]:
        if f"L{o['id']}" != excluir and _no_plano(plano, o["a"], o["b"]):
            out.append(("L", o))
    for o in e["arcos"]:
        if f"A{o['id']}" != excluir and _no_plano(plano, o["c"], o["a"]):
            out.append(("A", o))
    return out


def _inter_reta_circ(a2, b2, c2, r):
    """Parâmetros t (reta a + t(b − a), sem limitar) onde a reta corta o círculo."""
    d = b2 - a2
    f = a2 - c2
    A, B, C = d @ d, 2 * (f @ d), f @ f - r * r
    disc = B * B - 4 * A * C
    if disc < 0 or A < 1e-12:
        return []
    s = math.sqrt(disc)
    return [(-B - s) / (2 * A), (-B + s) / (2 * A)]


def _inter_circ_circ(c1, r1, c2, r2):
    d = float(np.linalg.norm(c2 - c1))
    if d < 1e-9 or d > r1 + r2 + 1e-9 or d < abs(r1 - r2) - 1e-9:
        return []
    a = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
    h = math.sqrt(max(r1 * r1 - a * a, 0.0))
    p = c1 + a * (c2 - c1) / d
    q = np.array([-(c2 - c1)[1], (c2 - c1)[0]]) / d
    return [p + h * q, p - h * q]


def _no_arco2(plano, o, p2) -> bool:
    if o.get("circulo"):
        return True
    return angulo_no_arco(o, plano.para_3d(p2)) <= varredura(o) + 1e-9
