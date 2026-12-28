"""AISC 360-16/22 para o perfil T (Shape "Tee": t3 = altura total, t2 = largura da mesa, mesa EM CIMA na face +2,
como o SAP2000 desenha a Tee), chamada por aisc360_16.verificar_barra — erros-33 (27/dez): o SAP2000 26 verifica o T
e o programa só avisava "SEM verificação". Medido no SAP2000 26 (testes/bateria_sap_formas33, T compacto, de alma
esbelta e de mesa esbelta em balanços de 2 e 6 m e pilar de 3 m).

Eixo de simetria = eixo 2 ("y" da norma), x = eixo 3. M3 > 0 comprime a mesa (alma tracionada); M3 < 0 comprime a
ponta da alma.
- Compressão (K = 1): E3 em x e E4 (flexo-torção em torno de y: Fey de E3 em Lc/ry, Fez com Cw e G·J, centro de
  cisalhamento no encontro das linhas médias da mesa e da alma); elementos esbeltos pela E7.1 (c1 = 0,22, c2 = 1,49):
  alma λr = 0,75·√(E/Fy), meia mesa λr = 0,56·√(E/Fy).
- Flexão em x (F9, Cb = 1, Sx = o MENOR módulo elástico, até a ponta da alma): alma tracionada — Mp = Fy·Zx ≤ 1,6·My,
  FLT F9-6/F9-7 e flambagem local da mesa F9-14/F9-15 (Sxc até a mesa; λpf = 0,38, λrf = 1,0·√(E/Fy)); alma
  comprimida — My (F9-4), FLT com B < 0 (Mcr ≤ My) e flambagem local da alma F9-17/F9-18/F9-19 (Fcr·Sx).
- Flexão em y (M2): 1,5·Fy·Sy, flambagem lateral Mcr = π·√(E·Ix·G·J)/L na forma da F10-2/F10-3 (como a dupla
  cantoneira, erros-20) e flambagem local da mesa pela F6 (Mp = mín(Fy·Zy; 1,6·Fy·Sy), 0,69/0,70·E/λ²·Sy).
- Interação como o SAP2000 26: 360-16 — sempre a H2-1 nos pontos da seção (ponta da alma; pontas da mesa), cada termo
  com o sinal da tensão no ponto (a M2 não dá tensão na ponta da alma); 360-22 — H2-1 na estação com a alma comprimida,
  senão H1-1 (sem o aumento da H1.2). Sem lote (nucleo.normas.lote)."""
from __future__ import annotations

import math

from nucleo.normas.aisc360_16 import _fcr_flexao as _fcr, pc_tracao
from nucleo.normas.aisc_cantoneira import C2_CANTONEIRA
from nucleo.normas.aisc_dupla_cantoneira import _mcr
from nucleo.normas.g_torcao import G_AISC


def geometria(sec) -> dict:
    """yt (centroide abaixo da face superior da mesa), yo (centroide − centro de cisalhamento), St (até a mesa),
    Sb (até a ponta da alma)."""
    d, bf, tf, tw = sec.d, sec.bf, sec.tf, sec.tw
    a_m, a_a = bf * tf, (d - tf) * tw
    yt = (a_m * tf / 2 + a_a * (tf + (d - tf) / 2)) / (a_m + a_a)
    return {"yt": yt, "yo": yt - tf / 2, "St": sec.Ix / yt, "Sb": sec.Ix / (d - yt)}


