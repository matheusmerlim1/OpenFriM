"""Casca Fina e superfície de referência deslocada (modelo de análise CASCAS, nucleo/casca_config — como as opções
"Fina/Espessa" e "Deslocamento" da definição de casca do SOLIDWORKS Simulation).

- Fina: o mesmo elemento (membrana Q4 incompatível + placa MITC4), com a rigidez ao cortante transversal × FATOR_FINA:
  a deformação por cortante some e a placa tende à de Kirchhoff (o MITC4 não trava com isso — Bathe–Dvorkin).
- Deslocamento ("exc", mm, ao longo da normal da área): os nós ficam no plano de referência (topo, fundo ou razão) e o
  plano médio da casca a exc deles. Ligação rígida nó → plano médio: u_meio = u + θ × (exc·n), ou seja
  K_nós = Tᵀ·K_meio·T com T = [[I, −[d]×], [0, I]] por nó (d = exc·n), como o "joint offset" de casca do SAP2000.
  As tensões saem dos deslocamentos do plano médio (T·u).
- Inverter as faces ("inv"): topo ↔ fundo nos resultados.

Elementos sem "fina"/"exc"/"inv" (todo modelo em BARRAS) não passam por aqui."""
from __future__ import annotations

import numpy as np

from . import areas_elemento as AE
from .casca_config import FATOR_FINA


def especial(c: dict) -> bool:
    return bool(c.get("fina") or c.get("exc") or c.get("giro"))


GIRO_REL = 1e-2              # giro normal relativo: γ = GIRO_REL · G·t·A (Hughes–Brezzi simplificado)


def _giro_relativo(Kl, xy, E, nu, t):
    """Troca a mola do giro normal PRESA AO CHÃO (DRILL·E·t·A em cada nó — no modelo em barras só evita a matriz
    singular) por uma mola RELATIVA: γ·Σ(θz_i − ω)², ω = ½(∂v/∂x − ∂u/∂y) no centro. Na casca de um perfil a alma
    gira no próprio plano com a flexão da barra: a mola ao chão segurava esse giro (balanço de 6 m 12 % mais rígido)."""
    _, det0, dx = AE._jac(xy, 0.0, 0.0)
    A = abs(det0) * 4
    Bw = np.zeros(24)
    Bw[0::6][:4] = -0.5 * dx[1]
    Bw[1::6][:4] = 0.5 * dx[0]
    g = GIRO_REL * E / (2 * (1 + nu)) * t * A
    for k in range(4):
        Kl[6 * k + 5, 6 * k + 5] -= AE.DRILL * E * t * A
        v = -Bw.copy()
        v[6 * k + 5] += 1.0
        Kl += g * np.outer(v, v)
    return Kl


def giro_pilha(K, xy, R, E, nu, t):
    """k_elemento com giro relativo (sem Fina nem deslocamento) para a pilha K (m, 24, 24) de areas_pilha, com os
    seus xy, R — as mesmas operações de _bloco_rotacao/_giro_relativo empilhadas, bit a bit (rodada 52)."""
    from .areas_pilha import _jac
    m = len(K)
    Tl = np.zeros((m, 24, 24))
    for k in range(8):
        Tl[:, 3 * k:3 * k + 3, 3 * k:3 * k + 3] = R
    Kl = Tl @ K @ Tl.transpose(0, 2, 1)
    _, det0, dx = _jac(xy, 0.0, 0.0)
    A = abs(det0) * 4
    Bw = np.zeros((m, 24))
    Bw[:, 0::6] = -0.5 * dx[:, 1]
    Bw[:, 1::6] = 0.5 * dx[:, 0]
    g = (GIRO_REL * E / (2 * (1 + nu)) * t * A)[:, None, None]
    for k in range(4):
        Kl[:, 6 * k + 5, 6 * k + 5] -= AE.DRILL * E * t * A
        v = -Bw.copy()
        v[:, 6 * k + 5] += 1.0
        Kl += g * (v[:, :, None] * v[:, None, :])
    return Tl.transpose(0, 2, 1) @ Kl @ Tl


