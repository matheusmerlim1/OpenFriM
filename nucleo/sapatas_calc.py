"""Contas da sapata isolada (sem Qt): tensões no solo com excentricidade, tombamento, escorregamento, classificação
rígida/flexível, armadura de flexão, punção e ancoragem. Unidades: kN, m, kPa nas tensões; N, mm, MPa no concreto.

Tensões no solo (base retangular A × B, resultante N com excentricidades ex, ey a partir do centro):
- dentro do núcleo central (|ex|/A + |ey|/B ≤ 1/6): distribuição linear, σ = N/(A·B)·(1 ± 6·ex/A ± 6·ey/B);
- fora do núcleo, uma excentricidade só: triângulo de comprimento 3·(A/2 − e), σmax = 2·N / (3·B·(A/2 − e));
- fora do núcleo nas duas direções: plano σ = a + b·x + c·y só com compressão, achado por iteração da área ativa
  numa grade (mesmas forças e momentos que a resultante);
- resultante fora da base: a sapata tomba (sem área comprimida).
Armadura de flexão: método do CEB-70 para sapata rígida — seção de referência 0,15·a0 para dentro da face do pilar,
momento da reação do solo (cargas do pilar majoradas, sem o peso da sapata/aterro, que não flete a sapata) no balanço;
bloco retangular de tensões (0,85·fcd em 0,8·x) para achar As; mínimo pela taxa ρmin da NBR 6118 (Tabela 17.3).
Punção (NBR 6118 19.5): contorno C na face do pilar — τSd = FSd/(u0·d) ≤ τRd2 = 0,27·αv·fcd, αv = 1 − fck/250
(19.5.3.1); sapata flexível: também contorno C' a 2d, com o termo do momento K·MSd/(Wp·d) (19.5.2.2) e
τRd1 = 0,13·(1 + √(20/d))·(100·ρ·fck)^(1/3) (19.5.3.2, d em cm na raiz). FSd descontada da reação do solo dentro do
contorno. Ancoragem (NBR 6118 9.4): lb = (φ/4)·(fyd/fbd), fbd = η1·η2·η3·fctd (barra nervurada η1 = 2,25, boa
aderência η2 = 1, η3 = 1 até Ø32), lb,nec = α·lb·As,calc/As,ef ≥ lb,min (0,3·lb, 10·φ, 100 mm); α = 0,7 com gancho."""
from __future__ import annotations

import math

import numpy as np

from nucleo import sapatas_dados as D

RHO_MIN = ((30, 0.150), (35, 0.164), (40, 0.179), (45, 0.194), (50, 0.208))   # fck MPa → ρmin % (Tab. 17.3)
K_PUNCAO = ((0.5, 0.45), (1.0, 0.60), (2.0, 0.70), (3.0, 0.80))                  # C1/C2 → K (Tab. 19.2)
GRADE = 80


def pesos(s: dict, a0: float, b0: float) -> tuple[float, float]:
    """(peso da sapata + pedestal, peso do aterro) em kN; dimensões em mm."""
    A, B, h, h0 = s["A"] / 1e3, s["B"] / 1e3, s["h"] / 1e3, s["h0"] / 1e3
    at, bt = min(A, (a0 + 2 * D.FOLGA_TOPO) / 1e3), min(B, (b0 + 2 * D.FOLGA_TOPO) / 1e3)
    ht = h - h0
    tronco = ht / 3 * (A * B + at * bt + math.sqrt(A * B * at * bt))      # parte chanfrada (tronco de pirâmide)
    V = A * B * h0 + tronco + (s["ap"] * s["bp"] * s["hp"] / 1e9 if s["ped"] else 0.0)
    ocup = (s["ap"] * s["bp"] if s["ped"] else a0 * b0) / 1e6
    Vsolo = max(A * B - ocup, 0.0) * s["hs"] / 1e3 + max(A * B * ht - tronco, 0.0)   # aterro + sobre o chanfro
    return D.GAMA_C * V, s["gs"] * Vsolo


