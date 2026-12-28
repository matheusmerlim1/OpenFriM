"""AISC 360-16 para dupla cantoneira costas com costas (Shape "Double Angle", "2L d x b x t + g" de
nucleo.trelica_perfis ou do .$2k), chamada por aisc360_16.verificar_barra (19/dez: os montantes/diagonais 2L da
treliça eram analisados mas ficavam sem razão).

Seção (convenção de trelica_perfis._dupla_cantoneira e do SAP2000): abas d verticais (eixo 2 = eixo de simetria =
"y" da norma), abas b horizontais EM CIMA (face +2, como o SAP2000 desenha a Double Angle; até 25/dez embaixo, e a
F9 saía trocada — razão até 35 % abaixo da do SAP2000); x da norma = eixo 3. M3 > 0 comprime a face +2
(nucleo.saida_sap) = abas horizontais; M3 < 0 comprime as pontas das abas verticais ("web legs" em compressão).

- Tração: D2 (escoamento da seção bruta, Fy·Ag); ruptura da seção líquida depende da ligação — não verificada.
- Compressão (K = 1, Lc = L): E3 em x (flexão no plano das abas verticais) e E4 (dupla cantoneira: flexo-torção em
  torno do eixo de simetria y, eq. E4-2 com Fcry de E3 em Lc/ry e Fcrz = G·J/(Ag·ro²)); centro de cisalhamento no
  encontro das linhas médias das abas (xo = 0, yo = centroide − t/2). Peça composta (E6): sem o espaçamento dos
  conectores a seção é tratada como UMA peça (soldada continuamente) — fica dito nos detalhes; com a_conector (mm)
  usa a esbeltez modificada (Lc/r)m = √((Lc/r)² + (Ki·a/ri)²), Ki = 0,50, se a/ri > 40. Abas esbeltas: E7.1
  (c1 = 0,22, c2 = 1,49; λr = 0,45√(E/Fy), aba horizontal em contato contínuo 0,56√(E/Fy)).
- Flexão em x (F9, duplas cantoneiras), Cb = 1: abas verticais tracionadas (M3 > 0) — escoamento Mp = Fy·Zx ≤ 1,6·My
  (F9-2), FLT F9-6/F9-7 (Lp, Lr, Mcr de F9-8 a F9-11) e flambagem local das abas horizontais (F10-6/F10-7, Sc até a
  face comprimida); abas verticais comprimidas (M3 < 0, ou em alguma estação da combinação) — Mp = 1,5·My (F9-5),
  Mcr com B negativo (F9-10/F9-13) e flambagem local das abas verticais (F10, Sc até as pontas).
- Flexão em y (M2, eixo de simetria): 1,5·Fy·Sy, flambagem lateral (Mcr = π·√(E·Ix·G·J)/L) e local das abas
  (F10-6, F6-3), como o SAP2000 26 (erros-20).
- Interação H1-1 (x = eixo 3, y = eixo 2). Sem lote (nucleo.normas.lote: preparar_lote devolve None → norma inteira)."""
from __future__ import annotations

import math

from nucleo.normas.aisc360_16 import _fcr_flexao as _fcr, pc_tracao   # E3-2/E3-3 (a mesma de lá)
from nucleo.normas.g_torcao import G_AISC
from nucleo.normas.aisc_cantoneira import C2_CANTONEIRA   # c2 exato 1,4854 (erros-30; erros-19 era 1,49)

KI = 0.50                    # E6: cantoneiras costas com costas


def geometria(sec) -> dict:
    """b (aba horizontal), g, t, yc (centroide abaixo da face das abas horizontais), yo (centroide − centro de
    cisalhamento)."""
    t = sec.tf or sec.tw
    g = float(getattr(sec, "dis", 0.0) or 0.0)
    b = (sec.bf - g) / 2
    d = sec.d
    a_h, a_v = 2 * b * t, 2 * (d - t) * t
    yc = (a_h * t / 2 + a_v * (t + (d - t) / 2)) / (a_h + a_v)
    return {"b": b, "g": g, "t": t, "yc": yc, "yo": yc - t / 2}


