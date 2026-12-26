"""Passo a passo do tubo retangular (Box/Tube) pela AISC 360-16 e 360-22 — as contas de nucleo/normas/aisc_tubo_ret
escritas com os números da barra (compressão E3/E7, flexão F7 nos dois eixos, cortante G4 e torção H3)."""
from __future__ import annotations

import math

from nucleo.normas import aisc_tubo_ret as BX
from nucleo.passo.base import _eq, _fator_aisc, _n, _op_fator, _txt_valor


def _compressao(doc, sec, E, Fy, L, fator, metodo, gm, txt_f) -> dict:
    Lx, Ly = sec.kx * L, sec.ky * L
    doc.par("1. Compressão — flambagem por flexão (capítulo E; seção fechada: sem torção nem flexo-torção).",
            negrito=True)
    _eq(doc, f"L.cx/r.x = {_n(Lx, 0)}/{_n(sec.rx, 2)} = {_n(Lx / sec.rx, 1)}; L.cy/r.y = {_n(Ly, 0)}/{_n(sec.ry, 2)}"
             f" = {_n(Ly / sec.ry, 1)}")
    Pn, dc = BX.compressao(sec, E, Fy, L)
    Fe, Fcr = dc["Fe"], dc["Fcr"]
    _eq(doc, f"F.e = pi^2*E/(L.c/r)^2 = {_n(Fe, 1)}'MPa", "  (E3-4, o menor dos dois eixos)")
    if Fy / Fe <= 2.25:
        _eq(doc, f"F.cr = 0.658^(F.y/F.e)*F.y = 0.658^({_n(Fy, 1)}/{_n(Fe, 1)})*{_n(Fy, 1)} = {_n(Fcr, 1)}'MPa",
            "  (E3-2)")
    else:
        _eq(doc, f"F.cr = 0.877*F.e = {_n(Fcr, 1)}'MPa", "  (E3-3)")
    D, B, tf, tw = BX.paredes(sec)
    s = math.sqrt(E / Fy)
    lr = BX.LAMR_E7 * s
    lim = lr * math.sqrt(Fy / Fcr)
    _eq(doc, f"lambda.r*sqrt(F.y/F.cr) = 1.49*sqrt(E/F.y)*sqrt(F.y/F.cr) = {_n(lim, 2)}",
        "  (E7.1; b = B − 2t e h = D − 2t, como o SAP2000)")
    for nome, b, t in (("mesa", B - 2 * tw, tf), ("alma", D - 2 * tf, tw)):
        lam = b / t
        if lam <= lim:
            _eq(doc, f"lambda.{nome} = {_n(b, 1)}/{_n(t, 2)} = {_n(lam, 2)} <= {_n(lim, 2)}", "  (parede inteira)")
            continue
        Fel = (BX.C2 * lr / lam) ** 2 * Fy
        x = math.sqrt(Fel / Fcr)
        _eq(doc, f"lambda.{nome} = {_n(b, 1)}/{_n(t, 2)} = {_n(lam, 2)} > {_n(lim, 2)}", "  (parede esbelta)")
        _eq(doc, f"F.el = (c.2*lambda.r/lambda)^2*F.y = ({_n(BX.C2, 4)}*{_n(lr, 2)}/{_n(lam, 2)})^2*{_n(Fy, 1)} = "
                 f"{_n(Fel, 1)}'MPa", "  (E7-5)")
        _eq(doc, f"b.e = b*(1 - c.1*sqrt(F.el/F.cr))*sqrt(F.el/F.cr) = {_n(b * (1 - BX.C1 * x) * x, 1)}'mm",
            "  (E7-3, c1 = 0,18)")
    _eq(doc, f"A.e = {_n(dc['Ae'], 1)}'mm^2", "  (A − Σ(b − be)·t nas 4 paredes)")
    _eq(doc, f"P.n = F.cr*A.e = {_n(Fcr, 1)}*{_n(dc['Ae'], 1)}/1000 = {_n(Pn / 1e3, 2)}'kN", "  (E7-1)")
    out = {"Pc_c": fator("c") * Pn, "Pc_t": fator("t") * Fy * sec.A}
    _eq(doc, f"P.c = P.n{_op_fator(metodo, gm, 'c')} = {_n(out['Pc_c'] / 1e3, 2)}'kN",
        f"  (Pn {txt_f}{_txt_valor(metodo, gm, 'c')})")
    doc.par("Tração (D2-1, escoamento da seção bruta):")
    _eq(doc, f"P.ct = F.y*A.g{_op_fator(metodo, gm, 't')} = {_n(Fy, 1)}*{_n(sec.A, 1)}{_op_fator(metodo, gm, 't')}"
             f"/1000 = {_n(out['Pc_t'] / 1e3, 2)}'kN")
    return out


