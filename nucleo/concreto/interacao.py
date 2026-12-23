"""Diagrama de interação N–M da seção de concreto armado por compatibilidade de deformações, com as barras na posição
real (nucleo.concreto.armadura) — o mesmo método do PMM do SAP2000, com os parâmetros da norma escolhida
(nucleo.concreto.normas): bloco retangular de tensões (σ = fc_bloco na profundidade λ·x), deformação última εcu,
εc2 no pivô C, alongamento máximo do aço εsu, aço elastoplástico (σ = Es·ε limitado a ±fy) e o fator φ(εt).

Perfis de deformação (domínios da NBR 6118 17.2.2): pivô A (aço mais tracionado em −εsu), pivô B (borda em εcu) e
pivô C (ε = εc2 a (1 − εc2/εcu)·D da borda comprimida). A barra dentro do bloco desconta o concreto que ocupa
(σs − σc). Compressão positiva; momento positivo comprime a borda "de cima" (+y do eixo analisado), em torno do
centro da seção.

Biaxial (pilar retangular): verificação simplificada da NBR 6118 17.2.5.2 com α = 1 (a favor da segurança):
Mx/MRx(N) + My/MRy(N) ≤ 1. A razão é radial: 1/λ do maior λ com (λN, λMx, λMy) dentro da superfície.
Seção circular: momento resultante √(M2² + M3²) contra a curva de um eixo (seção simétrica)."""
from __future__ import annotations

import math

import numpy as np

N_PONTOS = 90


def _bloco(forma: str, w: float, D: float, a: float) -> tuple[float, float]:
    """(área, profundidade do centroide) do bloco comprimido de altura a (retângulo de largura w ou círculo Ø D)."""
    a = min(max(a, 0.0), D)
    if a <= 0:
        return 0.0, 0.0
    if forma != "Circle":
        return w * a, a / 2
    R = D / 2
    th = 2 * math.acos(max(-1.0, min(1.0, 1 - a / R)))
    A = R * R * (th - math.sin(th)) / 2
    if A <= 0:
        return 0.0, 0.0
    yb = 4 * R * math.sin(th / 2) ** 3 / (3 * (th - math.sin(th)))
    return A, R - yb


def _ponto(P: dict, forma, w, D, t, As, eps_topo, eps_base):
    """Esforços (N, M) e εt do perfil linear ε(prof) = eps_topo + (eps_base − eps_topo)·prof/D."""
    eps = eps_topo + (eps_base - eps_topo) * t / D
    sig = np.clip(P["Es"] * eps, -P["fy"], P["fy"])
    if eps_topo > 0 and eps_topo != eps_base:
        x = eps_topo / (eps_topo - eps_base) * D                # linha neutra a partir da borda comprimida
        a = P["lam"] * x if eps_base < 0 else (D if x >= D / P["lam"] else P["lam"] * x)
    else:
        a = D if eps_topo > 0 else 0.0
    Ac, tc = _bloco(forma, w, D, a)
    Fc = P["fc_bloco"] * Ac
    sig = np.where(t <= a, sig - P["fc_bloco"], sig)
    F = As * sig
    N = Fc + F.sum()
    M = Fc * (D / 2 - tc) + (F * (D / 2 - t)).sum()
    et = -float(eps.min()) if len(eps) else -eps_base
    return N, M, et


