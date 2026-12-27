"""Membrana de 4 nós com giro normal (drilling) como a do SAP2000 (erros-34): u, v e θz por nó, nos eixos locais.

Formulação de Ibrahimbegović–Taylor–Wilson (1990) com a correção de Wilson ("Static and Dynamic Analysis of
Structures", cap. 9 — o elemento do SAP2000):
- deslocamento no plano = bilinear + termos de Allman nos meios dos lados (Δu_n = L/8 · (θj − θi) na normal externa
  do lado ij, funções hierárquicas de meio de lado) + bolha (1 − r²)(1 − s²) em u e v, condensada;
- a parte dos giros nas deformações tem a média do elemento retirada (passa no patch test);
- rigidez por Gauss 2 × 2;
- penalidade do giro: γ · Ω · (½(∂v/∂x − ∂u/∂y) − Σ Nᵢθᵢ)² no centro (1 ponto, sem a bolha), γ = 0,4·G;
- estabilização do modo ampulheta dos giros (θ = +1, −1, +1, −1): 5e-5 · G·t·Ω.
Conferida contra a matriz do elemento do SAP2000 26 (testes/bateria_sap_erros34, erros34_sap.json: retângulo,
quadrado e quadrilátero torto, recalque unitário em cada GDL) — igual a ~1e-7.

Tudo em pilha (m elementos): o elemento um a um (casca_formulacao.k_elemento) e a pilha (giro_pilha) fazem as
MESMAS operações, bit a bit."""
from __future__ import annotations

import math

import numpy as np

GAMA = 0.4                                         # penalidade do giro: γ = GAMA · G
AMPULHETA = 5e-5                                   # modo ampulheta dos giros: AMPULHETA · G·t·Ω
I3 = np.array([6 * k + d for k in range(4) for d in (0, 1, 5)])      # u, v, θz de cada nó no bloco 24 × 24

_G = 1 / math.sqrt(3)
_PONTOS = [(-_G, -_G), (_G, -_G), (_G, _G), (-_G, _G)]
_RN = np.array([-1.0, 1.0, 1.0, -1.0])
_SN = np.array([-1.0, -1.0, 1.0, 1.0])
_LADOS = [(0, 1), (1, 2), (2, 3), (3, 0)]          # lado k → funções de meio de lado N5..N8
_H = np.zeros(12)
_H[2::3] = [1.0, -1.0, 1.0, -1.0]


def _dN(r, s):
    return np.array([0.25 * _RN * (1 + _SN * s), 0.25 * _SN * (1 + _RN * r)])


def _dNm(r, s):
    """Derivadas em r, s das funções de meio de lado N5 = ½(1 − r²)(1 − s), N6 = ½(1 + r)(1 − s²),
    N7 = ½(1 − r²)(1 + s), N8 = ½(1 − r)(1 − s²)."""
    return np.array([[-r * (1 - s), 0.5 * (1 - s * s), -r * (1 + s), -0.5 * (1 - s * s)],
                     [-0.5 * (1 - r * r), -s * (1 + r), 0.5 * (1 - r * r), -s * (1 - r)]])


def _allman(xy):
    """Cx, Cy (m, 4 lados, 4 nós): u_x(meio do lado) = Σ Cx·θ, u_y = Σ Cy·θ."""
    m = len(xy)
    Cx, Cy = np.zeros((m, 4, 4)), np.zeros((m, 4, 4))
    for e, (i, j) in enumerate(_LADOS):
        d = (xy[:, j] - xy[:, i]) / 8.0
        Cx[:, e, j], Cx[:, e, i] = d[:, 1], -d[:, 1]
        Cy[:, e, j], Cy[:, e, i] = -d[:, 0], d[:, 0]
    return Cx, Cy


def _campos(xy, Cx, Cy, r, s):
    """B (m, 3, 14) — u, v, θ por nó e a bolha — e o jacobiano; giros do centro (W, m × 12) sem a bolha."""
    m = len(xy)
    J = _dN(r, s) @ xy
    det = np.linalg.det(J)
    dx = np.linalg.solve(J, np.broadcast_to(_dN(r, s), (m, 2, 4)))
    dm = np.linalg.solve(J, np.broadcast_to(_dNm(r, s), (m, 2, 4)))
    dux, duy = dm @ Cx, dm @ Cy                                    # (m, 2, 4): d/dx, d/dy da parte dos giros
    db = np.linalg.solve(J, np.broadcast_to(np.array([[-2 * r * (1 - s * s)], [-2 * s * (1 - r * r)]]), (m, 2, 1)))
    B = np.zeros((m, 3, 14))
    B[:, 0, 0:12:3], B[:, 1, 1:12:3] = dx[:, 0], dx[:, 1]
    B[:, 2, 0:12:3], B[:, 2, 1:12:3] = dx[:, 1], dx[:, 0]
    B[:, 0, 2:12:3], B[:, 1, 2:12:3], B[:, 2, 2:12:3] = dux[:, 0], duy[:, 1], dux[:, 1] + duy[:, 0]
    B[:, 0, 12], B[:, 1, 13] = db[:, 0, 0], db[:, 1, 0]
    B[:, 2, 12], B[:, 2, 13] = db[:, 1, 0], db[:, 0, 0]
    W = np.zeros((m, 12))
    W[:, 0::3], W[:, 1::3] = -0.5 * dx[:, 1], 0.5 * dx[:, 0]
    W[:, 2::3] = 0.5 * (duy[:, 0] - dux[:, 1]) - 0.25 * (1 + _RN * r) * (1 + _SN * s)
    return B, W, det