def compressao(sec, E, G, Fy, L, a_conector: float | None = None, Lx: float = 0.0,
               Ly: float = 0.0) -> tuple[float, dict]:
    """Pn (E3 em x, E4 de dupla cantoneira, E6 se houver espaçamento, E7 abas esbeltas) e os detalhes. Lx/Ly
    (erros-40): comprimentos de flambagem por eixo (0 = L); a torção (Fez) com L."""
    geo = geometria(sec)
    rx, ry = math.sqrt(sec.Ix / sec.A), math.sqrt(sec.Iy / sec.A)
    klx, kly = (Lx or L) / rx, (Ly or L) / ry
    nota = "peça composta tratada como uma só (soldada continuamente; E6 sem espaçamento dos conectores)"
    if a_conector:
        t, b, d = geo["t"], geo["b"], sec.d                  # ri = menor raio de UMA cantoneira (aprox. de abas)
        ri = _rz_cantoneira(d, b, t)
        if a_conector / ri > 40:
            kly = math.sqrt(kly ** 2 + (KI * a_conector / ri) ** 2)
        nota = f"E6: a = {a_conector:g} mm, ri = {ri:.2f} mm, (Lc/r)m = {kly:.1f}"
    Fcrx = _fcr(Fy, math.pi ** 2 * E / klx ** 2)
    Fey = math.pi ** 2 * E / kly ** 2
    Fcry = _fcr(Fy, Fey)
    ro2 = geo["yo"] ** 2 + (sec.Ix + sec.Iy) / sec.A
    H = 1 - geo["yo"] ** 2 / ro2
    Cw = float(getattr(sec, "Cw", 0.0) or 0.0)
    Fcrz = (math.pi ** 2 * E * Cw / L ** 2 + G * sec.J) / (sec.A * ro2)       # Fez (E4-9)
    s = Fey + Fcrz
    Fe = s / (2 * H) * (1 - math.sqrt(max(1 - 4 * Fey * Fcrz * H / s ** 2, 0.0)))     # E4-3 (simetria em y)
    Fcr_ft = _fcr(Fy, Fe)
    Fcr, modo = (Fcrx, "E3 (eixo x)") if Fcrx <= Fcr_ft else (Fcr_ft, "E4 (flexo-torção, dupla cantoneira)")
    Ae = sec.A
    raiz = math.sqrt(E / Fy)
    for larg, lam_r, n in ((sec.d, 0.45 * raiz, 2), (geo["b"], (0.56 if geo["g"] <= 0 else 0.45) * raiz, 2)):
        lam = larg / geo["t"]
        if lam > lam_r * math.sqrt(Fy / Fcr):                # E7.1, elemento não enrijecido
            Fel = (C2_CANTONEIRA * lam_r / lam) ** 2 * Fy
            be = larg * (1 - 0.22 * math.sqrt(Fel / Fcr)) * math.sqrt(Fel / Fcr)
            Ae -= n * (larg - be) * geo["t"]
    return Fcr * Ae, {"Fcr": Fcr, "Ae": Ae, "modo": modo, "KL/r": max(klx, kly), "Fcrx": Fcrx, "Fcry": Fcry,
                      "Fcrz": Fcrz, "H": H, "ro2": ro2, "nota": nota}


def _rz_cantoneira(d, b, t) -> float:
    """Raio de giração mínimo de uma cantoneira de cantos vivos d × b × t (eixo principal menor)."""
    A1, A2 = d * t, (b - t) * t
    A = A1 + A2
    xc = (A1 * t / 2 + A2 * (t + (b - t) / 2)) / A
    yc = (A1 * d / 2 + A2 * t / 2) / A
    Ix = t * d ** 3 / 12 + A1 * (d / 2 - yc) ** 2 + (b - t) * t ** 3 / 12 + A2 * (t / 2 - yc) ** 2
    Iy = d * t ** 3 / 12 + A1 * (t / 2 - xc) ** 2 + t * (b - t) ** 3 / 12 + A2 * (t + (b - t) / 2 - xc) ** 2
    Ixy = A1 * (t / 2 - xc) * (d / 2 - yc) + A2 * (t + (b - t) / 2 - xc) * (t / 2 - yc)
    Imin = (Ix + Iy) / 2 - math.hypot((Ix - Iy) / 2, Ixy)
    return math.sqrt(Imin / A)