def _flexao(doc, sec, E, Fy, eixo, fator, metodo, gm, ed=16) -> float:
    Mn, d = BX.flexao(sec, E, Fy, eixo, ed)
    nome, Z, S = ("maior (33)", sec.Zx, sec.Sx) if eixo == 3 else ("menor (22)", sec.Zy, sec.Sy)
    doc.par(f"{2 if eixo == 3 else 3}. Flexão no eixo {nome} — F7 (escoamento, flambagem local da mesa e da alma; "
            "o tubo retangular não tem flambagem lateral com torção no SAP2000).", negrito=True)
    s = math.sqrt(E / Fy)
    _eq(doc, f"M.p = F.y*Z = {_n(Fy, 1)}*{_n(Z, 0)}/10^6 = {_n(d['Mp'] / 1e6, 2)}'kN*'m", "  (F7-1)")
    _eq(doc, f"lambda.f = {_n(d['lam_mesa'], 2)}; lambda.pf = 1.12*sqrt(E/F.y) = {_n(1.12 * s, 2)}; lambda.rf = "
             f"1.49*sqrt(E/F.y) = {_n(1.49 * s, 2)}", "  (mesa comprimida)")
    if d["lam_mesa"] <= 1.12 * s:
        _eq(doc, f"M.FLB = M.p = {_n(d['Mflb'] / 1e6, 2)}'kN*'m", "  (mesa compacta)")
    elif d["lam_mesa"] <= 1.49 * s and ed >= 22:
        _eq(doc, f"M.FLB = M.p - (M.p - F.y*S)*(lambda.f - lambda.pf)/(lambda.rf - lambda.pf) = "
                 f"{_n(d['Mflb'] / 1e6, 2)}'kN*'m", "  (F7-2 da 360-22, mesa não compacta)")
    elif d["lam_mesa"] <= 1.49 * s:
        _eq(doc, f"M.FLB = M.p - (M.p - F.y*S)*(3.57*lambda.f*sqrt(F.y/E) - 4.0) = {_n(Fy, 1)}*{_n(S, 0)} → "
                 f"M.FLB = {_n(d['Mflb'] / 1e6, 2)}'kN*'m", "  (F7-2, mesa não compacta)")
    else:
        _eq(doc, f"b.e = 1.92*t*sqrt(E/F.y)*(1 - 0.34/lambda.f*sqrt(E/F.y)) <= b; M.FLB = F.y*S.eff = "
                 f"{_n(d['Mflb'] / 1e6, 2)}'kN*'m", "  (F7-3/F7-4, mesa esbelta; Seff na fibra comprimida)")
    _eq(doc, f"lambda.w = {_n(d['lam_alma'], 2)}; lambda.pw = 2.42*sqrt(E/F.y) = {_n(2.42 * s, 2)}", "  (alma)")
    if d["lam_alma"] <= 2.42 * s:
        _eq(doc, f"M.WLB = M.p = {_n(d['Mwlb'] / 1e6, 2)}'kN*'m", "  (alma compacta)")
    elif ed >= 22:
        _eq(doc, f"M.WLB = M.p - (M.p - F.y*S)*(lambda.w - lambda.pw)/(5.70*sqrt(E/F.y) - lambda.pw) = "
                 f"{_n(d['Mwlb'] / 1e6, 2)}'kN*'m", "  (F7-6 da 360-22, como o SAP2000)")
    else:
        _eq(doc, f"M.WLB = M.p - (M.p - F.y*S)*(0.305*lambda.w*sqrt(F.y/E) - 0.738) = {_n(d['Mwlb'] / 1e6, 2)}"
                 "'kN*'m", "  (F7-5; o SAP2000 usa a mesma na alma esbelta)")
    Mc = fator("b") * Mn
    _eq(doc, f"M.n = min(M.p, M.FLB, M.WLB) = {_n(Mn / 1e6, 2)}'kN*'m; M.c = M.n{_op_fator(metodo, gm, 'b')} = "
             f"{_n(Mc / 1e6, 2)}'kN*'m")
    return Mc


def flambagem_box(doc, sec, E, nu, Fy, L, norma="AISC 360-16", metodo="ASD") -> dict:
    """Contas do tubo retangular; devolve Pc_c, Pc_t, Mcx, Mcy, Vc2, Vc3 e Tc (os mesmos números da verificação)."""
    fator, txt_f, _, gm = _fator_aisc(norma, metodo)
    out = _compressao(doc, sec, E, Fy, L, fator, metodo, gm, txt_f)
    ed = 22 if "22" in str(norma) else 16
    out["Mcx"] = _flexao(doc, sec, E, Fy, 3, fator, metodo, gm, ed)
    out["Mcy"] = _flexao(doc, sec, E, Fy, 2, fator, metodo, gm, ed)
    doc.par("4. Cortante — G4 (Aw = 2·h·t, kv = 5, Cv2 pela G2-9 a G2-11).", negrito=True)
    Vn2, Vn3 = BX.cortante(sec, E, Fy)
    out["Vc2"], out["Vc3"] = fator("v") * Vn2, fator("v") * Vn3
    _eq(doc, f"V.c2 = {_n(out['Vc2'] / 1e3, 2)}'kN; V.c3 = {_n(out['Vc3'] / 1e3, 2)}'kN",
        f"  (Vn {txt_f}{_txt_valor(metodo, gm, 'v')})")
    doc.par("5. Torção — H3.1 (interação H3-6 quando Tr > 0,2·Tc).", negrito=True)
    Tn, dt = BX.torcao(sec, E, Fy)
    out["Tc"] = fator("v") * Tn
    _eq(doc, f"C = 2*(B - t)*(D - t)*t - 4.5*(4 - pi)*t^3 = {_n(dt['C'], 0)}'mm^3; h/t = {_n(dt['h_t'], 2)}; "
             f"F.cr = {_n(dt['Fcr'], 1)}'MPa", "  (H3-3 a H3-5)")
    _eq(doc, f"T.c = F.cr*C{_op_fator(metodo, gm, 'v')} = {_n(out['Tc'] / 1e6, 3)}'kN*'m")
    return out
