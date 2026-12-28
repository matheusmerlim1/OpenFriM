"""Flexão (F10) da cantoneira simples de ABAS DESIGUAIS como o SAP2000 26 (erros-40), chamada por
aisc_cantoneira.flexao.

Antes o programa usava a F10-5 com βw = 0 (aproximação), o módulo elástico até a fibra mais distante do contorno e
a esbeltez da aba maior nos dois eixos: razões de −15 % a +5 % em relação às do SAP2000 (AISC 360-22: −15 %, contra a
segurança). Medido no SAP2000 26 (testes/bateria_sap_erros40, cantoneiras 102×76×6,4/9,5, 152×102×9,5, 127×76×4,8 e
76×51×6,4 em balanços de 1 a 4 m, valores em erros40_sap.json):
- módulo elástico S = I/c com c até o talão ou até a ponta de cada aba na MEIA espessura (o maior; as fibras do
  SAP2000, as mesmas de asd89_formas.eixos_l), nos dois eixos principais;
- flambagem local da aba (F10-6) com b/t da aba cuja ponta governa o S daquele eixo; o SAP2000 26 usa a F10-6 também
  acima de λr (127×76×4,8: b/t = 26,5 > 25,8, Mn = F10-6, não a F10-7);
- FLT no eixo maior: Mcr = Cb·(π²/2)·E·Iz/Lb²·[√(βw² + 4G/(3π²E)·(Lb·t/rz)²) + βw] — as constantes da F10-5 sem
  arredondar (4,9 = π²/2; 0,052 com G = E/2,6) — e βw = −|βw| (o lado desfavorável: o SAP2000 dá o mesmo Mc com a aba
  curta ou a longa comprimida) pela integral da F10 na linha média (seção de parede fina, abas d − t/2 e b − t/2
  a partir do centro de cisalhamento). Resíduo medido: Mc 0,03 % (360-16) a 0,3 % (360-22, aba esbelta) acima do
  SAP2000 — o SAP2000 não publica a conta do βw;
- AISC 360-16: Mn ≤ 1,5·My (F10-1), My = Fy·S principal também na F10-2/F10-3;
- AISC 360-22: Mn ≤ My (o SAP2000 26 limita a cantoneira desigual em My, com Cb do M3) e, na F10-2/F10-3, My = Fy ×
  o módulo elástico do eixo GEOMÉTRICO (S33), como na cantoneira de abas iguais (erros-12)."""
from __future__ import annotations

import math

import numpy as np

C_FLT = 4 / (3 * math.pi ** 2 * 2.6)                  # 0,052 sem arredondar (G = E/2,6)


def beta_w(d: float, b: float, t: float) -> float:
    """βw (F10) da cantoneira na linha média, abas d − t/2 (eixo 2) e b − t/2 (eixo 3) a partir do centro de
    cisalhamento, com o sinal desfavorável (≤ 0): (1/Iw)·∫z·(w² + z²)·dA − 2·z0 (Gauss de 2 pontos, exato)."""
    pernas = [np.array([0.0, d - t / 2]), np.array([b - t / 2, 0.0])]
    area = [float(np.linalg.norm(p)) * t for p in pernas]
    c = sum(a * p / 2 for a, p in zip(area, pernas)) / sum(area)
    Ixx = Iyy = Ixy = 0.0
    g = (0.5 - 0.5 / math.sqrt(3), 0.5 + 0.5 / math.sqrt(3))
    pts = [(s * p - c, a / 2) for p, a in zip(pernas, area) for s in g]
    for q, a in pts:                                  # 2º grau: Gauss de 2 pontos exato
        Ixx += a * q[1] ** 2
        Iyy += a * q[0] ** 2
        Ixy += a * q[0] * q[1]
    val, vec = np.linalg.eigh(np.array([[Ixx, -Ixy], [-Ixy, Iyy]]))
    uw = vec[:, 1]
    uz = np.array([-uw[1], uw[0]])
    Iw = sum(a * float(q @ uz) ** 2 for q, a in pts)
    # 3º grau: Gauss de 2 pontos também é exato
    integ = sum(a * float(q @ uz) * (float(q @ uw) ** 2 + float(q @ uz) ** 2) for q, a in pts)
    z0 = float(-c @ uz)
    return -abs(integ / Iw - 2 * z0)


def eixos(sec) -> list:
    """[(I, c, vetor, aba)] do eixo principal maior e do menor: c até o talão ou a ponta de uma aba na meia espessura
    (o maior, asd89_formas.eixos_l) e o comprimento da aba cuja ponta é a mais afastada (b/t da F10-6)."""
    from .aisc_cantoneira import _contorno
    from .asd89_formas import eixos_l
    p = _contorno(sec)
    pontas = [((p[1] + p[2]) / 2 * [1.0, -1.0], sec.d), ((p[4] + p[5]) / 2 * [1.0, -1.0], sec.bf)]
    out = []
    for I, c, n in eixos_l(sec):
        aba = max(pontas, key=lambda q: abs(q[0][1] * n[1] - q[0][0] * n[0]))[1]
        out.append((I, c, n, aba))
    return out


def _f10_2_3(My: float, Mcr: float) -> float:
    if My / Mcr <= 1:
        return (1.92 - 1.17 * math.sqrt(My / Mcr)) * My
    return (0.92 - 0.17 * Mcr / My) * Mcr


def flexao(sec, E: float, Fy: float, Lb: float, Cb: float, I: float, c: float, perna: float, maior: bool,
           rz: float, edicao: int = 16) -> tuple[float, dict]:
    """Mn (F10) no eixo principal maior (maior=True) ou menor da cantoneira desigual; I e c do eixo (eixos_l), perna
    = comprimento da aba cuja ponta governa c (b/t da F10-6)."""
    t = min(sec.tf or sec.tw, sec.tw or sec.tf)
    S = I / c
    My = Fy * S
    Mn, eq = (My, "F10-1 (≤ My, 360-22)") if maior and edicao >= 22 else (1.5 * My, "F10-1")
    info = {"My": My, "S": S, "S_ref": "meia"}
    if maior:
        Iz = sec.A * rz ** 2
        bw = beta_w(sec.d, sec.bf, t)
        Mcr = Cb * math.pi ** 2 / 2 * E * Iz / Lb ** 2 * (math.sqrt(bw ** 2 + C_FLT * (Lb * t / rz) ** 2) + bw)
        ltb = {"My": Fy * sec.Sx, "S": sec.Sx, "S_ref": "geometrico"} if edicao >= 22 else info
        Mltb = _f10_2_3(ltb["My"], Mcr)
        if Mltb < Mn:
            Mn, eq, info = Mltb, "F10-2" if ltb["My"] <= Mcr else "F10-3", ltb
        info = dict(info, Mcr=Mcr, beta_w=bw)
    lam = perna / t
    if lam > 0.54 * math.sqrt(E / Fy):
        Mlb = My * (2.43 - 1.72 * lam * math.sqrt(Fy / E))   # F10-6 (o SAP2000 26 também acima de λr)
        if Mlb < Mn:
            Mn, eq = Mlb, "F10-6"
            info = dict(info, My=My, S=S, S_ref="meia")
    return Mn, {"eq": eq, "I": I, **info}