def d_modificada(E: float, nu: float, t: float, mod) -> tuple[np.ndarray, np.ndarray]:
    """(D (m, 3, 3) nos eixos do elemento, fator do giro (m,)) com os modificadores de membrana da área (erros-35,
    AREA STIFFNESS MODIFIERS, medidos no SAP2000 26): nos eixos locais 1-2 da ÁREA D11·f11, D22·f22,
    D12·√(f11·f22), D33·f12; a penalidade γ e a ampulheta do giro × f12. mod (m, 4) = f11, f22, f12 e o ângulo θ
    do eixo 1 da área nos eixos do elemento; D_elemento = Tᵀ·D_área·T (ε_área = T·ε_elemento)."""
    mod = np.asarray(mod, float)
    f11, f22, f12, th = mod[:, 0], mod[:, 1], mod[:, 2], mod[:, 3]
    k = E * t / (1 - nu * nu)
    Da = np.zeros((len(mod), 3, 3))
    Da[:, 0, 0], Da[:, 1, 1] = k * f11, k * f22
    Da[:, 0, 1] = Da[:, 1, 0] = k * nu * np.sqrt(f11 * f22)
    Da[:, 2, 2] = k * (1 - nu) / 2 * f12
    c, s = np.cos(th), np.sin(th)
    T = np.zeros_like(Da)
    T[:, 0] = np.stack([c * c, s * s, c * s], 1)
    T[:, 1] = np.stack([s * s, c * c, -c * s], 1)
    T[:, 2] = np.stack([-2 * c * s, 2 * c * s, c * c - s * s], 1)
    return T.transpose(0, 2, 1) @ Da @ T, f12


def membrana_giro(xy, E: float, nu: float, t: float, mod=None) -> np.ndarray:
    """Rigidez (m, 12, 12) da membrana com giro normal de m elementos (xy: m × 4 × 2, eixos locais, nós no sentido
    anti-horário); GDL por nó (u, v, θz). mod (m, 4): modificadores de membrana (d_modificada); None = sem."""
    xy = np.ascontiguousarray(xy, float)
    if mod is None:
        D, fg = E * t / (1 - nu * nu) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]]), 1.0
    else:
        D, fg = d_modificada(E, nu, t, mod)
        fg = fg[:, None, None]
    G = E / (2 * (1 + nu))
    Cx, Cy = _allman(xy)
    pts = [_campos(xy, Cx, Cy, r, s) for r, s in _PONTOS]
    soma = sum(det for _, _, det in pts)
    media = sum(B[:, :, 2:12:3] * det[:, None, None] for B, _, det in pts) / soma[:, None, None]
    K = np.zeros((len(xy), 14, 14))
    for B, _, det in pts:
        B[:, :, 2:12:3] -= media                                   # patch test (Wilson, eq. 9.8)
        K += B.transpose(0, 2, 1) @ D @ B * det[:, None, None]
    _, W0, det0 = _campos(xy, Cx, Cy, 0.0, 0.0)
    Om = np.abs(det0) * 4
    K[:, :12, :12] += fg * (GAMA * G * t * Om)[:, None, None] * (W0[:, :, None] * W0[:, None, :])
    K = K[:, :12, :12] - K[:, :12, 12:] @ np.linalg.solve(K[:, 12:, 12:], K[:, 12:, :12])
    return K + fg * (AMPULHETA * G * t * Om)[:, None, None] * np.outer(_H, _H)


def trocar_membrana(Kl: np.ndarray, Km: np.ndarray) -> np.ndarray:
    """Kl (…, 24, 24) local: o bloco u, v, θz (membrana Q4 + mola do giro) dá lugar a Km (…, 12, 12) — a membrana
    não acopla com a placa no elemento plano."""
    Kl[..., I3, :] = 0.0
    Kl[..., :, I3] = 0.0
    Kl[..., I3[:, None], I3[None, :]] = Km
    return Kl


def deformacao_media(xy, u) -> np.ndarray:
    """ε (m, 3) de membrana como o SAP2000 a mostra (erros-36): a média SIMPLES dos 4 pontos de Gauss (o SAP2000
    extrapola os pontos de Gauss aos nós; a média dos nós é a deles) do campo bilinear + giros de Allman com a média
    retirada, SEM a bolha (medido: com a bolha o F22 do quadrilátero torto saía 4 % acima; sem ela F11, F22 de cada
    nó iguais aos do SAP2000 a 2 casas). xy (m, 4, 2) eixos locais; u (m, 12) = (u, v, θz) por nó. No quadrilátero
    torto o centro do Q4 dava 12 % a mais no σ11 (bateria_sap_erros36 "tens_quad"). Em pilha: o elemento um a um e o
    lote fazem as mesmas contas."""
    xy = np.ascontiguousarray(xy, float)
    Cx, Cy = _allman(xy)
    pts = [_campos(xy, Cx, Cy, r, s) for r, s in _PONTOS]
    soma = sum(det for _, _, det in pts)
    media = sum(B[:, :, 2:12:3] * det[:, None, None] for B, _, det in pts) / soma[:, None, None]
    u = np.ascontiguousarray(u, float)[:, :, None]
    e = np.zeros((len(xy), 3))
    for B, _, _ in pts:
        Bu = np.ascontiguousarray(B[:, :, :12])
        Bu[:, :, 2::3] -= media
        e += (Bu @ u)[..., 0]
    return e / 4.0
