"""AISC 360-16 para cantoneira simples (Shape "Angle"), chamada por aisc360_16.verificar_barra (17/dez: treliça de
cantoneiras — antes a cantoneira era analisada mas ficava sem verificação).

- Tração: D2 (escoamento da seção bruta, Fy·Ag; ruptura da seção líquida depende da ligação — não verificada).
- Compressão: E3 no eixo principal fraco (r = rz, K = 1) e E4 (flexo-torção nos eixos principais, menor raiz da
  E4-4), como o SAP2000 — sem a E5 (esbeltez efetiva de cantoneira ligada por uma aba, que o SAP2000 não usa).
  Aba esbelta: E7 (c1 = 0,22, c2 = 1,49). Cw na E4 = t³·(b'³ + d'³)/36 (erros-19).
- Flexão nos eixos PRINCIPAIS (o momento M2/M3 da análise é projetado em w e z pelo I23): F10-1 escoamento 1,5·My,
  F10-2/3 flambagem lateral no eixo maior (abas iguais: Mcr = 9·E·A·rz·t·Cb/(8·Lb); abas desiguais: F10-5 com βw = 0,
  aproximação) e F10-6/7 flambagem local da aba (Sc = módulo elástico até a ponta).
- Interação H2-1 (soma linear das razões; seção assimétrica) com os momentos nos eixos principais (x = w maior,
  y = z menor), Cb ≤ 1,5 — como o SAP2000 (24/dez: compressão sem a E5, flexo-torção E4, eixos w/z do SAP2000)."""
from __future__ import annotations

import math

import numpy as np

from nucleo.normas.aisc360_16 import _fcr_flexao as _fcr, pc_tracao   # E3-2/E3-3 (a mesma de lá)
from nucleo.normas.aisc_esbeltez import C2_MESA
from nucleo.normas.g_torcao import G_AISC
# c2 da E7.1 na cantoneira simples e dupla = a expressão exata (1,4854, c1 = 0,22), como no I/U soldado (erros-18).
# O erros-19 tinha posto 1,49 da tabela porque com a exata o Pc das abas esbeltas ficava 0,2 % abaixo do SAP2000 —
# era o G: com o G do material E/(2(1 + ν)) no lugar dos 11 200 ksi fixos do SAP2000 (erros-30) os dois erros se
# compensavam. Com G_AISC e o c2 exato: as seis L iguais (< 1e-5) e as seis 2L 0 a −0,075 %
C2_CANTONEIRA = C2_MESA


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
    # I_n = nᵀ K n, n = (n2, n3); I23 na convenção do SAP2000 (o do modelo), com o contorno espelhado em 2 — 24/dez:
    # com −I23 e o contorno direto os eixos w e z saíam trocados em relação aos do SAP2000 (MrMajorDsgn/MrMinorDsgn)
    K = np.array([[sec.Iy, I23], [I23, sec.Ix]])
    val, vec = np.linalg.eigh(K)
    pts = _contorno(sec) * [1.0, -1.0]
    out = []
    for k in (1, 0):                                               # maior, depois menor
        n2, n3 = vec[:, k]
        dist = np.abs(pts[:, 1] * n3 - pts[:, 0] * n2)
        out.append((float(val[k]), float(val[k] / dist.max()), np.array([n2, n3])))
    return out


def cw_cantoneira(sec) -> float:
    """Cw da cantoneira: o da seção, ou t³·(b'³ + d'³)/36 com as abas pela linha média (b' = b − t/2) — o SAP2000 26
    põe esse Cw na E4 (erros-19: com Cw = 0 o Fe da flexo-torção saía 2 a 13 % abaixo, mais nas abas largas e curtas,
    e o Pc das abas esbeltas até 8 % abaixo do SAP2000)."""
    if sec.Cw:
        return sec.Cw
    d, b, tf, tw = sec.d, sec.bf or sec.d, sec.tf or sec.tw, sec.tw or sec.tf
    return (tw ** 3 * (d - tf / 2) ** 3 + tf ** 3 * (b - tw / 2) ** 3) / 36