def curva(P: dict, forma: str, w: float, D: float, bars, sinal: int = 1) -> dict:
    """Curva N–M de cálculo (φ já aplicado) para flexão com a borda +y comprimida (sinal = 1) ou a −y (−1).
    bars = [(y, Ø)] com y a partir do centro na direção analisada. → {"N": crescente, "M", "Nmin", "Nmax"}."""
    from .armadura import area
    ys = np.array([float(y) for y, _ in bars], float)
    As = np.array([area(d) for _, d in bars], float)
    t = D / 2 - sinal * ys                                      # profundidade a partir da borda comprimida
    tmax = float(t.max()) if len(t) else D
    ecu, ec2, esu = P["ecu"], P["ec2"], P["esu"]
    perfis = []
    for k in np.linspace(0, 1, N_PONTOS // 3):                   # pivô A: tração pura → borda em εcu
        topo = -esu + k * (ecu + esu)
        perfis.append((topo, topo + (-esu - topo) * D / tmax))
    x0 = ecu / (ecu + esu) * tmax
    for x in np.linspace(x0, D, N_PONTOS // 3)[1:]:            # pivô B: borda em εcu, linha neutra até a base
        perfis.append((ecu, ecu * (x - D) / x))
    yC = (1 - ec2 / ecu) * D
    for k in np.linspace(0, 1, N_PONTOS // 3)[1:]:              # pivô C: base de 0 até εc2 (compressão uniforme)
        eb = k * ec2
        topo = ec2 + (ec2 - eb) * yC / (D - yC) if D > yC else ec2
        perfis.append((min(topo, ecu), eb))
    Ns, Ms = [], []
    for topo, base in perfis:
        N, M, et = _ponto(P, forma, w, D, t, As, topo, base)
        phi = P["phi"](et)
        Ns.append(phi * N)
        Ms.append(phi * M * sinal)
    Ns, Ms = np.array(Ns), np.array(Ms)
    cap = P.get("Ncap")
    if cap is not None:                                          # teto da compressão (ACI 22.4.2.1)
        Nmax_bruto = float(Ns.max())
        cap = min(cap(Nmax_bruto, P), Nmax_bruto)
        Ns = np.minimum(Ns, cap)
    o = np.argsort(Ns, kind="stable")
    Ns, Ms = Ns[o], np.abs(Ms[o])
    return {"N": Ns, "M": Ms, "Nmin": float(Ns[0]), "Nmax": float(Ns[-1])}


def momento_resistente(c: dict, N) -> np.ndarray:
    """MRd(N) da curva (0 fora da faixa de N)."""
    N = np.asarray(N, float)
    M = np.interp(N, c["N"], c["M"], left=0.0, right=0.0)
    return np.where((N < c["Nmin"] - 1e-9) | (N > c["Nmax"] + 1e-9), 0.0, M)


def razao_radial(curvas: list, N, Ms) -> np.ndarray:
    """1/λ: λ = maior fator com Σ λ·|Mi| / MRi(λ·N) ≤ 1 (α = 1). curvas[i] = (curva com M ≥ 0 do lado +, do −);
    Ms[i] = momentos (com sinal) do eixo i. Vetorizado nas estações."""
    N = np.asarray(N, float)
    Ms = [np.asarray(m, float) for m in Ms]
    pos = [M >= 0 for M in Ms]                  # cada estação só na curva do seu lado (23/dez: eram as duas)
    neg = [~p for p in pos]

    def g(lam):
        tot = np.zeros_like(N)
        x = lam * N
        for (cp, cn), M, p, n in zip(curvas, Ms, pos, neg):
            Mr = np.empty_like(N)
            Mr[p] = momento_resistente(cp, x[p])
            Mr[n] = momento_resistente(cn, x[n])
            dem = lam * np.abs(M)
            fora = (x < cp["Nmin"] - 1e-9) | (x > cp["Nmax"] + 1e-9)
            with np.errstate(divide="ignore", invalid="ignore"):
                q = np.where(dem <= 0, 0.0, np.where(Mr > 0, dem / Mr, np.inf))
            tot = tot + np.where(fora, np.inf, q)
        return tot
    lo, hi = np.full(N.shape, 1e-6), np.full(N.shape, 1e6)
    for _ in range(70):                                          # bisseção em escala log
        mid = np.sqrt(lo * hi)
        ok = g(mid) <= 1.0
        lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
    nulo = (N == 0) & np.all([M == 0 for M in Ms], axis=0) if Ms else (N == 0)
    return np.where(nulo, 0.0, 1.0 / lo)