def compressao(sec, E, G, Fy, L) -> tuple[float, dict]:
    """Pn (E3 em x, E4 flexo-torção, E7 elementos esbeltos) e os detalhes."""
    geo = geometria(sec)
    rx, ry = math.sqrt(sec.Ix / sec.A), math.sqrt(sec.Iy / sec.A)
    Lx, Ly, Lz = sec.kx * L, sec.ky * L, sec.kz * L
    Fcrx = _fcr(Fy, math.pi ** 2 * E / (Lx / rx) ** 2)
    Fey = math.pi ** 2 * E / (Ly / ry) ** 2
    ro2 = geo["yo"] ** 2 + (sec.Ix + sec.Iy) / sec.A
    H = 1 - geo["yo"] ** 2 / ro2
    Fez = (math.pi ** 2 * E * (sec.Cw or 0.0) / Lz ** 2 + G * sec.J) / (sec.A * ro2)
    s = Fey + Fez
    Fe = s / (2 * H) * (1 - math.sqrt(max(1 - 4 * Fey * Fez * H / s ** 2, 0.0)))        # E4-3
    Fcr_ft = _fcr(Fy, Fe)
    Fcr, modo = (Fcrx, "E3 (eixo x)") if Fcrx <= Fcr_ft else (Fcr_ft, "E4 (flexo-torção)")
    Ae, raiz = sec.A, math.sqrt(E / Fy)
    for larg, t, lam_r, n in ((sec.d, sec.tw, 0.75 * raiz, 1), (sec.bf / 2, sec.tf, 0.56 * raiz, 2)):
        lam = larg / t
        if lam > lam_r * math.sqrt(Fy / Fcr):                # E7.1, elemento não enrijecido
            Fel = (C2_CANTONEIRA * lam_r / lam) ** 2 * Fy
            be = larg * (1 - 0.22 * math.sqrt(Fel / Fcr)) * math.sqrt(Fel / Fcr)
            Ae -= n * (larg - be) * t
    return Fcr * Ae, {"Fcr": Fcr, "Ae": Ae, "modo": modo, "KL/r": max(Lx / rx, Ly / ry), "Fcrx": Fcrx,
                      "Fez": Fez, "H": H}


def flexao_x(sec, E, Fy, Lb, alma_comprimida: bool) -> tuple[float, dict]:
    """Mnx (F9) com a alma tracionada (M3 > 0) ou comprimida (M3 < 0)."""
    geo = geometria(sec)
    Sx = min(geo["St"], geo["Sb"])
    My = Fy * Sx
    raiz = math.sqrt(E / Fy)
    if alma_comprimida:
        cands = [(My, "F9-4"), (min(_mcr(E, sec, Lb, -1.0), My), "F9-12")]
        lam = sec.d / sec.tw
        if lam <= 0.84 * raiz:
            Fcr = Fy
        elif lam <= 1.52 * raiz:
            Fcr = (1.43 - 0.515 * lam / raiz) * Fy
        else:
            Fcr = 1.52 * E / lam ** 2
        if Fcr < Fy:
            cands.append((Fcr * geo["Sb"], "F9-18" if lam <= 1.52 * raiz else "F9-19"))
    else:
        Mp = min(Fy * sec.Zx, 1.6 * My)
        ry = math.sqrt(sec.Iy / sec.A)
        Lp = 1.76 * ry * raiz
        Lr = 1.95 * (E / Fy) * math.sqrt(sec.Iy * sec.J) / Sx * math.sqrt(2.36 * Fy / E * sec.d * Sx / sec.J + 1)
        if Lb <= Lp:
            cands = [(Mp, "F9-2")]
        elif Lb <= Lr:
            cands = [(Mp - (Mp - My) * (Lb - Lp) / (Lr - Lp), "F9-6")]
        else:
            cands = [(_mcr(E, sec, Lb, 1.0), "F9-7")]
        lam, lp, lr = sec.bf / (2 * sec.tf), 0.38 * raiz, 1.0 * raiz
        if lam > lr:
            cands.append((0.7 * E * geo["St"] / lam ** 2, "F9-15"))
        elif lam > lp:
            cands.append((min(Mp - (Mp - 0.7 * Fy * geo["St"]) * (lam - lp) / (lr - lp), 1.6 * My), "F9-14"))
    Mn, eq = min(cands)
    return Mn, {"eq": eq, "My": My}