def _fe_flexo_torcao(sec, E, G, L, eixos) -> float:
    """Fe de flexo-torção (E4-4: menor raiz da cúbica; abas iguais = E4-3) nos eixos principais, com KL = L nos dois
    (o máximo de L22 e L33, como o SAP2000) e o centro de cisalhamento no encontro das linhas médias das abas."""
    (Iw, _, nw), (Iz, _, nz) = eixos
    d, b, tf, tw = sec.d, sec.bf or sec.d, sec.tf or sec.tw, sec.tw or sec.tf
    h, w = d / 2, b / 2
    a1, a2 = (b - tw) * tf, d * tw                               # aba de baixo (sem o canto) e a vertical inteira
    zc = (a1 * (-w + (b - tw) / 2) + a2 * (w - tw / 2)) / (a1 + a2)
    yc = (a1 * (-h + tf / 2) + a2 * 0.0) / (a1 + a2)
    sc = np.array([w - tw / 2 - zc, -h + tf / 2 - yc])           # (z ao longo de 3, y ao longo de 2) − centroide
    v = np.array([-sc[1], sc[0]])                                # (n2, n3), contorno espelhado em 2 (principais)
    xo, yo = float(v @ nw), float(v @ nz)
    A = sec.A
    ro2 = xo ** 2 + yo ** 2 + (Iw + Iz) / A
    Fex, Fey = math.pi ** 2 * E * Iw / (A * L ** 2), math.pi ** 2 * E * Iz / (A * L ** 2)
    Fez = (math.pi ** 2 * E * cw_cantoneira(sec) / L ** 2 + G * sec.J) / (A * ro2)
    cx, cy = xo ** 2 / ro2, yo ** 2 / ro2
    # (F − Fex)(F − Fey)(F − Fez) − F²(F − Fey)·cx − F²(F − Fex)·cy = 0
    p = np.polysub(np.polymul(np.polymul([1, -Fex], [1, -Fey]), [1, -Fez]),
                   np.polyadd(np.polymul([cx, 0, 0], [1, -Fey]), np.polymul([cy, 0, 0], [1, -Fex])))
    raizes = [r.real for r in np.roots(p) if abs(r.imag) < 1e-9 * max(1.0, abs(r)) and r.real > 0]
    return min(raizes) if raizes else math.inf


def compressao(sec, E, Fy, L, rz, G=None, eixos=None) -> tuple[float, dict]:
    """E3 no eixo principal fraco (r = rz) e E4 (flexo-torção), como o SAP2000 (24/dez: a E5 — esbeltez efetiva de
    cantoneira ligada por uma aba — não entra no SAP2000; com ela a razão dos banzos saía até 30 % acima)."""
    klr = L / rz
    Fe, modo = math.pi ** 2 * E / klr ** 2, "E3 (eixo z)"
    if G and eixos:
        fet = _fe_flexo_torcao(sec, E, G, L, eixos)
        if fet < Fe:
            Fe, modo = fet, "E4 (flexo-torção)"
    Fcr = _fcr(Fy, Fe)
    Ae = sec.A
    lam_r = 0.45 * math.sqrt(E / Fy)
    for b, t in ((sec.d, sec.tw), (sec.bf, sec.tf)):              # E7.1 elementos não enrijecidos (abas)
        lam = b / t
        if lam > lam_r * math.sqrt(Fy / Fcr):
            Fel = (C2_CANTONEIRA * lam_r / lam) ** 2 * Fy
            be = b * (1 - 0.22 * math.sqrt(Fel / Fcr)) * math.sqrt(Fel / Fcr)
            Ae -= (b - be) * t
    dc = {"Fe": Fe, "Fcr": Fcr, "Ae": Ae, "modo": modo, "KL/r": klr}
    return Fcr * Ae, dc


