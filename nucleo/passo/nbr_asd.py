"""Passo a passo da flambagem pela NBR 8800 e pela AISC ASD 89."""
from __future__ import annotations
import math
from nucleo.normas import asd89 as S
from nucleo.normas import nbr8800
from nucleo.passo.base import _eq, _n


# ---- NBR 8800:2008 -------------------------------------------------------------------------------------------------
def flambagem_nbr(doc, sec, E, nu, fy, L, Cb, ga1=1.10) -> dict:
    G = E / (2 * (1 + nu))
    out = {}
    Lx, Ly, Lz = sec.kx * L, sec.ky * L, sec.kz * L
    doc.par("1. Compressão — força axial de flambagem elástica (Anexo E), K = 1; Lx, Ly, Lz = comprimentos "
            "destravados de cada eixo (membro entre nós travados, como o SAP2000).", negrito=True)
    _eq(doc, f"G = E/(2*(1 + nu)) = {_n(G, 0)}'MPa")
    Nex = math.pi**2 * E * sec.Ix / Lx**2
    Ney = math.pi**2 * E * sec.Iy / Ly**2
    _eq(doc, f"N.ex = pi^2*E*I.x/(K.x*L.x)^2 = pi^2*{_n(E, 0)}*{_n(sec.Ix, 0)}/{_n(Lx, 0)}^2 = {_n(Nex / 1e3, 1)}'kN", "  (E.1.1 a)")
    _eq(doc, f"N.ey = pi^2*E*I.y/(K.y*L.y)^2 = pi^2*{_n(E, 0)}*{_n(sec.Iy, 0)}/{_n(Ly, 0)}^2 = {_n(Ney / 1e3, 1)}'kN", "  (E.1.1 b)")
    Ne, modo = nbr8800._ne(sec, E, G, L)
    if sec.forma != "Pipe":
        x0 = sec.xo if sec.forma == "Channel" else 0.0
        r02 = (sec.Ix + sec.Iy) / sec.A + x0**2
        Nez = (math.pi**2 * E * sec.Cw / Lz**2 + G * sec.J) / r02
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
        M, d = nbr8800.flexao_x(sec, E, G, fy, Lz, Cb, ga1)
        _eq(doc, f"D/t = {_n(sec.d / sec.tw, 1)}; M.Rd = {_n(M / 1e6, 2)}'kN*'m", f"  ({d['eq']})")
        out["Mcx"] = out["Mcy"] = M
        return out
    sr = 0.3 * fy
    Mpl = sec.Zx * fy
    Mr = (fy - sr) * W
    _eq(doc, f"M.pl = Z.x*f.y = {_n(sec.Zx, 0)}*{_n(fy, 1)}/10^6 = {_n(Mpl / 1e6, 2)}'kN*'m")
    _eq(doc, f"sigma.r = 0.3*f.y = {_n(sr, 1)}'MPa; M.r = (f.y - sigma.r)*W = {_n(Mr / 1e6, 2)}'kN*'m")
    b1 = (fy - sr) * W / (E * sec.J)
    lam = Lz / sec.ry
    lp = 1.76 * r_
    lr = 1.38 * math.sqrt(sec.Iy * sec.J) / (sec.ry * sec.J * b1) * math.sqrt(1 + math.sqrt(1 + 27 * sec.Cw * b1**2 / sec.Iy))
    _eq(doc, f"lambda = L.b/r.y = {_n(Lz, 0)}/{_n(sec.ry, 2)} = {_n(lam, 1)}", "  (FLT)")
    _eq(doc, f"lambda.p = 1.76*sqrt(E/f.y) = {_n(lp, 1)}")
    _eq(doc, f"beta.1 = (f.y - sigma.r)*W/(E*J) = {_n(b1, 6)}", "  (1/mm)")
    _eq(doc, f"lambda.r = 1.38*sqrt(I.y*J)/(r.y*J*beta.1)*sqrt(1 + sqrt(1 + 27*C.w*beta.1^2/I.y)) = {_n(lr, 1)}")

    def mcr(_):
        return Cb * math.pi**2 * E * sec.Iy / Lz**2 * math.sqrt(sec.Cw / sec.Iy * (1 + 0.039 * sec.J * Lz**2 / sec.Cw))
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
    Lx, Ly, Lz = sec.kx * L, sec.ky * L, sec.kz * L
    k = 4 / 3 if acrescimo else 1.0
    tubo = api and sec.forma == "Pipe"
    fy_fa = Fy
    doc.par("1. Compressão — tensão admissível (AISC E2). Lx, Ly = K × comprimento destravado; K do pilar no "
            "pórtico deslocável (ábaco de alinhamento, como o SAP2000), 1,0 nas vigas e nos contraventamentos.",
            negrito=True)
    if tubo:
        dt = sec.d / sec.tw
        _eq(doc, f"D/t = {_n(dt, 1)}", "  (API 6.2.2: flambagem local se D/t > 60)")
        fy_fa, Fb_t, eq_t = S.tubo_api(sec, E, Fy)
        if dt > 60:
            _eq(doc, f"F.xe = 2*C*E*t/D = 2*0.3*{_n(E, 0)}/{_n(dt, 1)} = {_n(0.6 * E / dt, 1)}'MPa", "  (6.2.2-3)")
            _eq(doc, f"F.y' = min(F.xe, F.xc) = {_n(fy_fa, 1)}'MPa", "  (Fy usado em Fa)")
    klr = max(Lx / sec.rx, Ly / sec.ry)
    _eq(doc, f"K*L/r = max(L.x/r.x, L.y/r.y) = max({_n(Lx, 0)}/{_n(sec.rx, 2)}, {_n(Ly, 0)}/{_n(sec.ry, 2)}) = "
             f"{_n(klr, 1)}")
    Q = S.qs_u(sec, Fy)
    if sec.forma in ("Channel", "I/Wide Flange"):
        klr_ft = S.klr_u(sec, E, nu, L)
        if klr_ft > klr:
            nota = ("  (flexo-torção do U: Fe da E4 da AISC 360 com o K do pórtico, como o SAP2000)"
                    if sec.forma == "Channel" else
                    "  (torção do I: Fe da E4-4 da AISC 360 com o K do pórtico, como o SAP2000)")
            _eq(doc, f"K*L/r = pi*sqrt(E/F.e) = {_n(klr_ft, 1)}", nota)
            klr = klr_ft
    if Q < 1:
        _eq(doc, f"Q = Q.s = {_n(Q, 4)}", "  (Apêndice B5: mesa esbelta do perfil fora da biblioteca do SAP2000, como "
            "soldado)" if sec.soldado else "  (Apêndice B5: mesa esbelta do perfil laminado)")
    Cc = math.sqrt(2 * math.pi**2 * E / (Q * fy_fa))
    _eq(doc, f"C.c = sqrt(2*pi^2*E/(Q*F.y)) = sqrt(2*pi^2*{_n(E, 0)}/({_n(Q, 4)}*{_n(fy_fa, 1)})) = {_n(Cc, 1)}")
    Fa, eq_a = S.fa_aisc(E, fy_fa, klr, Q)
    if eq_a in ("E2-1", "A-B5-11"):
        _eq(doc, f"F.a = Q*(1 - (K*L/r)^2/(2*C.c^2))*F.y/(5/3 + 3/8*(K*L/r)/C.c - (K*L/r)^3/(8*C.c^3)) = "
                 f"{_n(Fa, 1)}'MPa", f"  ({eq_a}, KL/r < Cc)")
    else:
        _eq(doc, f"F.a = 12*pi^2*E/(23*(K*L/r)^2) = {_n(Fa, 1)}'MPa", "  (E2-2, KL/r ≥ Cc)")
    Fex, Fey = S._fe(E, Lx / sec.rx), S._fe(E, Ly / sec.ry)
    _eq(doc, f"F.ex' = 12*pi^2*E/(23*(L/r.x)^2) = {_n(Fex, 1)}'MPa; F.ey' = {_n(Fey, 1)}'MPa", "  (H1, amplificação)")
    out["Fa"] = Fa * k
    doc.par("2. Flexão — tensão admissível (capítulo F).", negrito=True)
    fk = Fy / S.KSI
    if tubo:
        _eq(doc, f"F.b = {_n(Fb_t, 1)}'MPa", f"  (API {eq_t})")
        out["Fbx"] = out["Fby"] = Fb_t * k
    elif sec.forma == "Pipe":
        Fb, eq = S.fb_x_asd(sec, E, Fy, Lz, Cb)
        _eq(doc, f"D/t = {_n(sec.d / sec.tw, 1)}; 3300/F.y = {_n(3300 / fk, 1)}; F.b = {_n(Fb, 1)}'MPa", f"  ({eq}; Fy em ksi)")
        out["Fbx"] = out["Fby"] = Fb * k
    else:
        lam = sec.bf / sec.tf if sec.forma == "Channel" else sec.bf / (2 * sec.tf)
        Af = sec.bf * sec.tf
        _eq(doc, f"b.f/(2*t.f) = {_n(lam, 2)}; 65/sqrt(F.y) = {_n(65 / math.sqrt(fk), 2)}; d/t.w = {_n(sec.d / sec.tw, 1)}; "
               f"640/sqrt(F.y) = {_n(640 / math.sqrt(fk), 1)}", "  (B5.1, Fy em ksi)")
        Lc = min(76 * sec.bf / S.POL / math.sqrt(fk), 20000 / ((sec.d / Af * S.POL) * fk)) * S.POL
        _eq(doc, f"L.c = min(76*b.f/sqrt(F.y), 20000/((d/A.f)*F.y)) = {_n(Lc, 0)}'mm", "  (F1-2, em in e ksi)")
        _eq(doc, f"L.b = {_n(Lz, 0)}'mm; C.b = {_n(Cb, 3)}", "  (F1.3)")
        if Lz > Lc and sec.forma != "Channel":
            h = sec.d - 2 * sec.tf
            rT = math.sqrt((sec.tf * sec.bf**3 / 12) / (sec.bf * sec.tf + h * sec.tw / 6))
            _eq(doc, f"r.T = {_n(rT, 2)}'mm; L.b/r.T = {_n(Lz / rT, 1)}; sqrt(102000*C.b/F.y) = "
                   f"{_n(math.sqrt(102e3 * Cb / fk), 1)}; sqrt(510000*C.b/F.y) = {_n(math.sqrt(510e3 * Cb / fk), 1)}",
                   "  (F1-6 / F1-7)")
        if Lz > Lc:
            _eq(doc, f"F.b = 12000*C.b/(L.b*d/A.f) = {_n(12e3 * Cb / (Lz * sec.d / Af) * S.KSI, 1)}'MPa", "  (F1-8)")
        Fbx, eqx = S.fb_x_asd(sec, E, Fy, Lz, Cb)
        _eq(doc, f"F.bx = {_n(Fbx, 1)}'MPa", f"  ({eqx}, ≤ 0,60·Fy)" if Lz > Lc else f"  ({eqx})")
        Fby, eqy = S.fb_y_asd(sec, Fy)
        _eq(doc, f"F.by = {_n(Fby, 1)}'MPa", f"  ({eqy})")
        if Q < 1:
            doc.par("Mesa esbelta: tensões admissíveis de flexão ≤ 0,60·Fy·Qs (Apêndice B5), como o SAP2000.")
        out["Fbx"], out["Fby"] = Fbx * k, Fby * k
    if k > 1:
        doc.par("Combinação com carga ambiental de projeto: tensões admissíveis × 4/3 (A5.2 / API 6.1.2).")
    return out
