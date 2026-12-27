"""Passo a passo da flambagem e verificação pela AISC 360."""
from __future__ import annotations
import math
from nucleo.normas import aisc360_16 as A
from nucleo.normas.aisc_esbeltez import C2_ALMA, C2_MESA
from nucleo.normas.aisc_f4 import alma_nao_compacta
from nucleo.passo.aisc_f4 import passo_f4
from nucleo.passo.base import _b, _eq, _fator_aisc, _n, _op_fator, _txt_valor


def flambagem_aisc(doc, sec, E, nu, Fy, L, Cb, norma="AISC 360-16", metodo="ASD") -> dict:
    fator, txt_f, _, gm = _fator_aisc(norma, metodo)
    G = E / (2 * (1 + nu)) if gm else A.G_AISC      # AISC: 11 200 ksi como a verificação e o SAP2000 (erros-29/30)
    out = {}
    Lx, Ly, Lz = sec.kx * L, sec.ky * L, sec.kz * L
    doc.par("1. Compressão — flambagem (capítulo E). K = 1; Lc = comprimento destravado de cada eixo (membro entre "
            "nós travados, como o SAP2000: XLMajor, XLMinor, XLLTB).", negrito=True)
    _eq(doc, f"L = {_n(L, 0)}'mm; L.cx = {_n(sec.kx, 3)}*L = {_n(Lx, 0)}'mm; L.cy = {_n(sec.ky, 3)}*L = "
             f"{_n(Ly, 0)}'mm; L.cz = {_n(sec.kz, 3)}*L = {_n(Lz, 0)}'mm")
    _eq(doc, f"G = E/(2*(1 + nu)) = {_n(E, 0)}/(2*(1 + {_n(nu, 2)})) = {_n(G, 0)}'MPa" if gm else
        f"G = 11200'ksi = {_n(G, 0)}'MPa")
    _eq(doc, f"L.cx/r.x = {_n(Lx, 0)}/{_n(sec.rx, 2)} = {_n(Lx / sec.rx, 1)}")
    _eq(doc, f"L.cy/r.y = {_n(Ly, 0)}/{_n(sec.ry, 2)} = {_n(Ly / sec.ry, 1)}")
    esb = max(Lx / sec.rx, Ly / sec.ry)
    doc.par(f"Esbeltez máxima {_b(esb, 1)} {'≤' if esb <= 200 else '>'} 200 (recomendação da E2).", italico=True)
    Fex = math.pi**2 * E / (Lx / sec.rx) ** 2
    Fey = math.pi**2 * E / (Ly / sec.ry) ** 2
    _eq(doc, f"F.ex = pi^2*E/(L.cx/r.x)^2 = pi^2*{_n(E, 0)}/{_n(Lx / sec.rx, 1)}^2 = {_n(Fex, 1)}'MPa", "  (E3-4)")
    _eq(doc, f"F.ey = pi^2*E/(L.cy/r.y)^2 = pi^2*{_n(E, 0)}/{_n(Ly / sec.ry, 1)}^2 = {_n(Fey, 1)}'MPa", "  (E3-4)")
    cand = {"flexão em x (E3)": Fex, "flexão em y (E3)": Fey}
    simb = {}
    if sec.forma == "I/Wide Flange" and sec.Cw > 0:
        Fet = (math.pi**2 * E * sec.Cw / Lz**2 + G * sec.J) / (sec.Ix + sec.Iy)
        _eq(doc, f"F.ez = (pi^2*E*C.w/L.cz^2 + G*J)/(I.x + I.y) = (pi^2*{_n(E, 0)}*{_n(sec.Cw, 0)}/{_n(Lz, 0)}^2 + "
               f"{_n(G, 0)}*{_n(sec.J, 0)})/({_n(sec.Ix, 0)} + {_n(sec.Iy, 0)}) = {_n(Fet, 1)}'MPa",
               "  (E4-2, torção)")
        cand["torção (E4)"] = Fet
        simb = {"torção (E4)": "F.ez"}
    elif sec.forma == "Channel":
        ro2 = sec.xo**2 + (sec.Ix + sec.Iy) / sec.A
        H = 1 - sec.xo**2 / ro2
        Fez = (math.pi**2 * E * sec.Cw / Lz**2 + G * sec.J) / (sec.A * ro2)
        Fexz = (Fex + Fez) / (2 * H) * (1 - math.sqrt(1 - 4 * Fex * Fez * H / (Fex + Fez) ** 2))
        _eq(doc, f"r.o^2 = x.o^2 + (I.x + I.y)/A = {_n(sec.xo, 2)}^2 + ({_n(sec.Ix, 0)} + {_n(sec.Iy, 0)})/"
               f"{_n(sec.A, 1)} = {_n(ro2, 1)}'mm^2", "  (E4-9)")
        _eq(doc, f"H = 1 - x.o^2/r.o^2 = 1 - {_n(sec.xo, 2)}^2/{_n(ro2, 1)} = {_n(H, 4)}", "  (E4-8)")
        _eq(doc, f"F.ez = (pi^2*E*C.w/L.cz^2 + G*J)/(A*r.o^2) = {_n(Fez, 1)}'MPa", "  (E4-7)")
        _eq(doc, f"F.exz = (F.ex + F.ez)/(2*H)*(1 - sqrt(1 - 4*F.ex*F.ez*H/(F.ex + F.ez)^2)) = {_n(Fexz, 1)}'MPa",
               "  (E4-3, flexo-torção)")
        cand["flexo-torção (E4)"] = Fexz
        simb = {"flexo-torção (E4)": "F.exz"}
    modo = min(cand, key=cand.get)
    Fe = cand[modo]
    nomes = ["F.ex", "F.ey"] + list(simb.values())
    _eq(doc, f"F.e = min({', '.join(nomes)}) = {_n(Fe, 1)}'MPa", f"  (menor → {modo})")
    rel = Fy / Fe
    if rel <= 2.25:
        Fcr = Fy * 0.658 ** rel
        _eq(doc, f"F.y/F.e = {_n(Fy, 1)}/{_n(Fe, 1)} = {_n(rel, 3)} <= 2.25")
        _eq(doc, f"F.cr = 0.658^(F.y/F.e)*F.y = 0.658^{_n(rel, 3)}*{_n(Fy, 1)} = {_n(Fcr, 1)}'MPa", "  (E3-2, inelástica)")
    else:
        Fcr = 0.877 * Fe
        _eq(doc, f"F.y/F.e = {_n(rel, 3)} > 2.25")
        _eq(doc, f"F.cr = 0.877*F.e = 0.877*{_n(Fe, 1)} = {_n(Fcr, 1)}'MPa", "  (E3-3, elástica)")
    if sec.forma == "Pipe":
        dt = sec.d / sec.tw
        lim = 0.11 * E / Fy
        _eq(doc, f"D/t = {_n(sec.d, 1)}/{_n(sec.tw, 2)} = {_n(dt, 1)}; 0.11*E/F.y = {_n(lim, 1)}", "  (Tab. B4.1a)")
        Ae = sec.A * (0.038 * E / (Fy * dt) + 2 / 3) if dt > lim else sec.A
        if dt > lim:
            _eq(doc, f"A.e = A*(0.038*E/(F.y*D/t) + 2/3) = {_n(Ae, 1)}'mm^2", "  (E7-6, tubo esbelto)")
        else:
            doc.par("Parede não esbelta: Ae = A.")
    else:
        h = sec.d - 2 * sec.tf
        lr = 1.49 * math.sqrt(E / Fy)
        lam = h / sec.tw
        _eq(doc, f"h/t.w = {_n(h, 1)}/{_n(sec.tw, 2)} = {_n(lam, 1)}; lambda.r*sqrt(F.y/F.cr) = 1.49*sqrt(E/F.y)*"
               f"sqrt(F.y/F.cr) = {_n(lr * math.sqrt(Fy / Fcr), 1)}", "  (E7.1, alma)")
        Ae = A._area_efetiva_alma(sec, E, Fy, Fcr)
        be = A._largura_efetiva(h, lam, lr, 0.18, C2_ALMA, Fy, Fcr)
        if be < h:
            Fel = (C2_ALMA * lr / lam) ** 2 * Fy
            _eq(doc, f"c.2 = (1 - sqrt(1 - 4*0.18))/(2*0.18) = {_n(C2_ALMA, 4)}", "  (Tab. E7.1, c1 = 0,18)")
            _eq(doc, f"F.el = (c.2*lambda.r/lambda)^2*F.y = {_n(Fel, 1)}'MPa", "  (E7-5)")
            _eq(doc, f"b.e = h*(1 - 0.18*sqrt(F.el/F.cr))*sqrt(F.el/F.cr) = {_n(be, 1)}'mm", "  (E7-3)")
            _eq(doc, f"A.e = A - (h - b.e)*t.w = {_n(sec.A - (h - be) * sec.tw, 1)}'mm^2")
        else:
            doc.par("Alma não esbelta: Ae = A.")
        if sec.forma in ("Channel", "I/Wide Flange") and sec.tf:
            _mesas_comprimidas(doc, sec, E, Fy, Fcr, Ae)
    Pn = Fcr * Ae
    _eq(doc, f"P.n = F.cr*A.e = {_n(Fcr, 1)}*{_n(Ae, 1)}/1000 = {_n(Pn / 1e3, 2)}'kN", "  (E3-1 / E7-1)")
    out["Pc_c"] = fator("c") * Pn
    _eq(doc, f"P.c = P.n{_op_fator(metodo, gm, 'c')} = {_n(out['Pc_c'] / 1e3, 2)}'kN",
        f"  (Pn {txt_f}{_txt_valor(metodo, gm, 'c')})")
    Pnt = Fy * sec.A
    out["Pc_t"] = fator("t") * Pnt
    doc.par("Tração (D2-1, escoamento da seção bruta):")
    _eq(doc, f"P.n = F.y*A.g = {_n(Fy, 1)}*{_n(sec.A, 1)}/1000 = {_n(Pnt / 1e3, 2)}'kN; "
           f"P.ct = P.n{_op_fator(metodo, gm, 't')} = {_n(out['Pc_t'] / 1e3, 2)}'kN", "  (resistência à tração)")

    doc.par("2. Flexão no eixo maior — flambagem lateral com torção e local da mesa (capítulo F).", negrito=True)
    Mp = Fy * sec.Zx
    if sec.forma == "Pipe":
        dt = sec.d / sec.tw
        if dt <= 2.0 + 1e-9:                               # barra redonda maciça (F11-1; erros-10)
            Mn = min(Mp, 1.6 * Fy * sec.Sx)
            _eq(doc, f"M.n = M.p = F.y*Z = {_n(Mp / 1e6, 2)}'kN*'m <= 1.6*F.y*S = "
                     f"{_n(1.6 * Fy * sec.Sx / 1e6, 2)}'kN*'m → M.n = {_n(Mn / 1e6, 2)}'kN*'m", "  (F11-1, barra maciça)")
        else:
            _eq(doc, f"D/t = {_n(dt, 1)}; 0.07*E/F.y = {_n(0.07 * E / Fy, 1)}; 0.31*E/F.y = {_n(0.31 * E / Fy, 1)}")
        if dt <= 2.0 + 1e-9:
            pass
        elif dt <= 0.07 * E / Fy:
            Mn = Mp
            _eq(doc, f"M.n = M.p = F.y*Z = {_n(Fy, 1)}*{_n(sec.Zx, 0)}/10^6 = {_n(Mn / 1e6, 2)}'kN*'m", "  (F8-1)")
        elif dt <= 0.31 * E / Fy:
            Mn = (0.021 * E / dt + Fy) * sec.Sx
            _eq(doc, f"M.n = (0.021*E/(D/t) + F.y)*S = {_n(Mn / 1e6, 2)}'kN*'m", "  (F8-2)")
        else:
            Mn = 0.33 * E / dt * sec.Sx
            _eq(doc, f"M.n = 0.33*E/(D/t)*S = {_n(Mn / 1e6, 2)}'kN*'m", "  (F8-3)")
        out["Mcx"] = fator("b") * Mn
        out["Mcy"] = out["Mcx"]
        _eq(doc, f"M.c = {_n(out['Mcx'] / 1e6, 2)}'kN*'m", "  (tubo: M2 e M3 somados por SRSS)")
        return out
    if alma_nao_compacta(sec, E, Fy):                 # I com alma não compacta/esbelta (erros-14)
        Mn = passo_f4(doc, sec, E, Fy, Lz, Cb)
        lp, lr = 0.38 * math.sqrt(E / Fy), A.lr_mesa(sec, E, Fy)
    else:
        _eq(doc, f"M.p = F.y*Z.x = {_n(Fy, 1)}*{_n(sec.Zx, 0)}/10^6 = {_n(Mp / 1e6, 2)}'kN*'m", "  (F2-1)")
        h0 = sec.d - sec.tf
        _eq(doc, f"h.0 = d - t.f = {_n(sec.d, 1)} - {_n(sec.tf, 2)} = {_n(h0, 1)}'mm")
        if sec.forma == "Channel":
            c = h0 / 2 * math.sqrt(sec.Iy / sec.Cw)
            _eq(doc, f"c = h.0/2*sqrt(I.y/C.w) = {_n(c, 3)}", "  (F2-8b)")
        else:
            c = 1.0
            _eq(doc, "c = 1", "  (perfil I duplamente simétrico, F2-8a)")
        cw = A.cw_flt(sec, h0)
        if cw != sec.Cw:                              # perfil I: Cw pelas mesas, como o SAP2000 (erros-21)
            _eq(doc, f"C.w = t.f*b.f^3*h.0^2/24 = {_n(cw, 0)}'mm^6", "  (mesas retangulares, como o SAP2000)")
        rts = math.sqrt(math.sqrt(sec.Iy * cw) / sec.Sx)
        _eq(doc, f"r.ts = sqrt(sqrt(I.y*C.w)/S.x) = sqrt(sqrt({_n(sec.Iy, 0)}*{_n(cw, 0)})/{_n(sec.Sx, 0)}) = "
               f"{_n(rts, 2)}'mm", "  (F2-7)")
        Lp = 1.76 * sec.ry * math.sqrt(E / Fy)
        _eq(doc, f"L.p = 1.76*r.y*sqrt(E/F.y) = 1.76*{_n(sec.ry, 2)}*sqrt({_n(E, 0)}/{_n(Fy, 1)}) = "
                 f"{_n(Lp, 0)}'mm", "  (F2-5)")
        jc = sec.J * c / (sec.Sx * h0)
        Lr = 1.95 * rts * E / (0.7 * Fy) * math.sqrt(jc + math.sqrt(jc**2 + 6.76 * (0.7 * Fy / E) ** 2))
        _eq(doc, f"J*c/(S.x*h.0) = {_n(sec.J, 0)}*{_n(c, 3)}/({_n(sec.Sx, 0)}*{_n(h0, 1)}) = {_n(jc, 6)}")
        _eq(doc, f"L.r = 1.95*r.ts*E/(0.7*F.y)*sqrt(J*c/(S.x*h.0) + sqrt((J*c/(S.x*h.0))^2 + 6.76*(0.7*F.y/E)^2)) = "
               f"{_n(Lr, 0)}'mm", "  (F2-6)")
        _eq(doc, f"L.b = L.cz = {_n(Lz, 0)}'mm; C.b = {_n(Cb, 3)}", "  (Cb pela F1-1 com os momentos a 1/4, 1/2 e 3/4)")
        if Lz <= Lp:
            Mltb = Mp
            _eq(doc, f"M.LTB = M.p = {_n(Mp / 1e6, 2)}'kN*'m", "  (Lb ≤ Lp: sem flambagem lateral, F2-1)")
        elif Lz <= Lr:
            Mltb = min(Mp, Cb * (Mp - (Mp - 0.7 * Fy * sec.Sx) * (Lz - Lp) / (Lr - Lp)))
            _eq(doc, f"M.LTB = min(M.p, C.b*(M.p - (M.p - 0.7*F.y*S.x)*(L.b - L.p)/(L.r - L.p))) = "
                   f"{_n(Cb, 3)}*({_n(Mp / 1e6, 2)} - "
                   f"({_n(Mp / 1e6, 2)} - 0.7*{_n(Fy, 1)}*{_n(sec.Sx, 0)}/10^6)*({_n(Lz, 0)} - {_n(Lp, 0)})/"
                   f"({_n(Lr, 0)} - "
                   f"{_n(Lp, 0)})) = {_n(Mltb / 1e6, 2)}'kN*'m", "  (F2-2, ≤ Mp; Lp < Lb ≤ Lr)")
        else:
            Fcr_l = Cb * math.pi**2 * E / (Lz / rts) ** 2 * math.sqrt(1 + 0.078 * jc * (Lz / rts) ** 2)
            Mltb = min(Mp, Fcr_l * sec.Sx)
            _eq(doc, f"F.cr = C.b*pi^2*E/(L.b/r.ts)^2*sqrt(1 + 0.078*J*c/(S.x*h.0)*(L.b/r.ts)^2) = {_n(Fcr_l, 1)}'MPa",
                   "  (F2-4)")
            _eq(doc, f"M.LTB = min(M.p, F.cr*S.x) = min({_n(Mp / 1e6, 2)}, {_n(Fcr_l, 1)}*{_n(sec.Sx, 0)}/10^6) = "
                   f"{_n(Mltb / 1e6, 2)}'kN*'m", "  (F2-3, ≤ Mp; Lb > Lr)")
        lam_f = sec.bf / sec.tf if sec.forma == "Channel" else sec.bf / (2 * sec.tf)
        lp, lr = 0.38 * math.sqrt(E / Fy), A.lr_mesa(sec, E, Fy)
        txt_lr = "0.95*sqrt(k.c*E/(0.7*F.y))" if sec.soldado else "1.0*sqrt(E/F.y)"   # noqa: idioma (fórmula)
        _eq(doc, f"lambda.f = {'b.f/t.f' if sec.forma == 'Channel' else 'b.f/(2*t.f)'} = {_n(lam_f, 2)}; lambda.pf = "
               f"0.38*sqrt(E/F.y) = {_n(lp, 2)}; lambda.rf = {txt_lr} = {_n(lr, 2)}",
            "  (Tab. B4.1b caso 11: perfil fora da biblioteca do SAP2000, como soldado)" if sec.soldado
            else "  (Tab. B4.1b)")
        if lam_f <= lp:
            Mflb = Mp
            _eq(doc, f"M.FLB = M.p = {_n(Mp / 1e6, 2)}'kN*'m", "  (mesa compacta: sem flambagem local da mesa)")
        elif lam_f <= lr:
            Mflb = Mp - (Mp - 0.7 * Fy * sec.Sx) * (lam_f - lp) / (lr - lp)
            _eq(doc, f"M.FLB = M.p - (M.p - 0.7*F.y*S.x)*(lambda.f - lambda.pf)/(lambda.rf - lambda.pf) = "
                     f"{_n(Mflb / 1e6, 2)}'kN*'m",
                   "  (F3-1, mesa não compacta)")
        else:
            h = sec.d - 2 * sec.tf
            kc = min(max(4 / math.sqrt(h / sec.tw), 0.35), 0.76)
            Mflb = 0.9 * E * kc * sec.Sx / lam_f**2
            _eq(doc, f"k.c = 4/sqrt(h/t.w) = {_n(kc, 3)}", "  (0,35 ≤ kc ≤ 0,76)")
            _eq(doc, f"M.FLB = 0.9*E*k.c*S.x/lambda.f^2 = {_n(Mflb / 1e6, 2)}'kN*'m", "  (F3-2, mesa esbelta)")
        Mn = min(Mltb, Mflb)
    out["Mcx"] = fator("b") * Mn
    _eq(doc, f"M.n = min(M.LTB, M.FLB) = {_n(Mn / 1e6, 2)}'kN*'m")
    _eq(doc, f"M.cx = M.n{_op_fator(metodo, gm, 'b')} = {_n(out['Mcx'] / 1e6, 2)}'kN*'m",
        f"  (Mn {txt_f}{_txt_valor(metodo, gm, 'b')})")

    doc.par("3. Flexão no eixo menor (F6).", negrito=True)
    lam = sec.bf / sec.tf if sec.forma == "Channel" else sec.bf / (2 * sec.tf)
    Mpy = min(Fy * sec.Zy, 1.6 * Fy * sec.Sy)
    _eq(doc, f"M.p = min(F.y*Z.y, 1.6*F.y*S.y) = {_n(Mpy / 1e6, 2)}'kN*'m", "  (F6-1)")
    if lam <= lp:
        Mny = Mpy
        _eq(doc, f"M.n = M.p = {_n(Mny / 1e6, 2)}'kN*'m", "  (mesa compacta)")
    elif lam <= lr:
        Mny = Mpy - (Mpy - 0.7 * Fy * sec.Sy) * (lam - lp) / (lr - lp)
        _eq(doc, f"M.n = M.p - (M.p - 0.7*F.y*S.y)*(lambda.f - lambda.pf)/(lambda.rf - lambda.pf) = {_n(Mny / 1e6, 2)}'kN*'m",
               "  (F6-2)")
    else:
        c69 = 0.70 if "22" in norma else 0.69             # F6-4 da 360-22 (erros-14)
        Mny = c69 * E / lam**2 * sec.Sy
        _eq(doc, f"M.n = {_n(c69, 2)}*E/lambda.f^2*S.y = {_n(Mny / 1e6, 2)}'kN*'m", "  (F6-3)")
    out["Mcy"] = fator("b") * Mny
    _eq(doc, f"M.cy = M.n{_op_fator(metodo, gm, 'b')} = {_n(out['Mcy'] / 1e6, 2)}'kN*'m")
    return out