def flexao(sec, E, Fy, Lb, Cb, I, S, maior: bool, rz, edicao: int = 16) -> tuple[float, dict]:
    """F10 no eixo principal maior (maior=True) ou menor. AISC 360-22 (edicao=22), cantoneira de abas iguais, como o
    SAP2000 26 (erros-12, medido: Mc no eixo maior ≈ 0,65–0,70 × o da 360-16, razão 7,4 % abaixo): Mcr =
    0,46·E·b²·t²·Cb/Lb e, na F10-2/F10-3, My = Fy × o módulo elástico do eixo geométrico (S33); F10-1 = 1,5·My
    principal. AISC 360-16, abas iguais (erros-20, SAP2000 26): o mesmo Mcr e My = Fy·Iw/c com c até a ponta da aba na
    meia espessura (também na F10-1); Cb = 1 (em verificar)."""
    My = Fy * S
    Mn, eq = 1.5 * My, "F10-1"
    info = {"My": My, "S": S, "S_ref": "extrema"}          # o My e o S da equação que governa (passo a passo)
    if maior:
        t = min(sec.tf, sec.tw)
        ltb = info
        if edicao >= 22 and abs(sec.d - sec.bf) <= 1e-6 * sec.d:
            ltb = {"My": Fy * sec.Sx, "S": sec.Sx, "S_ref": "geometrico"}
            Mcr = 0.46 * E * sec.d ** 2 * t ** 2 * Cb / Lb
            from .asd89_formas import eixos_l               # erros-40: o SAP2000 26 limita em My (meia espessura),
            Sm = I / eixos_l(sec)[0][1]                      # não 1,5·My — balanço curto L 76×6,4 de 0,3 m: 1,0 %
            info = {"My": Fy * Sm, "S": Sm, "S_ref": "meia"}
            Mn, eq = Fy * Sm, "F10-1 (≤ My, 360-22)"
        elif abs(sec.d - sec.bf) <= 1e-6 * sec.d:   # 360-16, abas iguais: como o SAP2000 26 (erros-20)
            from .asd89_formas import eixos_l
            Sm = I / eixos_l(sec)[0][1]                          # S até a ponta da aba na meia espessura
            info = ltb = {"My": Fy * Sm, "S": Sm, "S_ref": "meia"}
            Mn = 1.5 * Fy * Sm                                    # F10-1 com o mesmo My (treliça de L, diagonais)
            Mcr = 0.46 * E * sec.d ** 2 * t ** 2 * Cb / Lb
        else:
            Iz = sec.A * rz ** 2
            Mcr = 4.9 * E * Iz * Cb / Lb ** 2 * math.sqrt(0.052 * (Lb * t / rz) ** 2)
        Myl = ltb["My"]
        Mltb = min((1.92 - 1.17 * math.sqrt(Myl / Mcr)) * Myl, Mn) if Myl / Mcr <= 1 else \
            (0.92 - 0.17 * Mcr / Myl) * Mcr
        if Mltb < Mn:
            Mn, eq, info = Mltb, "F10-2" if Myl / Mcr <= 1 else "F10-3", ltb
        info = dict(info, Mcr=Mcr)
    lam = max(sec.d / sec.tw, sec.bf / sec.tf)
    lp, lr = 0.54 * math.sqrt(E / Fy), 0.91 * math.sqrt(E / Fy)
    if lam > lp:
        Mlb = Fy * S * (2.43 - 1.72 * lam * math.sqrt(Fy / E)) if lam <= lr else 0.71 * E / lam ** 2 * S
        if Mlb < Mn:
            Mn, eq = Mlb, "F10-6" if lam <= lr else "F10-7"
            info = dict(info, My=Fy * S, S=S, S_ref="extrema")
    return Mn, {"eq": eq, "I": I, **info}


def _m3_sem_ruido(pts) -> list:
    """[(x, M3)] com M3 = 0 quando ele é só ruído da análise (≤ 10⁻⁹ × o maior |M2|, |M3|) — erros-20: balanço de
    cantoneira com momento só em M2 ficava com Cb 1,31 ou 1,5 tirado do ruído (~10⁻⁸ N·mm) e Mc até 6 % acima do
    SAP2000 26, que dá Cb = 1."""
    ref = max((max(abs(p["M2"]), abs(p["M3"])) for p in pts), default=0.0)
    if max((abs(p["M3"]) for p in pts), default=0.0) <= 1e-9 * ref:
        return [(p["x"], 0.0) for p in pts]
    return [(p["x"], p["M3"]) for p in pts]


