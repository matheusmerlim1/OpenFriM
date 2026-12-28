"""Elemento de casca plano de 4 nós das áreas (nucleo.areas): membrana Q4 com modos incompatíveis (Wilson–Taylor,
condensados) + placa de Mindlin MITC4 (Bathe–Dvorkin) + mola pequena no giro normal (drilling); rigidez guardada
pelo conteúdo, tensões no centro, e o plano médio (eixos locais da área). Saiu de nucleo/areas.py (rodada 20 de
organização); os nomes continuam importáveis de nucleo.areas."""
from __future__ import annotations

import math

import numpy as np

KAPPA = 5.0 / 6.0
DRILL = 1e-4                    # mola do giro normal = DRILL · E·t·A (só para não ficar singular)
FORA = 1e-8                     # membrana: mola de w, θx, θy ao chão = FORA·E·t (·A nos giros), só contra a matriz
#                                 singular — erros-33: era DRILL (1e-4) e levava 2,9 N de 8 kN do peso da chapa ao chão


def plano(P: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(centro, e1, e2, e3) do plano médio: e3 = normal (regra da mão direita na ordem dos nós), e1 ao longo do
    1º lado — eixos do ELEMENTO (o cálculo é feito neles; a saída gira para os eixos da área: casca_eixos_area)."""
    P = np.asarray(P, float)
    c = P.mean(axis=0)
    n = np.zeros(3)
    for k in range(len(P)):                              # Newell: normal de polígono qualquer
        a, b = P[k], P[(k + 1) % len(P)]
        n += np.cross(a - c, b - c)
    if np.linalg.norm(n) < 1e-12:
        raise ValueError("área sem superfície (nós alinhados ou repetidos)")
    e3 = n / np.linalg.norm(n)
    e1 = P[1] - P[0]
    e1 -= (e1 @ e3) * e3
    e1 /= np.linalg.norm(e1)
    return c, e1, np.cross(e3, e1), e3


# ---- elemento de casca ----------------------------------------------------------------------------------------------
_G = 1 / math.sqrt(3)
_GAUSS = [(-_G, -_G), (_G, -_G), (_G, _G), (-_G, _G)]
_RN = np.array([-1.0, 1.0, 1.0, -1.0])
_SN = np.array([-1.0, -1.0, 1.0, 1.0])


def _N(r, s):
    return 0.25 * (1 + _RN * r) * (1 + _SN * s)


def _dN(r, s):
    return np.array([0.25 * _RN * (1 + _SN * s), 0.25 * _SN * (1 + _RN * r)])     # (2, 4): d/dr, d/ds


class _Guardados:
    """Resultados guardados por entrada EXATA (bytes das coordenadas e propriedades), os mais recentes primeiro
    (22/dez: cada combinação refazia o plano e a rigidez de todas as cascas — laje de 3 600 elementos, ~2,5 s por
    combinação, mais o plano de novo nas tensões). Mesma entrada → o mesmo resultado, bit a bit."""

    def __init__(self, maximo: int):
        import threading
        from collections import OrderedDict
        self.d, self.maximo, self.trava = OrderedDict(), maximo, threading.Lock()

    def obter(self, chave, calcular):
        with self.trava:
            v = self.d.get(chave)
            if v is not None:
                self.d.move_to_end(chave)
                return v
        v = calcular()
        with self.trava:
            self.d[chave] = v
            while len(self.d) > self.maximo:
                self.d.popitem(last=False)
        return v


_LOCAIS, _RIGIDEZES = _Guardados(100_000), _Guardados(12_000)          # ~40 MB e ~55 MB no máximo


def _so_leitura(*arrs):
    for a in arrs:
        a.setflags(write=False)
    return arrs


def _local(xyz):
    """Coordenadas locais 2D dos 4 nós e a matriz de rotação (linhas = e1, e2, e3) — guardadas por coordenadas."""
    P = np.ascontiguousarray(xyz, float)
    return _LOCAIS.obter(P.tobytes() + str(P.shape).encode(), lambda: _so_leitura(*_local_calc(P)))


def _local_calc(xyz):
    P = np.asarray(xyz, float)
    unicos = [P[0]] + [p for k, p in enumerate(P[1:], 1) if np.linalg.norm(p - P[k - 1]) > 1e-9]
    c, e1, e2, e3 = plano(np.array(unicos))
    R = np.array([e1, e2, e3])
    xy = (P - c) @ R[:2].T
    return xy, R


def _jac(xy, r, s):
    dn = _dN(r, s)
    J = dn @ xy                                       # [[x_r, y_r], [x_s, y_s]]
    return J, np.linalg.det(J), np.linalg.solve(J, dn)   # dN/dx, dN/dy (2, 4)


def _membrana(xy, E, nu, t):
    """Q4 + modos incompatíveis (Wilson–Taylor), condensados: 8 × 8 (u, v por nó)."""
    D = E * t / (1 - nu * nu) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    J0, det0, _ = _jac(xy, 0.0, 0.0)
    J0i = np.linalg.inv(J0)
    Kcc, Kci, Kii = np.zeros((8, 8)), np.zeros((8, 4)), np.zeros((4, 4))
    for r, s in _GAUSS:
        _, det, dx = _jac(xy, r, s)
        B = np.zeros((3, 8))
        B[0, 0::2], B[1, 1::2] = dx[0], dx[1]
        B[2, 0::2], B[2, 1::2] = dx[1], dx[0]
        # modos (1 − r²), (1 − s²): derivadas com o jacobiano do centro (correção de Taylor: passa no patch test)
        dP = J0i @ np.array([[-2 * r, 0.0], [0.0, -2 * s]]) * (det0 / det)
        Bi = np.zeros((3, 4))
        Bi[0, 0::2], Bi[1, 1::2] = dP[0], dP[1]
        Bi[2, 0::2], Bi[2, 1::2] = dP[1], dP[0]
        Kcc += B.T @ D @ B * det
        Kci += B.T @ D @ Bi * det
        Kii += Bi.T @ D @ Bi * det
    return Kcc - Kci @ np.linalg.solve(Kii, Kci.T)


def _B_flexao(dx):
    """κ = [∂βx/∂x, ∂βy/∂y, ∂βx/∂y + ∂βy/∂x], βx = θy, βy = −θx; GDL por nó (w, θx, θy)."""
    B = np.zeros((3, 12))
    B[0, 2::3] = dx[0]
    B[1, 1::3] = -dx[1]
    B[2, 2::3] = dx[1]
    B[2, 1::3] = -dx[0]
    return B


def _gamas_cov(xy, r, s):
    """Linhas que dão γr, γs covariantes no ponto (r, s) a partir de (w, θx, θy) dos nós: γr = w,r + x,r βx + y,r βy."""
    dn, n = _dN(r, s), _N(r, s)
    J = dn @ xy                      # sem inverter: no lado degenerado do triângulo J é singular
    out = np.zeros((2, 12))
    for a in range(2):
        out[a, 0::3] = dn[a]
        out[a, 2::3] = J[a, 0] * n          # βx = θy
        out[a, 1::3] = -J[a, 1] * n         # βy = −θx
    return out


def _placa(xy, E, nu, t):
    """Mindlin MITC4 (Bathe–Dvorkin): 12 × 12 (w, θx, θy por nó)."""
    Db = E * t ** 3 / (12 * (1 - nu * nu)) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    Ds = KAPPA * E / (2 * (1 + nu)) * t * np.eye(2)
    gA, gC = _gamas_cov(xy, 0.0, 1.0)[0], _gamas_cov(xy, 0.0, -1.0)[0]      # γr nos pontos (0, ±1)
    gB, gD = _gamas_cov(xy, -1.0, 0.0)[1], _gamas_cov(xy, 1.0, 0.0)[1]      # γs nos pontos (±1, 0)
    K = np.zeros((12, 12))
    for r, s in _GAUSS:
        J, det, dx = _jac(xy, r, s)
        Bb = _B_flexao(dx)
        gcov = np.array([0.5 * (1 + s) * gA + 0.5 * (1 - s) * gC, 0.5 * (1 + r) * gD + 0.5 * (1 - r) * gB])
        Bs = np.linalg.solve(J, gcov)                     # [γr, γs] = J [γx, γy]
        K += (Bb.T @ Db @ Bb + Bs.T @ Ds @ Bs) * det
    return K


def k_casca(xyz, E: float, nu: float, t: float, tipo: str = "casca") -> np.ndarray:
    """Rigidez 24 × 24 nos eixos globais do modelo (GDL por nó: ux uy uz rx ry rz) — guardada por entrada exata
    (cópia: quem chama pode mexer)."""
    P = np.ascontiguousarray(xyz, float)
    ch = (P.tobytes(), P.shape, float(E), float(nu), float(t), tipo)
    return _RIGIDEZES.obter(ch, lambda: _k_casca(P, E, nu, t, tipo)).copy()


def _k_casca(xyz, E: float, nu: float, t: float, tipo: str = "casca") -> np.ndarray:
    xy, R = _local(xyz)
    K = np.zeros((24, 24))
    mem = [6 * k + d for k in range(4) for d in (0, 1)]
    pla = [6 * k + d for k in range(4) for d in (2, 3, 4)]
    if tipo in ("membrana", "casca"):
        K[np.ix_(mem, mem)] += _membrana(xy, E, nu, t)
    if tipo in ("placa", "casca"):
        K[np.ix_(pla, pla)] += _placa(xy, E, nu, t)
    A = abs(np.linalg.det(_jac(xy, 0, 0)[0])) * 4
    for k in range(4):
        K[6 * k + 5, 6 * k + 5] += DRILL * E * t * A
    if tipo == "membrana":                                  # sem flexão: mola pequena para w, θx, θy
        for k in range(4):
            for d in (2, 3, 4):
                K[6 * k + d, 6 * k + d] += FORA * E * t * A * (1 if d > 2 else 1 / A)
    if tipo == "placa":
        for k in range(4):
            for d in (0, 1):
                K[6 * k + d, 6 * k + d] += DRILL * E * t
    T = np.zeros((24, 24))
    for k in range(8):
        T[3 * k:3 * k + 3, 3 * k:3 * k + 3] = R
    return T.T @ K @ T


def tensoes(xyz, d, E: float, nu: float, t: float, tipo: str = "casca", e0: float = 0.0, dkq: bool = False,
            Dm=None, Db=None, eps_m=None) -> dict:
    """Tensões no centro do elemento (MPa) a partir dos deslocamentos globais dos 4 nós (4, 6):
    membrana σ11, σ22, σ12; flexão M11, M22, M12 (N·mm/mm); von Mises e normal no topo, no fundo, no meio
    (só membrana) e o pior das faces (vm, normal). e0 = α·ΔT da área (erros-35): σ = D·(ε − e0·[1, 1, 0]);
    dkq = placa DKQ do Shell-Thin (nucleo/casca_dkq): a curvatura do centro com os incrementos dos lados.
    Dm (3, 3): tensão por deformação da membrana nos eixos do elemento com os modificadores da área (erros-36: o
    SAP2000 dá F11..F12 e S11..S12 com a D modificada); σ = Dm·(ε − e0·[1, 1, 0]). Db (3, 3): D de flexão
    modificada (m11, m22, m12 — DKQ, erros-36). eps_m (3,): ε de membrana dada (casca_giro.deformacao_media)."""
    xy, R = _local(xyz)
    d = np.asarray(d, float)
    dl = np.array([np.r_[R @ v[:3], R @ v[3:]] for v in d])
    _, _, dx = _jac(xy, 0.0, 0.0)
    out = {"s11": 0.0, "s22": 0.0, "s12": 0.0, "m11": 0.0, "m22": 0.0, "m12": 0.0}
    if tipo in ("membrana", "casca"):
        eps = np.array([dx[0] @ dl[:, 0], dx[1] @ dl[:, 1], dx[1] @ dl[:, 0] + dx[0] @ dl[:, 1]])
        if eps_m is not None:                         # erros-36: a média dos Gauss com o giro (casca_giro)
            eps = np.asarray(eps_m, float)
        if Dm is not None:
            sig = np.asarray(Dm, float) @ (eps - np.array([e0, e0, 0.0]))
        else:
            sig = E / (1 - nu * nu) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]]) @ eps
            if e0:
                sig[:2] -= E * e0 / (1.0 - nu)
        out.update(s11=sig[0], s22=sig[1], s12=sig[2])
    if tipo in ("placa", "casca"):
        u = np.r_[[x for v in dl for x in (v[2], v[3], v[4])]]
        kap = _B_flexao(dx) @ u
        if dkq:
            from .casca_dkq import curvatura_centro
            kd = curvatura_centro(xy, u)
            kap = kap if kd is None else kd
        if Db is not None:
            Mv = np.asarray(Db, float) @ kap
        else:
            Mv = E * t ** 3 / (12 * (1 - nu * nu)) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]]) @ kap
        out.update(m11=Mv[0], m22=Mv[1], m12=Mv[2])
    fb = 6.0 / (t * t)

    def vm(a, b, c):
        return math.sqrt(max(a * a - a * b + b * b + 3 * c * c, 0.0))
    topo = (out["s11"] + fb * out["m11"], out["s22"] + fb * out["m22"], out["s12"] + fb * out["m12"])
    fundo = (out["s11"] - fb * out["m11"], out["s22"] - fb * out["m22"], out["s12"] - fb * out["m12"])
    out["vm_topo"], out["vm_fundo"] = vm(*topo), vm(*fundo)
    out["vm_meio"] = vm(out["s11"], out["s22"], out["s12"])                 # plano médio = só membrana
    out["vm"] = max(out["vm_topo"], out["vm_fundo"])
    out["normal_topo"], out["normal_fundo"] = max(abs(topo[0]), abs(topo[1])), max(abs(fundo[0]), abs(fundo[1]))
    out["normal_meio"] = max(abs(out["s11"]), abs(out["s22"]))
    out["normal"] = max(out["normal_topo"], out["normal_fundo"])
    return out
