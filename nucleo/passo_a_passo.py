"""Passo a passo da verificação de UMA barra, no formato da janela "Steel Stress Check Information" do SAP2000
(cabeçalho, propriedades da seção e do material, esforços na estação, razão D/C com as parcelas, resistências) e as
contas de flambagem de cada norma escritas por extenso com os números da barra.

As contas repetem as fórmulas dos módulos das normas (nucleo/normas) e devolvem os valores finais, que os testes
comparam com os da verificação — o passo a passo nunca diverge do que o programa usou.

doc: qualquer objeto com par(texto, negrito, italico), eq(expr, sufixo) e tabela(titulo, cab, linhas) — o DocHtml da
Referência ou o _Doc da memória. Unidades internas N, mm, MPa; na tela kN e kN·m."""
from __future__ import annotations

import math
import re

from .normas import aisc360_16 as A
from .normas import asd89 as S
from .normas import dnv_c101, nbr8800


def _n(v, casas=3):
    if v is None or not math.isfinite(v):
        return "0"
    if v and abs(v) < 10 ** (3 - casas):              # valor pequeno: pelo menos 4 algarismos significativos
        casas = min(8, 3 - math.floor(math.log10(abs(v))))
    s = f"{v:.{casas}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


def _b(v, casas=2):
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _eq(doc, texto: str, sufixo: str = ""):
    """Uma equação por linha: 'a = 1; b = 2 → c = 3' vira três (o conversor do Word lê uma por vez)."""
    partes = [p.strip() for p in re.split(r";\s+|\s+→\s+", texto) if p.strip()]
    for k, p in enumerate(partes):
        # sempre com algo depois: no Word a equação sozinha no parágrafo vai para o centro (as outras ficam à esquerda)
        doc.eq(p, (sufixo if k == len(partes) - 1 else "") or " ")


def _sec(proj, f):
    m = proj.sap
    b = m.barras[f]
    s = m.secoes[b["secao"]]
    mat = m.materiais[s["Material"]]
    return b, s, mat, A.Secao.do_sap(s)


# ---- ficha no formato do SAP2000 --------------------------------------------------------------------------------
def ficha_sap(doc, proj, f: int, r: dict):
    """Cabeçalho, propriedades e esforços da barra, como o Steel Stress Check Information do SAP2000."""
    b, s, mat, sec = _sec(proj, f)
    d = r["detalhes"]
    norma = r.get("norma", "")
    doc.tabela("Barra e verificação", ["Barra", "Seção", "Forma", "Material", "L (mm)", "Norma", "Método",
                                       "Combinação", "Estação (mm)"],
               [[f, b["secao"], sec.forma, s["Material"], _b(r["L"], 0), norma, r.get("metodo", ""), r["combo"],
                 _b(r["estacao"], 0)]])
    doc.tabela("Propriedades da seção", ["A (mm²)", "I33 (mm⁴)", "I22 (mm⁴)", "J (mm⁴)", "Cw (mm⁶)", "S33 (mm³)",
                                         "S22 (mm³)", "Z33 (mm³)", "Z22 (mm³)", "r33 (mm)", "r22 (mm)"],
               [[_b(sec.A, 1), f"{sec.Ix:.4g}", f"{sec.Iy:.4g}", f"{sec.J:.4g}", f"{sec.Cw:.4g}", _b(sec.Sx, 0),
                 _b(sec.Sy, 0), _b(sec.Zx, 0), _b(sec.Zy, 0), _b(sec.rx, 2), _b(sec.ry, 2)]])
    G = mat["E"] / (2 * (1 + mat.get("nu", 0.3)))
    doc.tabela("Material", ["E (MPa)", "Fy (MPa)", "ν", "G (MPa)"],
               [[_b(mat["E"], 0), _b(mat["Fy"], 1), _b(mat.get("nu", 0.3), 2), _b(G, 0)]])
    doc.tabela("Comprimentos e fatores (padrão do SAP2000, sem sobrescritas)",
               ["", "K", "L (mm)", "Cb"], [["Flexão eixo maior (33)", "1,00", _b(r["L"], 0), ""],
                                           ["Flexão eixo menor (22)", "1,00", _b(r["L"], 0), ""],
                                           ["Flambagem lateral com torção", "1,00", _b(r["L"], 0),
                                            _b(d.get("Cb", 1.0), 3)]])
    if "fa" in d:                                                   # tensões admissíveis (ASD 89 / API)
        doc.tabela("Tensões na estação (convenção do SAP: P > 0 tração)",
                   ["fa (MPa)", "fbx (MPa)", "fby (MPa)", "Fa (MPa)", "Fbx (MPa)", "Fby (MPa)"],
                   [[_b(d["fa"], 2), _b(d["fbx"], 2), _b(d["fby"], 2), _b(d["Fa"], 1), _b(d["Fbx"], 1),
                     _b(d["Fby"], 1)]])
        doc.tabela("Razão (D/C)", ["Equação", "Razão", "Situação"],
                   [[r["eq"], _b(r["razao"], 3), "OK" if r["razao"] <= 1 else "NÃO ATENDE"]])
        return
    Pr, Pc = d["Pr"], abs(d["Pc"])
    a = abs(Pr) / Pc if Pc else 0.0
    mx = d["Mrx"] / d["Mcx"] if d["Mcx"] else 0.0
    my = d["Mry"] / d["Mcy"] if d.get("Mcy") else 0.0
    doc.tabela("Esforços na estação (convenção do SAP: P > 0 tração)",
               ["P (kN)", "M33 (kN·m)", "M22 (kN·m)"], [[_b(Pr / 1e3, 3), _b(d["Mrx"] / 1e6, 3), _b(d["Mry"] / 1e6, 3)]])
    k = 8 / 9 if a >= 0.2 else 1.0
    pa = a if a >= 0.2 else a / 2
    doc.tabela(f"Razão D/C ({r['eq']}) = parcela axial + parcela M33 + parcela M22",
               ["Parcela", "Solicitante", "Resistente", "Razão", "Parcela na soma"],
               [["Axial", _b(abs(Pr) / 1e3, 2) + " kN", _b(Pc / 1e3, 2) + " kN", _b(a, 3), _b(pa, 3)],
                ["M33", _b(d["Mrx"] / 1e6, 3) + " kN·m", _b(d["Mcx"] / 1e6, 2) + " kN·m", _b(mx, 3), _b(k * mx, 3)],
                ["M22", _b(d["Mry"] / 1e6, 3) + " kN·m", _b(d.get("Mcy", 0) / 1e6, 2) + " kN·m", _b(my, 3),
                 _b(k * my, 3)],
                ["Total", "", "", "", _b(r["razao"], 3) + (" OK" if r["razao"] <= 1 else " NÃO ATENDE")]])