def flexao_y(sec, E, Fy, edicao: int, L: float, G: float) -> tuple[float, dict]:
    """Eixo de simetria (M2): 1,5·My, flambagem lateral e flambagem local da mesa (F6)."""
    My = Fy * sec.Sy
    Mn, eq = 1.5 * My, "F10-1"
    if L > 0 and G > 0 and sec.J > 0:
        Mcr = math.pi / L * math.sqrt(E * sec.Ix * G * sec.J)
        Mltb = (1.92 - 1.17 * math.sqrt(My / Mcr)) * My if My <= Mcr else (0.92 - 0.17 * Mcr / My) * Mcr
        if Mltb < Mn:
            Mn, eq = Mltb, "F10-2" if My <= Mcr else "F10-3"
    lam, raiz = sec.bf / (2 * sec.tf), math.sqrt(E / Fy)
    lp, lr = 0.38 * raiz, 1.0 * raiz
    Mp = min(Fy * sec.Zy, 1.6 * My)
    if lam > lr:
        lb, eq_l = (0.69 if edicao < 22 else 0.70) * E / lam ** 2 * sec.Sy, "F6-3"
    elif lam > lp:
        lb, eq_l = Mp - (Mp - 0.7 * My) * (lam - lp) / (lr - lp), "F6-2"
    else:
        lb, eq_l = math.inf, ""
    if lb < Mn:
        Mn, eq = lb, eq_l
    return Mn, {"eq": eq}


def _h2_pontos(a: float, mx: float, my: float, M3: float) -> float:
    """H2-1 nos pontos da seção: ponta da alma (sem tensão de M2) e pontas da mesa (± M2). a, mx, my ≥ 0; o sinal de
    cada termo é o da tensão no ponto (+ tração): M3 > 0 traciona a ponta da alma e comprime a mesa."""
    sa = a                                              # a já com o sinal da força (+ tração)
    sx = mx if M3 > 0 else -mx
    return max(abs(sa + sx), abs(sa - sx) + my)


def verificar(sec, E: float, nu: float, Fy: float, L: float, estacoes: dict, fator, resultado,
              edicao: int = 16) -> object:
    """Razão máxima do T; fator(k) = 1/Ω, φ ou 1/γm; resultado = classe Resultado."""
    G = G_AISC
    Pnc, dc = compressao(sec, E, G, Fy, L)
    Pc_c, Pc_t = fator("c") * Pnc, pc_tracao(sec, Fy, fator)
    Mny, dy = flexao_y(sec, E, Fy, edicao, sec.kz * L, G)
    Mcy = fator("b") * Mny
    Lb = sec.kz * L
    (Mt, dt), (Mc, dcx) = flexao_x(sec, E, Fy, Lb, False), flexao_x(sec, E, Fy, Lb, True)
    melhor = resultado()
    for combo, pts in estacoes.items():
        mmax = max((abs(p["M3"]) for p in pts), default=0.0)
        ruido = 1e-9 * max(mmax, max((abs(p["M2"]) for p in pts), default=0.0))   # M3 só de ruído = sem M3
        for p in pts:
            P, M3 = p["P"], p["M3"]
            Pc = Pc_c if P < 0 else Pc_t
            neg = M3 < -ruido
            Mcx, dx = (fator("b") * Mc, dcx) if neg else (fator("b") * Mt, dt)
            Mrx, Mry = abs(M3), abs(p["M2"])
            a, mx, my = abs(P) / Pc, Mrx / Mcx, Mry / Mcy
            if edicao < 22 or neg:
                r, eq = _h2_pontos(a if P >= 0 else -a, mx, my, M3), "H2-1"
            else:
                r, eq = (a + 8 / 9 * (mx + my), "H1-1a") if a >= 0.2 else (a / 2 + mx + my, "H1-1b")
            if r > melhor.razao:
                melhor = resultado(r, eq, p["x"], combo, {
                    "Pr": P, "Pc": Pc * (-1 if P < 0 else 1), "Mrx": Mrx, "Mcx": Mcx, "Mry": Mry, "Mcy": Mcy,
                    "Cb": 1.0, "compressao": dc, "flexao_x": dx, "flexao_y": dy})
    return melhor