def pressoes(N: float, ex: float, ey: float, A: float, B: float) -> dict:
    """Tensões no solo (kPa) da resultante N (kN, compressão > 0) com excentricidades ex, ey (m) numa base A × B (m).
    Devolve smax, smin, frac (fração da base comprimida), caso ("nucleo" | "uniaxial" | "biaxial" | "tomba" |
    "tracao") e o plano (a, b, c): σ(x, y) = max(0, a + b·x + c·y)."""
    if N <= 0:
        return {"smax": 0.0, "smin": 0.0, "frac": 0.0, "caso": "tracao", "plano": (0.0, 0.0, 0.0)}
    ux, uy = abs(ex) / A, abs(ey) / B
    if ux >= 0.5 or uy >= 0.5 or ux + uy >= 1.0 - 1e-12:
        return {"smax": math.inf, "smin": 0.0, "frac": 0.0, "caso": "tomba", "plano": (0.0, 0.0, 0.0)}
    q = N / (A * B)
    if ux + uy <= 1 / 6 + 1e-12:
        b, c = 12 * N * ex / (B * A ** 3), 12 * N * ey / (A * B ** 3)
        return {"smax": q * (1 + 6 * ux + 6 * uy), "smin": q * (1 - 6 * ux - 6 * uy), "frac": 1.0, "caso": "nucleo",
                "plano": (q, b, c)}
    if uy < 1e-9 or ux < 1e-9:
        Lb, Lt, e, sx = (A, B, abs(ex), ex) if uy < 1e-9 else (B, A, abs(ey), ey)
        L = 3 * (Lb / 2 - e)
        smax = 2 * N / (3 * Lt * (Lb / 2 - e))
        sg = 1.0 if sx >= 0 else -1.0
        k = sg * smax / L
        a = smax - k * sg * Lb / 2
        plano = (a, k, 0.0) if uy < 1e-9 else (a, 0.0, k)
        return {"smax": smax, "smin": 0.0, "frac": L / Lb, "caso": "uniaxial", "plano": plano}
    return _biaxial(N, ex, ey, A, B)


def _biaxial(N, ex, ey, A, B) -> dict:
    """Iteração da área ativa: a cada passo resolve as 3 equações de equilíbrio só com as células comprimidas."""
    xs = (np.arange(GRADE) + 0.5) / GRADE * A - A / 2
    ys = (np.arange(GRADE) + 0.5) / GRADE * B - B / 2
    X, Y = np.meshgrid(xs, ys)
    dA = A * B / GRADE ** 2
    P = np.stack([np.ones_like(X).ravel(), X.ravel(), Y.ravel()], axis=1)
    rhs = np.array([N, N * ex, N * ey])
    ativo = np.ones(len(P), bool)
    p = np.zeros(3)
    for _ in range(200):
        M = P[ativo].T @ P[ativo] * dA
        p = np.linalg.solve(M, rhs)
        novo = P @ p > 0
        if (novo == ativo).all():
            break
        ativo = novo
    cantos = [p[0] + p[1] * x + p[2] * y for x in (-A / 2, A / 2) for y in (-B / 2, B / 2)]
    return {"smax": float(max(cantos)), "smin": 0.0, "frac": float(ativo.mean()), "caso": "biaxial",
            "plano": tuple(float(v) for v in p)}


def momento_balanco(plano, A: float, B: float, xs: float, eixo: str) -> float:
    """Momento (kN·m) da reação σ = max(0, plano) além da seção a xs (m) do centro, no lado mais carregado (eixo "x"
    = balanço ao longo de A, largura B; "y" = ao longo de B)."""
    a, b, c = plano
    n = GRADE
    if eixo == "y":
        A, B, b, c = B, A, c, b
    out = 0.0
    for sg in (1.0, -1.0):
        x = xs + (np.arange(n) + 0.5) / n * (A / 2 - xs)
        y = (np.arange(n) + 0.5) / n * B - B / 2
        Xg, Yg = np.meshgrid(x, y)
        sig = np.maximum(a + b * sg * Xg + c * Yg, 0.0)
        out = max(out, float((sig * (Xg - xs)).sum() * (A / 2 - xs) / n * B / n))
    return out


def rho_min(fck: float) -> float:
    for lim, r in RHO_MIN:
        if fck <= lim:
            return r / 100.0
    return RHO_MIN[-1][1] / 100.0


