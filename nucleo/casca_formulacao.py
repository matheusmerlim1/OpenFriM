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
from . import casca_giro as CG
from .casca_config import FATOR_FINA


def especial(c: dict) -> bool:
    return bool(c.get("fina") or c.get("exc") or c.get("giro") or c.get("dkq"))


def mods_locais(mods, R) -> np.ndarray | None:
    """(m, 4) f11, f22, f12 e o ângulo do eixo 1 da área nos eixos de cada elemento (R: m × 3 × 3) a partir de
    c["mod"] = (f11, f22, f12, eixo 1 da área nos eixos da malha) — erros-35; None se nenhum tem modificador."""
    if not any(mods):
        return None
    v = np.array([x if x else (1.0, 1.0, 1.0, 1.0, 0.0, 0.0) for x in mods], float)
    a = v[:, 3:]
    th = np.arctan2(np.einsum("mi,mi->m", a, R[:, 1]), np.einsum("mi,mi->m", a, R[:, 0]))
    return np.column_stack([v[:, :3], th])


def _giro_relativo(Kl, xy, E, nu, t, mod=None):
    """Troca a membrana Q4 e a mola do giro normal PRESA AO CHÃO (DRILL·E·t·A em cada nó — no modelo em barras só
    evita a matriz singular) pela membrana com giro normal do SAP2000 (nucleo/casca_giro, erros-34: Allman +
    bolha + penalidade γ = 0,4·G). Na casca de um perfil a alma gira no próprio plano com a flexão da barra: a mola
    ao chão segurava esse giro (balanço de 6 m 12 % mais rígido); a mola relativa simples de erros-33 deixava
    7–8 % no V3/M2 das vigas de uma laje com carga no plano."""
    return CG.trocar_membrana(Kl, CG.membrana_giro(np.asarray(xy, float)[None], E, nu, t, mod)[0])


def giro_pilha(K, xy, R, E, nu, t, mod=None):
    """k_elemento com giro (sem Fina nem deslocamento) para a pilha K (m, 24, 24) de areas_pilha, com os seus xy,
    R — as mesmas operações de _bloco_rotacao/_giro_relativo empilhadas, bit a bit (rodada 52). mod = o de
    mods_locais (erros-35)."""
    m = len(K)
    Tl = np.zeros((m, 24, 24))
    for k in range(8):
        Tl[:, 3 * k:3 * k + 3, 3 * k:3 * k + 3] = R
    Kl = CG.trocar_membrana(Tl @ K @ Tl.transpose(0, 2, 1), CG.membrana_giro(xy, E, nu, t, mod))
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
    """Rigidez 24 × 24 global do elemento c ({"E", "nu", "t", "tipo", "fina"?, "exc"?, "giro"?, "mod"?, "dkq"?})."""
    xyz = np.ascontiguousarray(xyz, float)
    E, nu, t, tipo = float(c["E"]), float(c["nu"]), float(c["t"]), c["tipo"]
    kd = None
    if c.get("dkq") and tipo in ("placa", "casca"):   # Shell-Thin/Plate-Thin do SAP2000: placa DKQ (erros-35)
        from .casca_dkq import placa_dkq
        kd = placa_dkq(AE._local(xyz)[0], E, nu, t, d_flexao(xyz, c))   # None: triângulo fica com a MITC4
    if (kd is not None or c.get("fina")) and tipo in ("placa", "casca"):   # troca só a placa, nos eixos locais
        xy, R = AE._local(xyz)
        Tl = _bloco_rotacao(R)
        pla = [6 * k + d for k in range(4) for d in (2, 3, 4)]
        Kl = Tl @ AE._k_casca(xyz, E, nu, t, tipo) @ Tl.T
        Kl[np.ix_(pla, pla)] += (_placa(xy, E, nu, t, FATOR_FINA) if kd is None else kd) - AE._placa(xy, E, nu, t)
        K = Tl.T @ Kl @ Tl
    else:
        K = AE.k_casca(xyz, E, nu, t, tipo)
    if c.get("giro") and tipo in ("membrana", "casca"):
        xy, R = AE._local(xyz)
        Tl = _bloco_rotacao(R)
        mod = mods_locais([c.get("mod")], R[None])                  # modificadores de membrana (erros-35)
        K = Tl.T @ _giro_relativo(Tl @ K @ Tl.T, xy, E, nu, t, mod) @ Tl
    if c.get("exc"):
        T = transformacao(xyz, c["exc"])
        K = T.T @ K @ T
    return K