def _mesas_comprimidas(doc, sec, E, Fy, Fcr, Ae):
    """E7.1 nas mesas do U e do I (elemento não enrijecido, Tab. E7.1 c; b = bf/2 no I), como em
    aisc360_16._area_efetiva_alma."""
    b = sec.bf if sec.forma == "Channel" else sec.bf / 2
    lam = b / sec.tf
    if sec.soldado:
        h = sec.d - 2 * sec.tf
        kc = min(max(4 / math.sqrt(h / sec.tw), 0.35), 0.76)
        lr = 0.64 * math.sqrt(kc * E / Fy)
        _eq(doc, f"k.c = 4/sqrt(h/t.w) = {_n(kc, 3)}; lambda.r = 0.64*sqrt(k.c*E/F.y) = {_n(lr, 2)}",
            "  (Tab. B4.1a caso 2: perfil fora da biblioteca do SAP2000, como soldado)")
    else:
        lr = 0.56 * math.sqrt(E / Fy)
        _eq(doc, f"lambda.r = 0.56*sqrt(E/F.y) = {_n(lr, 2)}", "  (Tab. B4.1a caso 1, laminado)")
    _eq(doc, f"b/t.f = {_n(lam, 2)}; lambda.r*sqrt(F.y/F.cr) = {_n(lr * math.sqrt(Fy / Fcr), 2)}", "  (E7.1, mesas)")
    be = A._largura_efetiva(b, lam, lr, 0.22, C2_MESA, Fy, Fcr)
    if be < b:
        _eq(doc, f"b.e = b*(1 - 0.22*sqrt(F.el/F.cr))*sqrt(F.el/F.cr); F.el = (c.2*lambda.r/lambda)^2*F.y; "
                 f"c.2 = (1 - sqrt(1 - 4*0.22))/(2*0.22) = {_n(C2_MESA, 4)} → "
                 f"b.e = {_n(be, 1)}'mm", "  (E7-3, E7-5)")
        _eq(doc, f"A.e = {_n(Ae, 1)}'mm^2", "  (alma e mesas)")
    else:
        doc.par("Mesas não esbeltas na compressão.")