def as_flexao(Md: float, b: float, d: float, fck: float) -> float:
    """As (mm²) para Md (N·mm) em seção b × d (mm); math.inf se o concreto não resiste (x > 0,45·d)."""
    fcd, fyd = 0.85 * fck / D.GAMA_CONC, D.FYK / D.GAMA_ACO
    if Md <= 0:
        return 0.0
    disc = (0.68 * d) ** 2 - 4 * 0.272 * Md / (b * fck / D.GAMA_CONC)
    if disc < 0:
        return math.inf
    x = (0.68 * d - math.sqrt(disc)) / (2 * 0.272)
    if x > 0.45 * d:
        return math.inf
    return Md / ((d - 0.4 * x) * fyd) if fcd > 0 else math.inf


def rigida(s: dict, a0: float, b0: float) -> bool:
    """NBR 6118 22.6.1: rígida se h ≥ (A − a0)/3 nas duas direções."""
    return s["h"] >= (s["A"] - a0) / 3 - 1e-9 and s["h"] >= (s["B"] - b0) / 3 - 1e-9


def k_puncao(c1: float, c2: float) -> float:
    r = c1 / c2 if c2 > 0 else 1.0
    for lim, k in K_PUNCAO:
        if r <= lim:
            return k
    return K_PUNCAO[-1][1]


def puncao(Nd: float, Md: float, smed: float, a0: float, b0: float, d: float, fck: float, rho: float,
           rig: bool) -> dict:
    """Punção (forças em N, momentos N·mm, smed em MPa = N/mm², dimensões em mm). Contorno C sempre; C' na
    sapata flexível. Devolve {"tsd2", "trd2", "r_c", "tsd1", "trd1", "r_c1"} (None onde não se aplica)."""
    fcd = fck / D.GAMA_CONC
    u0 = 2 * (a0 + b0)
    FsdC = max(Nd - smed * a0 * b0, 0.0)
    tsd2 = FsdC / (u0 * d) if d > 0 else math.inf
    trd2 = 0.27 * (1 - fck / 250) * fcd
    out = {"tsd2": tsd2, "trd2": trd2, "r_c": tsd2 / trd2, "tsd1": None, "trd1": None, "r_c1": None}
    if rig:
        return out
    u1 = u0 + 4 * math.pi * d
    area = a0 * b0 + 4 * d * (a0 + b0) + math.pi * (2 * d) ** 2
    Fsd = max(Nd - smed * area, 0.0)
    c1, c2 = a0, b0
    Wp = c1 ** 2 / 2 + c1 * c2 + 4 * c2 * d + 16 * d ** 2 + 2 * math.pi * d * c1
    tsd1 = Fsd / (u1 * d) + k_puncao(c1, c2) * abs(Md) / (Wp * d)
    trd1 = 0.13 * (1 + math.sqrt(20 / (d / 10))) * (100 * min(rho, 0.02) * fck) ** (1 / 3)
    out.update(tsd1=tsd1, trd1=trd1, r_c1=tsd1 / trd1)
    return out


def lb(phi: float, fck: float) -> float:
    """Comprimento de ancoragem básico (mm), barra nervurada em boa aderência (NBR 6118 9.4.2.4)."""
    fctd = 0.7 * 0.3 * fck ** (2 / 3) / D.GAMA_CONC
    fbd = 2.25 * 1.0 * (1.0 if phi < 32 else (132 - phi) / 100) * fctd
    return phi / 4 * (D.FYK / D.GAMA_ACO) / fbd


def lb_nec(phi: float, fck: float, as_calc: float, as_ef: float, gancho: bool) -> float:
    """lb,nec = α·lb·As,calc/As,ef ≥ lb,min (NBR 6118 9.4.2.5)."""
    l0 = lb(phi, fck)
    alfa = 0.7 if gancho else 1.0
    r = as_calc / as_ef if as_ef > 0 else 1.0
    return max(alfa * l0 * r, 0.3 * l0, 10 * phi, 100.0)


def espaco_min(phi: float) -> float:
    """Espaço livre horizontal mínimo entre barras (NBR 6118 18.3.2.2): 20 mm, φ e 1,2·dmáx do agregado."""
    return max(20.0, phi, 1.2 * D.AGREGADO)
