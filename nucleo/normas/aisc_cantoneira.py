"""AISC 360-16 para cantoneira simples (Shape "Angle"), chamada por aisc360_16.verificar_barra (17/dez: treliça de
cantoneiras — antes a cantoneira era analisada mas ficava sem verificação).

- Tração: D2 (escoamento da seção bruta, Fy·Ag; ruptura da seção líquida depende da ligação — não verificada).
- Compressão: E3 no eixo principal fraco (r = rz, K = 1) e E5 (a) — esbeltez efetiva de cantoneira ligada por uma aba
  (barra isolada ou de treliça plana: Lc/r = 72 + 0,75 L/ra ou 32 + 1,25 L/ra, ra = raio geométrico); vale o menor
  Fcr (conservador também para banzos ligados pelas duas abas). Aba esbelta: E7 (c1 = 0,22, c2 = 1,49).
  Flexo-torção (E4) só entra para b/t > 0,71·√(E/Fy) — nesse caso fica uma nota (não calculada).
- Flexão nos eixos PRINCIPAIS (o momento M2/M3 da análise é projetado em w e z pelo I23): F10-1 escoamento 1,5·My,
  F10-2/3 flambagem lateral no eixo maior (abas iguais: Mcr = 9·E·A·rz·t·Cb/(8·Lb); abas desiguais: F10-5 com βw = 0,
  aproximação) e F10-6/7 flambagem local da aba (Sc = módulo elástico até a ponta).
- Interação H1-1 com os momentos nos eixos principais (x = w maior, y = z menor)."""
from __future__ import annotations

import math

import numpy as np


def _contorno(sec):
    """Pontos do contorno (z ao longo de 3, y ao longo de 2) da cantoneira de cantos vivos, talão em (−2, +3), e o
    centroide."""
    d, b, tf, tw = sec.d, sec.bf or sec.d, sec.tf or sec.tw, sec.tw or sec.tf
    h, w = d / 2, b / 2
    pts = np.array([[w, -h], [w, h], [w - tw, h], [w - tw, -h + tf], [-w, -h + tf], [-w, -h]])
    rets = [((w - tw, w), (-h, h)), ((-w, w - tw), (-h, -h + tf))]
    A = sum((z1 - z0) * (y1 - y0) for (z0, z1), (y0, y1) in rets)
    zc = sum((z1 - z0) * (y1 - y0) * (z0 + z1) / 2 for (z0, z1), (y0, y1) in rets) / A
    yc = sum((z1 - z0) * (y1 - y0) * (y0 + y1) / 2 for (z0, z1), (y0, y1) in rets) / A
    return pts - [zc, yc]


def principais(sec, I23: float):
    """[(I, S até a fibra extrema, vetor do eixo em (n2, n3))] do eixo maior (w) e do menor (z)."""
    K = np.array([[sec.Iy, -I23], [-I23, sec.Ix]])                 # I_n = nᵀ K n, n = (n2, n3)
    val, vec = np.linalg.eigh(K)
    pts = _contorno(sec)
    out = []
    for k in (1, 0):                                               # maior, depois menor
        n2, n3 = vec[:, k]
        dist = np.abs(pts[:, 1] * n3 - pts[:, 0] * n2)
        out.append((float(val[k]), float(val[k] / dist.max()), np.array([n2, n3])))
    return out


def _fcr(Fy, Fe):
    return Fy * 0.658 ** (Fy / Fe) if Fy / Fe <= 2.25 else 0.877 * Fe


def compressao(sec, E, Fy, L, rz) -> tuple[float, dict]:
    ra = math.sqrt(min(sec.Ix, sec.Iy) / sec.A)
    lr = L / ra
    ef = (72 + 0.75 * lr if lr <= 80 else 32 + 1.25 * lr)
    cands = [(L / rz, "E3 (eixo z)"), (min(ef, 200.0), "E5 (a) (ligada por uma aba)")]
    klr, modo = max(cands)
    Fe = math.pi ** 2 * E / klr ** 2
    Fcr = _fcr(Fy, Fe)
    Ae = sec.A
    lam_r = 0.45 * math.sqrt(E / Fy)
    for b, t in ((sec.d, sec.tw), (sec.bf, sec.tf)):              # E7.1 elementos não enrijecidos (abas)
        lam = b / t
        if lam > lam_r * math.sqrt(Fy / Fcr):
            Fel = (1.49 * lam_r / lam) ** 2 * Fy
            be = b * (1 - 0.22 * math.sqrt(Fel / Fcr)) * math.sqrt(Fel / Fcr)
            Ae -= (b - be) * t
    dc = {"Fe": Fe, "Fcr": Fcr, "Ae": Ae, "modo": modo, "KL/r": klr}
    if max(sec.d / sec.tw, sec.bf / sec.tf) > 0.71 * math.sqrt(E / Fy):
        dc["nota"] = "b/t > 0,71·√(E/Fy): flexo-torção (E4) não calculada"
    return Fcr * Ae, dc