def _aba(Fy, E, lam, S) -> tuple[float, str] | None:
    """F10-6/F10-7: flambagem local da aba (None = compacta)."""
    lp, lr = 0.54 * math.sqrt(E / Fy), 0.91 * math.sqrt(E / Fy)
    if lam <= lp:
        return None
    if lam <= lr:
        return Fy * S * (2.43 - 1.72 * lam * math.sqrt(Fy / E)), "F10-6"
    return 0.71 * E / lam ** 2 * S, "F10-7"


def _mcr(E, sec, Lb, sinal: float) -> float:
    B = sinal * 2.3 * (sec.d / Lb) * math.sqrt(sec.Iy / sec.J)
    return 1.95 * E / Lb * math.sqrt(sec.Iy * sec.J) * (B + math.sqrt(1 + B ** 2))


def flexao_x(sec, E, Fy, Lb, abas_v_comprimidas: bool, comprimidas_no_vao: bool = False) -> tuple[float, dict]:
    """Mnx (F9). abas_v_comprimidas: M3 < 0 na estação; comprimidas_no_vao: em alguma estação da combinação."""
    geo = geometria(sec)
    St = sec.Ix / (sec.d - geo["yc"])                         # até as pontas das abas verticais (face −2)
    Sb = sec.Ix / geo["yc"]                                   # até a face das abas horizontais (+2)
    My = Fy * min(St, Sb)
    if abas_v_comprimidas:                                   # F9.2(b)(2): F10-2/F10-3 com Mcr (B < 0) e My da aba
        Myc, Mcr = Fy * St, _mcr(E, sec, Lb, -1.0)
        if Myc <= Mcr:
            cands = [(min((1.92 - 1.17 * math.sqrt(Myc / Mcr)) * Myc, 1.5 * Myc), "F9-5/F10-2")]
        else:
            cands = [((0.92 - 0.17 * Mcr / Myc) * Mcr, "F10-3")]
        lb = _aba(Fy, E, sec.d / geo["t"], St)
    else:
        Mp = min(Fy * sec.Zx, 1.6 * My)
        ry = math.sqrt(sec.Iy / sec.A)
        Lp = 1.76 * ry * math.sqrt(E / Fy)
        Lr = (1.95 * (E / Fy) * math.sqrt(sec.Iy * sec.J) / sec.Sx
              * math.sqrt(2.36 * Fy / E * sec.d * sec.Sx / sec.J + 1))
        if Lb <= Lp:
            cands = [(Mp, "F9-2")]
        elif Lb <= Lr:
            cands = [(Mp - (Mp - My) * (Lb - Lp) / (Lr - Lp), "F9-6")]
        else:
            cands = [(_mcr(E, sec, Lb, 1.0), "F9-7")]
        if comprimidas_no_vao:
            cands.append((_mcr(E, sec, Lb, -1.0), "F9-10 (B < 0)"))
        lb = _aba(Fy, E, geo["b"] / geo["t"], Sb)
    if lb is not None:
        cands.append(lb)
    Mn, eq = min(cands)
    return Mn, {"eq": eq, "My": My, "S": St if abas_v_comprimidas else Sb}


def flexao_y(sec, E, Fy, edicao: int = 16, L: float = 0.0, G: float = 0.0) -> tuple[float, dict]:
    """Eixo de simetria (M2), como o SAP2000 26 (erros-20, balanços de 2L de 40×3 a 100×8, 0,5 a 4 m): My = Fy·Sy,
    Mn = 1,5·My (F10-1); flambagem lateral com Mcr = π·√(E·Ix·G·J)/L e Cb = 1 na forma da F10-2/F10-3; aba (λ = b/t)
    entre 0,54 e 0,91·√(E/Fy) F10-6, esbelta Fcr = 0,69·E/λ² (360-16) ou 0,70·E/λ² (360-22), a da F6. Antes:
    min(Fy·Zy, 1,6·Fy·Sy) e F10-7, sem flambagem lateral — Mc 3 a 26 % ACIMA do SAP2000."""
    geo = geometria(sec)
    lam = geo["b"] / geo["t"]
    r = math.sqrt(E / Fy)
    My = Fy * sec.Sy
    Mn, eq = 1.5 * My, "F10-1"
    if L > 0 and G > 0 and sec.J > 0:
        Mcr = math.pi / L * math.sqrt(E * sec.Ix * G * sec.J)
        Mltb = (1.92 - 1.17 * math.sqrt(My / Mcr)) * My if My <= Mcr else (0.92 - 0.17 * Mcr / My) * Mcr
        if Mltb < Mn:
            Mn, eq = Mltb, "F10-2" if My <= Mcr else "F10-3"
    if lam > 0.91 * r:
        lb, eq_l = (0.69 if edicao < 22 else 0.70) * E / lam ** 2 * sec.Sy, "F6-3"
    elif lam > 0.54 * r:
        lb, eq_l = My * (2.43 - 1.72 * lam / r), "F10-6"
    else:
        lb, eq_l = math.inf, ""
    if lb < Mn:
        Mn, eq = lb, eq_l
    return Mn, {"eq": eq}