def verificar(sec, E: float, nu: float, Fy: float, L: float, estacoes: dict, fator, resultado, cb,
              edicao: int = 16) -> object:
    """Razão máxima (H2-1 nos eixos principais) da cantoneira; fator(k) = 1/Ω ou φ; resultado = classe
    Resultado; cb = função Cb(momentos, L) de aisc360_16; L = comprimento da barra. Comprimentos como o SAP2000 26
    (erros-40, sobrescritas medidas uma a uma): compressão L·máx(kx, ky) (XL·K2; o KLTB e o XLLTB não entram), F10
    Lb = L·máx(XLMajor, XLMinor) (sem K2, KLTB e XLLTB) e Cb sobrescrito usado também na 360-16 (antes: L·máx(kx, ky,
    kz) em tudo e Cb = 1 — razões até 125 % acima com KLTB 1,5 e 7 % com Cb 1,6)."""
    (Iw, Sw, nw), (Iz, Sz, nz) = principais(sec, getattr(sec, "I23", 0.0))
    rz = math.sqrt(Iz / sec.A)
    eixos = principais(sec, getattr(sec, "I23", 0.0))
    k2 = getattr(sec, "k2", (1.0, 1.0))
    Lc, Lb = L * max(sec.kx, sec.ky), L * max(sec.kx / k2[0], sec.ky / k2[1])
    Pnc, dc = compressao(sec, E, Fy, Lc, rz, G_AISC, eixos)    # 11 200 ksi como o SAP2000 26 (erros-30)
    Pc_c, Pc_t = fator("c") * Pnc, pc_tracao(sec, Fy, fator)
    desigual = abs(sec.d - sec.bf) > 1e-6 * sec.d
    if desigual:                                     # abas desiguais: fibras e F10 do SAP2000 (erros-40)
        from .aisc_cantoneira_desigual import eixos as eixos_d, flexao as flexao_d
        (_, cw_, _, pw), (_, cz_, _, pz) = eixos_d(sec)
        Mnz, dz = flexao_d(sec, E, Fy, Lb, 1.0, Iz, cz_, pz, False, rz, edicao)
    else:
        Mnz, dz = flexao(sec, E, Fy, Lb, 1.0, Iz, Sz, False, rz)
    Mcz = fator("b") * Mnz
    melhor = resultado()
    for combo, pts in estacoes.items():
        Mw_x = [(p["x"], p["M2"] * nw[0] + p["M3"] * nw[1]) for p in pts]
        # F10: Cb ≤ 1,5 (o SAP2000 limita assim); na 360-22 o SAP2000 26 tira o Cb do M3 (eixo geométrico, o mesmo do
        # S33 da F10-2/F10-3), não do momento no eixo principal maior (erros-18: 13 de 39 barras da treliça de L); na
        # 360-16 o SAP2000 26 usa Cb = 1 na cantoneira simples (erros-20: as 39 da treliça de L e 6 balanços)
        if getattr(sec, "cb_fixo", 0.0):            # Cb sobrescrito: também na 360-16, sem o limite 1,5 (erros-40)
            Cb = sec.cb_fixo
        elif edicao >= 22:
            from .sobrescritas import cb_da_secao     # XLLTB < 1: Cb no trecho centrado (erros-40, como o I)
            Cb = min(cb_da_secao(sec, _m3_sem_ruido(pts), L, cb), 1.5)
        else:
            Cb = 1.0
        if desigual:
            Mnw, dw = flexao_d(sec, E, Fy, L * sec.kz, Cb, Iw, cw_, pw, True, rz, edicao)
        else:
            Mnw, dw = flexao(sec, E, Fy, Lb, Cb, Iw, Sw, True, rz, edicao)
        Mcw = fator("b") * Mnw
        for p, (_, mw) in zip(pts, Mw_x):
            P = p["P"]
            Pr, Pc = (-P, Pc_c) if P < 0 else (P, Pc_t)
            Mrw, Mrz = abs(mw), abs(p["M2"] * nz[0] + p["M3"] * nz[1])
            r, eq = Pr / Pc + Mrw / Mcw + Mrz / Mcz, "H2-1"     # seção assimétrica: H2-1 (soma linear), como o SAP2000
            if r > melhor.razao:
                melhor = resultado(r, eq, p["x"], combo, {
                    "Pr": P, "Pc": Pc * (-1 if P < 0 else 1), "Mrx": Mrw, "Mcx": Mcw, "Mry": Mrz, "Mcy": Mcz,
                    "Cb": Cb, "compressao": dc, "flexao_x": dw, "flexao_y": dz, "eixos": "principais (w, z)",
                    "rz": rz})
    return melhor