# ---- AISC 360 (e DNV-OS-C101, que usa as resistências nominais da AISC ÷ γm) -------------------------------------
def _fator_aisc(norma, metodo):
    if norma.startswith("DNV"):
        gm = dnv_c101.GAMA_M.get(metodo, 1.15)
        return (lambda k: 1 / gm), f"÷ γm = ÷ {_n(gm, 2)}", "gamma.M", gm
    if metodo == "ASD":
        return (lambda k: 1 / A.OMEGA[k]), "÷ Ω", "Omega", None
    return (lambda k: A.PHI[k]), "× φ", "phi", None


def _op_fator(metodo, gm, k):
    """'/1.67', '*0.9' ou '/1.15' — o fator de resistência escrito na fórmula."""
    if gm:
        return f"/{_n(gm, 2)}"
    return f"/{_n(A.OMEGA[k], 2)}" if metodo == "ASD" else f"*{_n(A.PHI[k], 2)}"


def _txt_valor(metodo, gm, k):
    if gm:
        return ""
    return f" = {_b(A.OMEGA[k])}" if metodo == "ASD" else f" = {_b(A.PHI[k])}"


def flambagem_aisc(doc, sec, E, nu, Fy, L, Cb, norma="AISC 360-16", metodo="ASD") -> dict:
    fator, txt_f, _, gm = _fator_aisc(norma, metodo)
    G = E / (2 * (1 + nu))
    out = {}
    doc.par("1. Compressão — flambagem (capítulo E). K = 1 e Lc = L da barra nos três eixos (padrão do SAP2000).",
            negrito=True)
    _eq(doc, f"G = E/(2*(1 + nu)) = {_n(E, 0)}/(2*(1 + {_n(nu, 2)})) = {_n(G, 0)}'MPa")
    _eq(doc, f"L.c/r.x = {_n(L, 0)}/{_n(sec.rx, 2)} = {_n(L / sec.rx, 1)}")
    _eq(doc, f"L.c/r.y = {_n(L, 0)}/{_n(sec.ry, 2)} = {_n(L / sec.ry, 1)}")
    esb = max(L / sec.rx, L / sec.ry)
    doc.par(f"Esbeltez máxima {_b(esb, 1)} {'≤' if esb <= 200 else '>'} 200 (recomendação da E2).", italico=True)
    Fex = math.pi**2 * E / (L / sec.rx) ** 2
    Fey = math.pi**2 * E / (L / sec.ry) ** 2
    _eq(doc, f"F.ex = pi^2*E/(L.c/r.x)^2 = pi^2*{_n(E, 0)}/{_n(L / sec.rx, 1)}^2 = {_n(Fex, 1)}'MPa", "  (E3-4)")
    _eq(doc, f"F.ey = pi^2*E/(L.c/r.y)^2 = pi^2*{_n(E, 0)}/{_n(L / sec.ry, 1)}^2 = {_n(Fey, 1)}'MPa", "  (E3-4)")
    cand = {"flexão em x (E3)": Fex, "flexão em y (E3)": Fey}
    simb = {}
    if sec.forma == "I/Wide Flange" and sec.Cw > 0:
        Fet = (math.pi**2 * E * sec.Cw / L**2 + G * sec.J) / (sec.Ix + sec.Iy)
        _eq(doc, f"F.ez = (pi^2*E*C.w/L.cz^2 + G*J)/(I.x + I.y) = (pi^2*{_n(E, 0)}*{_n(sec.Cw, 0)}/{_n(L, 0)}^2 + "
               f"{_n(G, 0)}*{_n(sec.J, 0)})/({_n(sec.Ix, 0)} + {_n(sec.Iy, 0)}) = {_n(Fet, 1)}'MPa",
               "  (E4-2, torção)")
        cand["torção (E4)"] = Fet
        simb = {"torção (E4)": "F.ez"}
    elif sec.forma == "Channel":
        ro2 = sec.xo**2 + (sec.Ix + sec.Iy) / sec.A
        H = 1 - sec.xo**2 / ro2
        Fez = (math.pi**2 * E * sec.Cw / L**2 + G * sec.J) / (sec.A * ro2)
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
        if Ae < sec.A:
            Fel = (1.31 * lr / lam) ** 2 * Fy
            be = h * (1 - 0.18 * math.sqrt(Fel / Fcr)) * math.sqrt(Fel / Fcr)
            _eq(doc, f"F.el = (1.31*lambda.r/lambda)^2*F.y = {_n(Fel, 1)}'MPa", "  (E7-5)")
            _eq(doc, f"b.e = h*(1 - 0.18*sqrt(F.el/F.cr))*sqrt(F.el/F.cr) = {_n(be, 1)}'mm", "  (E7-3)")
            _eq(doc, f"A.e = A - (h - b.e)*t.w = {_n(Ae, 1)}'mm^2")
        else:
            doc.par("Alma não esbelta: Ae = A.")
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
        _eq(doc, f"D/t = {_n(dt, 1)}; 0.07*E/F.y = {_n(0.07 * E / Fy, 1)}; 0.31*E/F.y = {_n(0.31 * E / Fy, 1)}")
        if dt <= 0.07 * E / Fy:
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
    _eq(doc, f"M.p = F.y*Z.x = {_n(Fy, 1)}*{_n(sec.Zx, 0)}/10^6 = {_n(Mp / 1e6, 2)}'kN*'m", "  (F2-1)")
    h0 = sec.d - sec.tf
    _eq(doc, f"h.0 = d - t.f = {_n(sec.d, 1)} - {_n(sec.tf, 2)} = {_n(h0, 1)}'mm")
    if sec.forma == "Channel":
        c = h0 / 2 * math.sqrt(sec.Iy / sec.Cw)
        _eq(doc, f"c = h.0/2*sqrt(I.y/C.w) = {_n(c, 3)}", "  (F2-8b)")
    else:
        c = 1.0
        _eq(doc, "c = 1", "  (perfil I duplamente simétrico, F2-8a)")
    rts = math.sqrt(math.sqrt(sec.Iy * sec.Cw) / sec.Sx)
    _eq(doc, f"r.ts = sqrt(sqrt(I.y*C.w)/S.x) = sqrt(sqrt({_n(sec.Iy, 0)}*{_n(sec.Cw, 0)})/{_n(sec.Sx, 0)}) = "
           f"{_n(rts, 2)}'mm", "  (F2-7)")
    Lp = 1.76 * sec.ry * math.sqrt(E / Fy)
    _eq(doc, f"L.p = 1.76*r.y*sqrt(E/F.y) = 1.76*{_n(sec.ry, 2)}*sqrt({_n(E, 0)}/{_n(Fy, 1)}) = {_n(Lp, 0)}'mm", "  (F2-5)")
    jc = sec.J * c / (sec.Sx * h0)
    Lr = 1.95 * rts * E / (0.7 * Fy) * math.sqrt(jc + math.sqrt(jc**2 + 6.76 * (0.7 * Fy / E) ** 2))
    _eq(doc, f"J*c/(S.x*h.0) = {_n(sec.J, 0)}*{_n(c, 3)}/({_n(sec.Sx, 0)}*{_n(h0, 1)}) = {_n(jc, 6)}")
    _eq(doc, f"L.r = 1.95*r.ts*E/(0.7*F.y)*sqrt(J*c/(S.x*h.0) + sqrt((J*c/(S.x*h.0))^2 + 6.76*(0.7*F.y/E)^2)) = "
           f"{_n(Lr, 0)}'mm", "  (F2-6)")
    _eq(doc, f"L.b = {_n(L, 0)}'mm; C.b = {_n(Cb, 3)}", "  (Cb pela F1-1 com os momentos a 1/4, 1/2 e 3/4)")
    if L <= Lp:
        Mltb = Mp
        _eq(doc, f"M.LTB = M.p = {_n(Mp / 1e6, 2)}'kN*'m", "  (Lb ≤ Lp: sem flambagem lateral, F2-1)")
    elif L <= Lr:
        Mltb = min(Mp, Cb * (Mp - (Mp - 0.7 * Fy * sec.Sx) * (L - Lp) / (Lr - Lp)))
        _eq(doc, f"M.LTB = min(M.p, C.b*(M.p - (M.p - 0.7*F.y*S.x)*(L.b - L.p)/(L.r - L.p))) = {_n(Cb, 3)}*({_n(Mp / 1e6, 2)} - "
               f"({_n(Mp / 1e6, 2)} - 0.7*{_n(Fy, 1)}*{_n(sec.Sx, 0)}/10^6)*({_n(L, 0)} - {_n(Lp, 0)})/({_n(Lr, 0)} - "
               f"{_n(Lp, 0)})) = {_n(Mltb / 1e6, 2)}'kN*'m", "  (F2-2, ≤ Mp; Lp < Lb ≤ Lr)")
    else:
        Fcr_l = Cb * math.pi**2 * E / (L / rts) ** 2 * math.sqrt(1 + 0.078 * jc * (L / rts) ** 2)
        Mltb = min(Mp, Fcr_l * sec.Sx)
        _eq(doc, f"F.cr = C.b*pi^2*E/(L.b/r.ts)^2*sqrt(1 + 0.078*J*c/(S.x*h.0)*(L.b/r.ts)^2) = {_n(Fcr_l, 1)}'MPa",
               "  (F2-4)")
        _eq(doc, f"M.LTB = min(M.p, F.cr*S.x) = min({_n(Mp / 1e6, 2)}, {_n(Fcr_l, 1)}*{_n(sec.Sx, 0)}/10^6) = "
               f"{_n(Mltb / 1e6, 2)}'kN*'m", "  (F2-3, ≤ Mp; Lb > Lr)")
    lam_f = sec.bf / sec.tf if sec.forma == "Channel" else sec.bf / (2 * sec.tf)
    lp, lr = 0.38 * math.sqrt(E / Fy), 1.0 * math.sqrt(E / Fy)
    _eq(doc, f"lambda.f = {'b.f/t.f' if sec.forma == 'Channel' else 'b.f/(2*t.f)'} = {_n(lam_f, 2)}; lambda.pf = "
           f"0.38*sqrt(E/F.y) = {_n(lp, 2)}; lambda.rf = 1.0*sqrt(E/F.y) = {_n(lr, 2)}", "  (Tab. B4.1b)")
    if lam_f <= lp:
        Mflb = Mp
        _eq(doc, f"M.FLB = M.p = {_n(Mp / 1e6, 2)}'kN*'m", "  (mesa compacta: sem flambagem local da mesa)")
    elif lam_f <= lr:
        Mflb = Mp - (Mp - 0.7 * Fy * sec.Sx) * (lam_f - lp) / (lr - lp)
        _eq(doc, f"M.FLB = M.p - (M.p - 0.7*F.y*S.x)*(lambda.f - lambda.pf)/(lambda.rf - lambda.pf) = {_n(Mflb / 1e6, 2)}'kN*'m",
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
        Mny = 0.69 * E / lam**2 * sec.Sy
        _eq(doc, f"M.n = 0.69*E/lambda.f^2*S.y = {_n(Mny / 1e6, 2)}'kN*'m", "  (F6-3)")
    out["Mcy"] = fator("b") * Mny
    _eq(doc, f"M.cy = M.n{_op_fator(metodo, gm, 'b')} = {_n(out['Mcy'] / 1e6, 2)}'kN*'m")
    return out


# ---- NBR 8800:2008 -------------------------------------------------------------------------------------------------
def flambagem_nbr(doc, sec, E, nu, fy, L, Cb, ga1=1.10) -> dict:
    G = E / (2 * (1 + nu))
    out = {}
    doc.par("1. Compressão — força axial de flambagem elástica (Anexo E), K = 1.", negrito=True)
    _eq(doc, f"G = E/(2*(1 + nu)) = {_n(G, 0)}'MPa")
    Nex = math.pi**2 * E * sec.Ix / L**2
    Ney = math.pi**2 * E * sec.Iy / L**2
    _eq(doc, f"N.ex = pi^2*E*I.x/(K.x*L.x)^2 = pi^2*{_n(E, 0)}*{_n(sec.Ix, 0)}/{_n(L, 0)}^2 = {_n(Nex / 1e3, 1)}'kN", "  (E.1.1 a)")
    _eq(doc, f"N.ey = pi^2*E*I.y/(K.y*L.y)^2 = pi^2*{_n(E, 0)}*{_n(sec.Iy, 0)}/{_n(L, 0)}^2 = {_n(Ney / 1e3, 1)}'kN", "  (E.1.1 b)")
    Ne, modo = nbr8800._ne(sec, E, G, L)
    if sec.forma != "Pipe":
        x0 = sec.xo if sec.forma == "Channel" else 0.0
        r02 = (sec.Ix + sec.Iy) / sec.A + x0**2
        Nez = (math.pi**2 * E * sec.Cw / L**2 + G * sec.J) / r02
        _eq(doc, f"r.0^2 = (I.x + I.y)/A + x.0^2 = {_n(r02, 1)}'mm^2")
        _eq(doc, f"N.ez = (pi^2*E*C.w/(K.z*L.z)^2 + G*J)/r.0^2 = {_n(Nez / 1e3, 1)}'kN", "  (E.1.1 c)")
        if sec.forma == "Channel":
            h = 1 - x0**2 / r02
            Nexz = (Nex + Nez) / (2 * h) * (1 - math.sqrt(1 - 4 * Nex * Nez * h / (Nex + Nez) ** 2))
            _eq(doc, f"N.exz = (N.ex + N.ez)/(2*(1 - (x.0/r.0)^2))*(1 - sqrt(1 - 4*N.ex*N.ez*(1 - (x.0/r.0)^2)/"
                   f"(N.ex + N.ez)^2)) = {_n(Nexz / 1e3, 1)}'kN", "  (E.1.2, flexo-torção)")
    nomes = ["N.ex", "N.ey"] if sec.forma == "Pipe" else (["N.ey", "N.exz"] if sec.forma == "Channel"
                                                          else ["N.ex", "N.ey", "N.ez"])
    _eq(doc, f"N.e = min({', '.join(nomes)}) = {_n(Ne / 1e3, 1)}'kN", f"  (menor → {modo})")
    chi1 = nbr8800._chi(math.sqrt(sec.A * fy / Ne))
    Q, q_txt = nbr8800.fator_q(sec, E, fy, chi1)
    r_ = math.sqrt(E / fy)
    if sec.forma == "Pipe":
        _eq(doc, f"D/t = {_n(sec.d / sec.tw, 1)}; 0.11*E/f.y = {_n(0.11 * E / fy, 1)}", "  (F.4)")
    else:
        bt = sec.bf / sec.tf if sec.forma == "Channel" else sec.bf / (2 * sec.tf)
        _eq(doc, f"b/t = {_n(bt, 2)}; 0.56*sqrt(E/f.y) = {_n(0.56 * r_, 2)}; 1.03*sqrt(E/f.y) = {_n(1.03 * r_, 2)}",
               "  (F.2 b, mesa AL)")
        _eq(doc, f"h/t.w = {_n((sec.d - 2 * sec.tf) / sec.tw, 1)}; 1.49*sqrt(E/f.y) = {_n(1.49 * r_, 2)}", "  (F.3, alma AA)")
    _eq(doc, f"Q = Q.s*Q.a = {_n(Q, 3)}", f"  ({q_txt.replace('.', ',')})")
    l0 = math.sqrt(Q * sec.A * fy / Ne)
    _eq(doc, f"lambda.0 = sqrt(Q*A.g*f.y/N.e) = sqrt({_n(Q, 3)}*{_n(sec.A, 1)}*{_n(fy, 1)}/{_n(Ne, 0)}) = {_n(l0, 3)}",
           "  (5.3.3.2)")
    chi = nbr8800._chi(l0)
    if l0 <= 1.5:
        _eq(doc, f"chi = 0.658^(lambda.0^2) = 0.658^({_n(l0, 3)}^2) = {_n(chi, 4)}", "  (5.3.3.1, λ0 ≤ 1,5)")
    else:
        _eq(doc, f"chi = 0.877/lambda.0^2 = 0.877/{_n(l0, 3)}^2 = {_n(chi, 4)}", "  (5.3.3.1, λ0 > 1,5)")
    out["Pc_c"] = chi * Q * sec.A * fy / ga1
    _eq(doc, f"N.cRd = chi*Q*A.g*f.y/gamma.a1 = {_n(chi, 4)}*{_n(Q, 3)}*{_n(sec.A, 1)}*{_n(fy, 1)}/({_n(ga1, 2)}*1000) = "
           f"{_n(out['Pc_c'] / 1e3, 2)}'kN", "  (5.3.2)")
    out["Pc_t"] = sec.A * fy / ga1
    _eq(doc, f"N.tRd = A.g*f.y/gamma.a1 = {_n(out['Pc_t'] / 1e3, 2)}'kN", "  (5.2.2 a)")

    doc.par("2. Momento fletor no eixo x — FLT, FLM e FLA (Anexo G).", negrito=True)
    W = sec.Sx
    if sec.forma == "Pipe":
        M, d = nbr8800.flexao_x(sec, E, G, fy, L, Cb, ga1)
        _eq(doc, f"D/t = {_n(sec.d / sec.tw, 1)}; M.Rd = {_n(M / 1e6, 2)}'kN*'m", f"  ({d['eq']})")
        out["Mcx"] = out["Mcy"] = M
        return out
    sr = 0.3 * fy
    Mpl = sec.Zx * fy
    Mr = (fy - sr) * W
    _eq(doc, f"M.pl = Z.x*f.y = {_n(sec.Zx, 0)}*{_n(fy, 1)}/10^6 = {_n(Mpl / 1e6, 2)}'kN*'m")
    _eq(doc, f"sigma.r = 0.3*f.y = {_n(sr, 1)}'MPa; M.r = (f.y - sigma.r)*W = {_n(Mr / 1e6, 2)}'kN*'m")
    b1 = (fy - sr) * W / (E * sec.J)
    lam = L / sec.ry
    lp = 1.76 * r_
    lr = 1.38 * math.sqrt(sec.Iy * sec.J) / (sec.ry * sec.J * b1) * math.sqrt(1 + math.sqrt(1 + 27 * sec.Cw * b1**2 / sec.Iy))
    _eq(doc, f"lambda = L.b/r.y = {_n(L, 0)}/{_n(sec.ry, 2)} = {_n(lam, 1)}", "  (FLT)")
    _eq(doc, f"lambda.p = 1.76*sqrt(E/f.y) = {_n(lp, 1)}")
    _eq(doc, f"beta.1 = (f.y - sigma.r)*W/(E*J) = {_n(b1, 6)}", "  (1/mm)")
    _eq(doc, f"lambda.r = 1.38*sqrt(I.y*J)/(r.y*J*beta.1)*sqrt(1 + sqrt(1 + 27*C.w*beta.1^2/I.y)) = {_n(lr, 1)}")

    def mcr(_):
        return Cb * math.pi**2 * E * sec.Iy / L**2 * math.sqrt(sec.Cw / sec.Iy * (1 + 0.039 * sec.J * L**2 / sec.Cw))
    if lam <= lp:
        M_flt = Mpl
        _eq(doc, f"M.FLT = M.pl = {_n(Mpl / 1e6, 2)}'kN*'m", "  (λ ≤ λp)")
    elif lam <= lr:
        M_flt = min(Cb * (Mpl - (Mpl - Mr) * (lam - lp) / (lr - lp)), Mpl)
        _eq(doc, f"M.FLT = min(M.pl, C.b*(M.pl - (M.pl - M.r)*(lambda - lambda.p)/(lambda.r - lambda.p))) = {_n(Cb, 3)}*("
               f"{_n(Mpl / 1e6, 2)} - ({_n(Mpl / 1e6, 2)} - {_n(Mr / 1e6, 2)})*({_n(lam, 1)} - {_n(lp, 1)})/("
               f"{_n(lr, 1)} - {_n(lp, 1)})) = {_n(M_flt / 1e6, 2)}'kN*'m", "  (≤ Mpl; λp < λ ≤ λr)")
    else:
        M_flt = min(mcr(lam), Mpl)
        _eq(doc, f"M.cr = C.b*pi^2*E*I.y/L.b^2*sqrt(C.w/I.y*(1 + 0.039*J*L.b^2/C.w)) = {_n(mcr(lam) / 1e6, 2)}'kN*'m",
               "  (λ > λr)")
        _eq(doc, f"M.FLT = min(M.cr, M.pl) = {_n(M_flt / 1e6, 2)}'kN*'m")
    _eq(doc, f"C.b = {_n(Cb, 3)}", "  (5.4.2.3)")
    bt = sec.bf / sec.tf if sec.forma == "Channel" else sec.bf / (2 * sec.tf)
    lpm, lrm = 0.38 * r_, 0.83 * math.sqrt(E / (fy - sr))
    M_flm = nbr8800._faixa(bt, lpm, lrm, Mpl, Mr, lambda l_: 0.69 * E * W / l_**2)
    _eq(doc, f"lambda = {'b.f/t.f' if sec.forma == 'Channel' else 'b.f/(2*t.f)'} = {_n(bt, 2)}; lambda.p = "
           f"0.38*sqrt(E/f.y) = {_n(lpm, 2)}; lambda.r = 0.83*sqrt(E/(f.y - sigma.r)) = {_n(lrm, 2)} → "
           f"M.FLM = {_n(M_flm / 1e6, 2)}'kN*'m", "  (FLM)")
    ht = (sec.d - 2 * sec.tf) / sec.tw
    lpa, lra = 3.76 * r_, 5.70 * r_
    M_fla = nbr8800._faixa(ht, lpa, lra, Mpl, fy * W, lambda l_: fy * W)
    _eq(doc, f"lambda = h/t.w = {_n(ht, 1)}; lambda.p = 3.76*sqrt(E/f.y) = {_n(lpa, 1)}; lambda.r = 5.70*sqrt(E/f.y) = "
           f"{_n(lra, 1)} → M.FLA = {_n(M_fla / 1e6, 2)}'kN*'m", "  (FLA)")
    lim = 1.5 * W * fy
    _eq(doc, f"1.5*W*f.y = {_n(lim / 1e6, 2)}'kN*'m", "  (5.4.2.2)")
    Mk = min(M_flt, M_flm, M_fla, lim)
    out["Mcx"] = Mk / ga1
    _eq(doc, f"M.Rk = min(M.FLT, M.FLM, M.FLA, 1.5*W*f.y) = {_n(Mk / 1e6, 2)}'kN*'m", "  (menor dos três e o limite)")
    _eq(doc, f"M.xRd = M.Rk/gamma.a1 = {_n(Mk / 1e6, 2)}/{_n(ga1, 2)} = {_n(out['Mcx'] / 1e6, 2)}'kN*'m")
    doc.par("3. Momento fletor no eixo y (FLM; na U também FLA da alma).", negrito=True)
    out["Mcy"], dy = nbr8800.flexao_y(sec, E, fy, ga1)
    _eq(doc, f"M.yRd = {_n(out['Mcy'] / 1e6, 2)}'kN*'m", f"  ({dy['eq']})")
    return out


# ---- AISC ASD 1989 / API RP 2A-WSD -----------------------------------------------------------------------------------
def flambagem_asd(doc, sec, E, nu, Fy, L, Cb, acrescimo=False, api=False) -> dict:
    out = {}
    k = 4 / 3 if acrescimo else 1.0
    tubo = api and sec.forma == "Pipe"
    fy_fa = Fy
    doc.par("1. Compressão — tensão admissível (AISC E2), K = 1, r = menor raio de giração.", negrito=True)
    if tubo:
        dt = sec.d / sec.tw
        _eq(doc, f"D/t = {_n(dt, 1)}", "  (API 6.2.2: flambagem local se D/t > 60)")
        fy_fa, Fb_t, eq_t = S.tubo_api(sec, E, Fy)
        if dt > 60:
            _eq(doc, f"F.xe = 2*C*E*t/D = 2*0.3*{_n(E, 0)}/{_n(dt, 1)} = {_n(0.6 * E / dt, 1)}'MPa", "  (6.2.2-3)")
            _eq(doc, f"F.y' = min(F.xe, F.xc) = {_n(fy_fa, 1)}'MPa", "  (Fy usado em Fa)")
    rmin = min(sec.rx, sec.ry)
    klr = L / rmin
    Cc = math.sqrt(2 * math.pi**2 * E / fy_fa)
    _eq(doc, f"K*L/r = {_n(L, 0)}/{_n(rmin, 2)} = {_n(klr, 1)}")
    _eq(doc, f"C.c = sqrt(2*pi^2*E/F.y) = sqrt(2*pi^2*{_n(E, 0)}/{_n(fy_fa, 1)}) = {_n(Cc, 1)}")
    Fa, eq_a = S.fa_aisc(E, fy_fa, klr)
    if eq_a == "E2-1":
        _eq(doc, f"F.a = (1 - (K*L/r)^2/(2*C.c^2))*F.y/(5/3 + 3/8*(K*L/r)/C.c - (K*L/r)^3/(8*C.c^3)) = {_n(Fa, 1)}'MPa",
               "  (E2-1, KL/r < Cc)")
    else:
        _eq(doc, f"F.a = 12*pi^2*E/(23*(K*L/r)^2) = {_n(Fa, 1)}'MPa", "  (E2-2, KL/r ≥ Cc)")
    Fex, Fey = S._fe(E, L / sec.rx), S._fe(E, L / sec.ry)
    _eq(doc, f"F.ex' = 12*pi^2*E/(23*(L/r.x)^2) = {_n(Fex, 1)}'MPa; F.ey' = {_n(Fey, 1)}'MPa", "  (H1, amplificação)")
    out["Fa"] = Fa * k
    doc.par("2. Flexão — tensão admissível (capítulo F).", negrito=True)
    fk = Fy / S.KSI
    if tubo:
        _eq(doc, f"F.b = {_n(Fb_t, 1)}'MPa", f"  (API {eq_t})")
        out["Fbx"] = out["Fby"] = Fb_t * k
    elif sec.forma == "Pipe":
        Fb, eq = S.fb_x_asd(sec, E, Fy, L, Cb)
        _eq(doc, f"D/t = {_n(sec.d / sec.tw, 1)}; 3300/F.y = {_n(3300 / fk, 1)}; F.b = {_n(Fb, 1)}'MPa", f"  ({eq}; Fy em ksi)")
        out["Fbx"] = out["Fby"] = Fb * k
    else:
        lam = sec.bf / sec.tf if sec.forma == "Channel" else sec.bf / (2 * sec.tf)
        Af = sec.bf * sec.tf
        _eq(doc, f"b.f/(2*t.f) = {_n(lam, 2)}; 65/sqrt(F.y) = {_n(65 / math.sqrt(fk), 2)}; d/t.w = {_n(sec.d / sec.tw, 1)}; "
               f"640/sqrt(F.y) = {_n(640 / math.sqrt(fk), 1)}", "  (B5.1, Fy em ksi)")
        Lc = min(76 * sec.bf / S.POL / math.sqrt(fk), 20000 / ((sec.d / Af * S.POL) * fk)) * S.POL
        _eq(doc, f"L.c = min(76*b.f/sqrt(F.y), 20000/((d/A.f)*F.y)) = {_n(Lc, 0)}'mm", "  (F1-2, em in e ksi)")
        _eq(doc, f"L.b = {_n(L, 0)}'mm; C.b = {_n(Cb, 3)}", "  (F1.3)")
        if L > Lc and sec.forma != "Channel":
            h = sec.d - 2 * sec.tf
            rT = math.sqrt((sec.tf * sec.bf**3 / 12) / (sec.bf * sec.tf + h * sec.tw / 6))
            _eq(doc, f"r.T = {_n(rT, 2)}'mm; L.b/r.T = {_n(L / rT, 1)}; sqrt(102000*C.b/F.y) = "
                   f"{_n(math.sqrt(102e3 * Cb / fk), 1)}; sqrt(510000*C.b/F.y) = {_n(math.sqrt(510e3 * Cb / fk), 1)}",
                   "  (F1-6 / F1-7)")
        if L > Lc:
            _eq(doc, f"F.b = 12000*C.b/(L.b*d/A.f) = {_n(12e3 * Cb / (L * sec.d / Af) * S.KSI, 1)}'MPa", "  (F1-8)")
        Fbx, eqx = S.fb_x_asd(sec, E, Fy, L, Cb)
        _eq(doc, f"F.bx = {_n(Fbx, 1)}'MPa", f"  ({eqx}, ≤ 0,60·Fy)" if L > Lc else f"  ({eqx})")
        Fby, eqy = S.fb_y_asd(sec, Fy)
        _eq(doc, f"F.by = {_n(Fby, 1)}'MPa", f"  ({eqy})")
        out["Fbx"], out["Fby"] = Fbx * k, Fby * k
    if k > 1:
        doc.par("Combinação com carga ambiental de projeto: tensões admissíveis × 4/3 (A5.2 / API 6.1.2).")
    return out


def flambagem(doc, proj, f: int, r: dict | None = None, norma: str | None = None, metodo: str | None = None,
              Cb: float | None = None) -> dict:
    """Contas de flambagem e das resistências da barra f pela norma (a do resultado r, se houver)."""
    from .normas import metodo_do_modelo, norma_do_modelo
    b, s, mat, sec = _sec(proj, f)
    m = proj.sap
    L = float(math.dist(m.juntas[b["i"]], m.juntas[b["j"]]))
    norma = norma or (r or {}).get("norma") or norma_do_modelo(m)
    metodo = metodo or (r or {}).get("metodo") or metodo_do_modelo(m)
    d = (r or {}).get("detalhes", {})
    Cb = Cb if Cb is not None else d.get("Cb", 1.0)
    E, Fy, nu = mat["E"], mat["Fy"], mat.get("nu", 0.3)
    if norma == "NBR 8800:2008":
        return flambagem_nbr(doc, sec, E, nu, Fy, L, Cb, d.get("gama_a1", nbr8800.GAMA_A1.get(metodo, 1.10)))
    if norma in ("AISC ASD 1989", "API RP 2A-WSD"):
        return flambagem_asd(doc, sec, E, nu, Fy, L, Cb, d.get("acrescimo_1_3", False), norma == "API RP 2A-WSD")
    return flambagem_aisc(doc, sec, E, nu, Fy, L, Cb, norma, metodo)


PASSO_MODOS = {"pior": "Pior caso — a barra mais solicitada de cada seção",
               "todos": "Cada elemento — todas as barras verificadas"}


def barras_do_passo(aisc: dict, modo: str = "pior") -> list[tuple[int, dict]]:
    """Barras que ganham o passo a passo: "pior" = a de maior razão de cada seção (seções da pior para a melhor);
    "todos" = todas, em ordem de número (como o relatório por elemento do SAP2000)."""
    if not aisc:
        return []
    if modo == "todos":
        return sorted(aisc.items())
    out = []
    for s in dict.fromkeys(x["secao"] for x in sorted(aisc.values(), key=lambda x: -x["razao"])):
        out.append(max(((f, x) for f, x in aisc.items() if x["secao"] == s), key=lambda kv: kv[1]["razao"]))
    return out


def titulo_barra(f: int, r: dict) -> str:
    razao = f"{r['razao']:.3f}".replace(".", ",")
    return f"Barra {f} — {r['secao']} — {r.get('norma', '')}: razão {razao}"


def barra_completa(doc, proj, f: int, r: dict):
    """Ficha do SAP + flambagem passo a passo + interação (o detalhe da memória de cálculo)."""
    from .memoria_mc import detalhe_barra
    doc.par("Resumo da verificação (como o Steel Stress Check Information do SAP2000)", negrito=True)
    ficha_sap(doc, proj, f, r)
    doc.par("Flambagem e resistências — passo a passo", negrito=True)
    flambagem(doc, proj, f, r)
    doc.par("Solicitações e interação — passo a passo", negrito=True)
    detalhe_barra(doc, proj, f, r)