def eps_membrana(xyz, d):
    """ε de membrana do elemento com giro (casca_giro.deformacao_media, como o SAP2000); None se degenerado."""
    if len(xyz) != 4:
        return None
    xy, R = AE._local(np.asarray(xyz, float))
    d = np.asarray(d, float)
    u = np.empty(12)
    for k in range(4):
        u[3 * k:3 * k + 2] = (R @ d[k, :3])[:2]
        u[3 * k + 2] = (R @ d[k, 3:])[2]
    with np.errstate(all="ignore"):
        try:
            e = CG.deformacao_media(xy[None], u[None])[0]
        except np.linalg.LinAlgError:
            return None
    return e if np.isfinite(e).all() else None


def d_flexao(xyz, c: dict):
    """D de flexão (3, 3) nos eixos do elemento com os modificadores m11, m22, m12 da área (c["modf"] = (m11, m22,
    m12, eixo 1 da área nos eixos da malha) — erros-36, medido no SAP2000 26 na placa DKQ do Shell-Thin
    (bateria_sap_erros36 placa_fina_mod/_ang: a regra da membrana, D11·m11, D22·m22, D12·√(m11·m22), D33·m12 nos
    eixos 1-2 da área, a 3e-7); None sem modificador."""
    if not c.get("modf"):
        return None
    t = float(c["t"])
    mod = mods_locais([c["modf"]], AE._local(np.asarray(xyz, float))[1][None])
    return CG.d_modificada(float(c["E"]), float(c["nu"]), t, mod)[0][0] * (t * t / 12.0)


def _bloco_rotacao(R) -> np.ndarray:
    T = np.zeros((24, 24))
    for k in range(8):
        T[3 * k:3 * k + 3, 3 * k:3 * k + 3] = R
    return T


def tensoes(xyz, d, c: dict, e0: float = 0.0) -> dict:
    """AE.tensoes com o plano médio deslocado (exc) e as faces trocadas (inv); e0 = α·ΔT (erros-35); membrana com
    os modificadores da área (c["mod"], erros-36)."""
    d = np.asarray(d, float)
    if c.get("exc"):
        d = (transformacao(xyz, c["exc"]) @ d.reshape(-1)).reshape(d.shape)
    Dm = em = None
    if c["tipo"] in ("membrana", "casca"):
        mod = mods_locais([c["mod"]], AE._local(np.asarray(xyz, float))[1][None]) if c.get("mod") else None
        if mod is not None:                                         # erros-36: tensões com a D modificada
            Dm = CG.d_modificada(c["E"], c["nu"], c["t"], mod)[0][0] / c["t"]
        if c.get("giro"):                                           # erros-36: média dos Gauss com o giro
            em = eps_membrana(xyz, d)
    out = AE.tensoes(xyz, d, c["E"], c["nu"], c["t"], c["tipo"], e0, bool(c.get("dkq")), Dm,
                     d_flexao(xyz, c) if c.get("dkq") else None, em)
    if c.get("e1a") is not None:                                    # erros-38: saída nos eixos da área
        from .casca_eixos_area import girar_um
        out = girar_um(out, xyz, c)
    if c.get("inv"):
        for a in ("vm", "normal"):
            out[f"{a}_topo"], out[f"{a}_fundo"] = out[f"{a}_fundo"], out[f"{a}_topo"]
    return out