def flexao(sec, E, Fy, Lb, Cb, I, S, maior: bool, rz) -> tuple[float, dict]:
    My = Fy * S
    Mn, eq = 1.5 * My, "F10-1"
    if maior:
        t = min(sec.tf, sec.tw)
        if abs(sec.d - sec.bf) <= 1e-6 * sec.d:
            Mcr = 9 * E * sec.A * rz * t * Cb / (8 * Lb)
        else:
            Iz = sec.A * rz ** 2
            Mcr = 4.9 * E * Iz * Cb / Lb ** 2 * math.sqrt(0.052 * (Lb * t / rz) ** 2)
        Mltb = min((1.92 - 1.17 * math.sqrt(My / Mcr)) * My, 1.5 * My) if My / Mcr <= 1 else \
            (0.92 - 0.17 * Mcr / My) * Mcr
        if Mltb < Mn:
            Mn, eq = Mltb, "F10-2" if My / Mcr <= 1 else "F10-3"
    lam = max(sec.d / sec.tw, sec.bf / sec.tf)
    lp, lr = 0.54 * math.sqrt(E / Fy), 0.91 * math.sqrt(E / Fy)
    if lam > lp:
        Mlb = Fy * S * (2.43 - 1.72 * lam * math.sqrt(Fy / E)) if lam <= lr else 0.71 * E / lam ** 2 * S
        if Mlb < Mn:
            Mn, eq = Mlb, "F10-6" if lam <= lr else "F10-7"
    return Mn, {"eq": eq, "My": My, "I": I, "S": S}


def verificar(sec, E: float, nu: float, Fy: float, L: float, estacoes: dict, fator, resultado, cb) -> object:
    """Razão máxima (H1-1 nos eixos principais) da cantoneira; fator(k) = 1/Ω ou φ; resultado = classe
    Resultado; cb = função Cb(momentos, L) de aisc360_16."""
    (Iw, Sw, nw), (Iz, Sz, nz) = principais(sec, getattr(sec, "I23", 0.0))
    rz = math.sqrt(Iz / sec.A)
    Pnc, dc = compressao(sec, E, Fy, L, rz)
    Pc_c, Pc_t = fator("c") * Pnc, fator("t") * Fy * sec.A
    Mnz, dz = flexao(sec, E, Fy, L, 1.0, Iz, Sz, False, rz)
    Mcz = fator("b") * Mnz
    melhor = resultado()
    for combo, pts in estacoes.items():
        Mw_x = [(p["x"], p["M2"] * nw[0] + p["M3"] * nw[1]) for p in pts]
        Cb = cb(Mw_x, L)
        Mnw, dw = flexao(sec, E, Fy, L, Cb, Iw, Sw, True, rz)
        Mcw = fator("b") * Mnw
        for p, (_, mw) in zip(pts, Mw_x):
            P = p["P"]
            Pr, Pc = (-P, Pc_c) if P < 0 else (P, Pc_t)
            Mrw, Mrz = abs(mw), abs(p["M2"] * nz[0] + p["M3"] * nz[1])
            a = Pr / Pc
            mx, my = Mrw / Mcw, Mrz / Mcz
            r, eq = (a + 8 / 9 * (mx + my), "H1-1a") if a >= 0.2 else (a / 2 + mx + my, "H1-1b")
            if r > melhor.razao:
                melhor = resultado(r, eq, p["x"], combo, {
                    "Pr": P, "Pc": Pc * (-1 if P < 0 else 1), "Mrx": Mrw, "Mcx": Mcw, "Mry": Mrz, "Mcy": Mcz,
                    "Cb": Cb, "compressao": dc, "flexao_x": dw, "flexao_y": dz, "eixos": "principais (w, z)",
                    "rz": rz})
    return melhor