def verificar(sec, E: float, nu: float, Fy: float, L: float, estacoes: dict, fator, resultado,
              a_conector: float | None = None, edicao: int = 16) -> object:
    """Razão máxima (H1-1) da dupla cantoneira; fator(k) = 1/Ω, φ ou 1/γm; resultado = classe Resultado; L =
    comprimento da barra. Comprimentos como o SAP2000 26 (erros-40, sobrescritas medidas uma a uma): compressão por
    eixo L·kx e L·ky (XL·K2) e a torção com L·máx(kx, ky) (o KLTB não entra); flexão nos dois eixos com Lb = L·kz
    (XLLTB·KLTB). Antes: L·máx(kx, ky, kz) em tudo — razão até 125 % acima com KLTB 1,5 e 11 % abaixo com XLLTB 0,5."""
    G = G_AISC                                     # 11 200 ksi como o SAP2000 26 (erros-30; ν não muda nada)
    Pnc, dc = compressao(sec, E, G, Fy, L * max(sec.kx, sec.ky), a_conector, L * sec.kx, L * sec.ky)
    Pc_c, Pc_t = fator("c") * Pnc, pc_tracao(sec, Fy, fator)
    L = L * sec.kz                                 # Lb da flexão (F9 e eixo de simetria)
    Mny, dy = flexao_y(sec, E, Fy, edicao, L, G)
    Mcy = fator("b") * Mny
    melhor = resultado()
    for combo, pts in estacoes.items():
        mmax = max((abs(p["M3"]) for p in pts), default=0.0)
        # M3 só de ruído da análise (≤ 10⁻⁹ × o maior |M2|, |M3|) = sem momento em x: H1 e abas verticais não
        # comprimidas, como o SAP2000 26 (erros-20: com momento só em M2 o sinal do ruído escolhia a H2-1)
        ruido = 1e-9 * max(mmax, max((abs(p["M2"]) for p in pts), default=0.0))
        comp = any(p["M3"] < -max(1e-6 * mmax, ruido) for p in pts) if mmax > ruido else False
        Mpos, dpos = flexao_x(sec, E, Fy, L, True)
        Mneg, dneg = flexao_x(sec, E, Fy, L, False, comp)
        for p in pts:
            P = p["P"]
            Pr, Pc = (-P, Pc_c) if P < 0 else (P, Pc_t)
            neg = p["M3"] < -ruido
            Mcx, dx = (fator("b") * Mpos, dpos) if neg else (fator("b") * Mneg, dneg)
            Mrx, Mry = abs(p["M3"]), abs(p["M2"])
            a = Pr / Pc
            mx, my = Mrx / Mcx, Mry / Mcy
            if neg:                                          # abas verticais comprimidas: H2-1 (como o SAP2000)
                r, eq = a + mx + my, "H2-1"
            else:
                r, eq = (a + 8 / 9 * (mx + my), "H1-1a") if a >= 0.2 else (a / 2 + mx + my, "H1-1b")
            if r > melhor.razao:
                melhor = resultado(r, eq, p["x"], combo, {
                    "Pr": P, "Pc": Pc * (-1 if P < 0 else 1), "Mrx": Mrx, "Mcx": Mcx, "Mry": Mry, "Mcy": Mcy,
                    "Cb": 1.0, "compressao": dc, "flexao_x": dx, "flexao_y": dy})
    return melhor