def _placa(xy, E, nu, t, fator):
    """AE._placa com a rigidez ao cortante × fator."""
    Db = E * t ** 3 / (12 * (1 - nu * nu)) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    Ds = fator * AE.KAPPA * E / (2 * (1 + nu)) * t * np.eye(2)
    gA, gC = AE._gamas_cov(xy, 0.0, 1.0)[0], AE._gamas_cov(xy, 0.0, -1.0)[0]
    gB, gD = AE._gamas_cov(xy, -1.0, 0.0)[1], AE._gamas_cov(xy, 1.0, 0.0)[1]
    K = np.zeros((12, 12))
    for r, s in AE._GAUSS:
        J, det, dx = AE._jac(xy, r, s)
        Bb = AE._B_flexao(dx)
        gcov = np.array([0.5 * (1 + s) * gA + 0.5 * (1 - s) * gC, 0.5 * (1 + r) * gD + 0.5 * (1 - r) * gB])
        Bs = np.linalg.solve(J, gcov)
        K += (Bb.T @ Db @ Bb + Bs.T @ Ds @ Bs) * det
    return K


def _cruz(d) -> np.ndarray:
    return np.array([[0.0, -d[2], d[1]], [d[2], 0.0, -d[0]], [-d[1], d[0], 0.0]])


def transformacao(xyz, exc: float) -> np.ndarray:
    """T (24 × 24): GDL dos nós → GDL do plano médio (exc ao longo da normal do elemento)."""
    _, R = AE._local(np.ascontiguousarray(xyz, float))
    d = float(exc) * R[2]
    T = np.eye(24)
    for k in range(4):
        T[6 * k:6 * k + 3, 6 * k + 3:6 * k + 6] = -_cruz(d)
    return T


def k_elemento(xyz, c: dict) -> np.ndarray:
    """Rigidez 24 × 24 global do elemento c ({"E", "nu", "t", "tipo", "fina"?, "exc"?})."""
    xyz = np.ascontiguousarray(xyz, float)
    E, nu, t, tipo = float(c["E"]), float(c["nu"]), float(c["t"]), c["tipo"]
    if c.get("fina") and tipo in ("placa", "casca"):   # troca só a placa espessa pela fina, nos eixos locais
        xy, R = AE._local(xyz)
        Tl = _bloco_rotacao(R)
        pla = [6 * k + d for k in range(4) for d in (2, 3, 4)]
        Kl = Tl @ AE._k_casca(xyz, E, nu, t, tipo) @ Tl.T
        Kl[np.ix_(pla, pla)] += _placa(xy, E, nu, t, FATOR_FINA) - AE._placa(xy, E, nu, t)
        K = Tl.T @ Kl @ Tl
    else:
        K = AE.k_casca(xyz, E, nu, t, tipo)
    if c.get("giro") and tipo in ("membrana", "casca"):
        xy, R = AE._local(xyz)
        Tl = _bloco_rotacao(R)
        K = Tl.T @ _giro_relativo(Tl @ K @ Tl.T, xy, E, nu, t) @ Tl
    if c.get("exc"):
        T = transformacao(xyz, c["exc"])
        K = T.T @ K @ T
    return K


def _bloco_rotacao(R) -> np.ndarray:
    T = np.zeros((24, 24))
    for k in range(8):
        T[3 * k:3 * k + 3, 3 * k:3 * k + 3] = R
    return T


def tensoes(xyz, d, c: dict) -> dict:
    """AE.tensoes com o plano médio deslocado (exc) e as faces trocadas (inv)."""
    d = np.asarray(d, float)
    if c.get("exc"):
        d = (transformacao(xyz, c["exc"]) @ d.reshape(-1)).reshape(d.shape)
    out = AE.tensoes(xyz, d, c["E"], c["nu"], c["t"], c["tipo"])
    if c.get("inv"):
        for a in ("vm", "normal"):
            out[f"{a}_topo"], out[f"{a}_fundo"] = out[f"{a}_fundo"], out[f"{a}_topo"]
    return out
