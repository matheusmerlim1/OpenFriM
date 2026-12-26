"""AISC 360-16/360-22 F4 e F5: perfil I duplamente simétrico com alma NÃO compacta (F4) ou esbelta (F5) na flexão
em torno do eixo forte — como o SAP2000 26 (erros-14: I paramétricos com h/tw 121 e 125, Mn do programa pela F2/F3
2 % acima do dele). h = d − 2·tf (sem raios), hc = h, Sxc = Sxt = Sx, FL = 0,7·Fy (Sxt/Sxc = 1).

F4: Rpc (F4-9b) = Mp/Myc − (Mp/Myc − 1)·(λ − λpw)/(λrw − λpw) ≤ Mp/Myc, Mp = Fy·Zx ≤ 1,6·Fy·Sx; escoamento Rpc·Myc
(F4-1); FLT com rt = bfc/√(12·(1 + aw/6)) (F4-11), Lp = 1,1·rt·√(E/Fy) (F4-7), Lr (F4-8; J = 0 se Iyc/Iy ≤ 0,23);
flambagem local da mesa (F4-13; esbelta F4-14 0,9·E·kc·Sx/λ²).
F5: Rpg (F5-6) = 1 − aw/(1 200 + 300·aw)·(hc/tw − 5,7·√(E/Fy)) ≤ 1, aw ≤ 10; FLT Fcr (F5-3/F5-4, Lr = π·rt·√(E/0,7Fy));
mesa (F5-8/F5-9)."""
from __future__ import annotations

import math


def _kc(sec) -> float:
    return min(max(4 / math.sqrt((sec.d - 2 * sec.tf) / sec.tw), 0.35), 0.76)


def alma_nao_compacta(sec, E, Fy) -> bool:
    """I com h/tw acima de λpw = 3,76·√(E/Fy) (Tab. B4.1b caso 15): F4 ou F5 no lugar da F2/F3."""
    return sec.forma == "I/Wide Flange" and bool(sec.tw) and (sec.d - 2 * sec.tf) / sec.tw > 3.76 * math.sqrt(E / Fy)


def flexao_f4_f5(sec, E, Fy, Lb, Cb, lp_f, lr_f) -> tuple[float, dict]:
    """Mn do eixo forte pela F4 (alma não compacta) ou F5 (esbelta); lp_f, lr_f = λp, λr da mesa (soldado/laminado)."""
    h = sec.d - 2 * sec.tf
    lam_w = h / sec.tw
    lpw, lrw = 3.76 * math.sqrt(E / Fy), 5.70 * math.sqrt(E / Fy)
    lam_f = sec.bf / (2 * sec.tf)
    aw = h * sec.tw / (sec.bf * sec.tf)
    rt = sec.bf / math.sqrt(12 * (1 + aw / 6))
    Lp = 1.1 * rt * math.sqrt(E / Fy)
    Sx, kc = sec.Sx, _kc(sec)
    if lam_w <= lrw:                                         # F4
        Myc = Fy * Sx
        Mp = min(Fy * sec.Zx, 1.6 * Myc)
        Rpc = min(Mp / Myc - (Mp / Myc - 1) * (lam_w - lpw) / (lrw - lpw), Mp / Myc)
        FL = 0.7 * Fy
        h0 = sec.d - sec.tf
        Iyc = sec.tf * sec.bf**3 / 12
        J = 0.0 if Iyc / sec.Iy <= 0.23 else sec.J
        jc = J / (Sx * h0)
        Lr = 1.95 * rt * E / FL * math.sqrt(jc + math.sqrt(jc**2 + 6.76 * (FL / E) ** 2))
        Mmax = Rpc * Myc
        if Lb <= Lp:
            M1, eq = Mmax, "F4-1"
        elif Lb <= Lr:
            M1, eq = Mmax - (Mmax - FL * Sx) * (Lb - Lp) / (Lr - Lp), "F4-2"
        else:
            M1, eq = math.pi**2 * E / (Lb / rt) ** 2 * math.sqrt(1 + 0.078 * jc * (Lb / rt) ** 2) * Sx, "F4-3"
        Mltb = Mmax if eq == "F4-1" else min(Cb * M1, Mmax)
        if lam_f <= lp_f:
            Mflb = Mmax
        elif lam_f <= lr_f:
            Mflb = Mmax - (Mmax - FL * Sx) * (lam_f - lp_f) / (lr_f - lp_f)
        else:
            Mflb = 0.9 * E * kc * Sx / lam_f**2
        Mn = min(Mltb, Mflb)
        return Mn, {"eq": eq if Mltb <= Mflb else "F4-13", "Lp": Lp, "Lr": Lr, "Cb": Cb, "Mp": Mmax, "Rpc": Rpc,
                    "Mflb": Mflb, "Mltb1": M1}
    aw = min(aw, 10.0)                                       # F5
    Rpg = min(1 - aw / (1200 + 300 * aw) * (lam_w - lrw), 1.0)
    Lr = math.pi * rt * math.sqrt(E / (0.7 * Fy))
    if Lb <= Lp:
        F1 = Fy
    elif Lb <= Lr:
        F1 = Fy - 0.3 * Fy * (Lb - Lp) / (Lr - Lp)
    else:
        F1 = math.pi**2 * E / (Lb / rt) ** 2
    Fltb, eq = (Fy if Lb <= Lp else min(Cb * F1, Fy)), "F5-1"
    if lam_f <= lp_f:
        Fflb = Fy
    elif lam_f <= lr_f:
        Fflb = Fy - 0.3 * Fy * (lam_f - lp_f) / (lr_f - lp_f)
    else:
        Fflb = 0.9 * E * kc / lam_f**2
    Mn = Rpg * min(Fltb, Fflb) * Sx
    return Mn, {"eq": eq if Fltb <= Fflb else "F5-7", "Lp": Lp, "Lr": Lr, "Cb": Cb, "Mp": Rpg * Fy * Sx, "Rpg": Rpg,
                "Mflb": Rpg * Fflb * Sx, "Mltb1": Rpg * F1 * Sx}
