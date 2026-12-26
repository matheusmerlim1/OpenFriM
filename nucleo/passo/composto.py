"""Passo a passo do perfil composto (seção General com as partes) pela NBR 8800 ou NBR 14762 — as mesmas contas de
nucleo.normas.composto, escritas com os números (20/dez). Também é o passo da U e da cantoneira simples pela
NBR 14762 (nucleo.normas.nbr14762.secao_frio).

Cada equação: fórmula, números substituídos e resultado, seguida da legenda "onde:" com os símbolos ainda não
explicados nesta barra. Compressão: Ne nos eixos principais e pela flexo-torção (equação cúbica com os números,
menor raiz positiva), λ0, χ e a área efetiva (NBR 14762, 9.2.2: tabela das paredes com λp e bef) ou o Q (NBR 8800,
Anexo F). Flexão: Me da FLT com a fórmula (seção fechada ou aberta com o coeficiente de Wagner), λ0 e χFLT."""
from __future__ import annotations

import math
import re

from nucleo.memoria_calculo.simbolos import onde
from nucleo.normas import composto as C
from nucleo.normas import composto_elastico as CE
from nucleo.passo.base import _eq, _n


class _P:
    """Escreve a equação (base._eq) e a legenda "onde:" dos símbolos novos."""

    def __init__(self, doc):
        self.doc, self.vistos, self.feitos = doc, set(), set()

    def __call__(self, texto: str, sufixo: str = ""):
        _eq(self.doc, texto, sufixo)
        onde(self.doc, texto, self.vistos)


def _kn(v):
    return _n(v / 1e3, 1)


def _c(v, casas=3):
    """Número da tabela com vírgula decimal."""
    return _n(v, casas).replace(".", ",")


def _ne(e, sec, E, G, dc):
    """Ne: flexão nos eixos principais, torção e a cúbica da flexo-torção (E.1.3 / 9.7.2.1)."""
    girado = dc.get("eixos_girados")
    if girado:
        e(f"I.1 = (I.33 + I.22)/2 + sqrt(((I.33 - I.22)/2)^2 + I.23^2) = {_n(dc['I1'], 0)}'mm^4")
        e(f"I.2 = (I.33 + I.22)/2 - sqrt(((I.33 - I.22)/2)^2 + I.23^2) = {_n(dc['I2'], 0)}'mm^4")
        nomes = (("N.e1", "I.1", "L.1", "s.1"), ("N.e2", "I.2", "L.1", "s.2"))
    else:
        nomes = tuple(("N.e3", "I.33", "L.3", "y.0") if "eixo 3" in n else ("N.e2", "I.22", "L.2", "x.0")
                      for n in dc.get("nomes", ("eixo 3", "eixo 2")))
    for (ne, i_, l_, _), I, L, N in zip(nomes, (dc["I1"], dc["I2"]), (dc["Lk1"], dc["Lk2"]), (dc["Ne1"], dc["Ne2"])):
        e(f"{ne} = pi^2*E*{i_}/{l_}^2 = pi^2*{_n(E, 0)}*{_n(I, 0)}/{_n(L, 0)}^2 = {_kn(N)}'kN", "  (E.1.1)")
    x0, y0, s1, s2 = dc["x0"], dc["y0"], dc["s1"], dc["s2"]
    if girado:
        for nm, s, v in (("s.1", s1, dc["e1"]), ("s.2", s2, dc["e2"])):
            e(f"{nm} = {_n(v[0], 4)}*x.0 + {_n(v[1], 4)}*y.0 = {_n(v[0], 4)}*({_n(x0, 2)}) + {_n(v[1], 4)}*"
              f"({_n(y0, 2)}) = {_n(s, 2)}'mm")
    e(f"r.0 = sqrt(({nomes[0][1]} + {nomes[1][1]})/A + x.0^2 + y.0^2) = sqrt(({_n(dc['I1'], 0)} + "
      f"{_n(dc['I2'], 0)})/{_n(sec.A, 1)} + ({_n(x0, 2)})^2 + ({_n(y0, 2)})^2) = {_n(dc['r0'], 2)}'mm")
    e(f"N.ez = (pi^2*E*C.w/L.z^2 + G*J)/r.0^2 = (pi^2*{_n(E, 0)}*{_n(sec.Cw, 0)}/{_n(dc['Lz'], 0)}^2 + "
      f"{_n(G, 0)}*{_n(sec.J, 0)})/{_n(dc['r0'], 2)}^2 = {_kn(dc['Nez'])}'kN", "  (E.1.1 c)")
    n1, n2 = nomes[0][0], nomes[1][0]
    a1, a2 = nomes[0][3], nomes[1][3]
    e(f"(N.e - {n1})*(N.e - {n2})*(N.e - N.ez) - N.e^2*(N.e - {n1})*({a1}/r.0)^2 - N.e^2*(N.e - {n2})*"
      f"({a2}/r.0)^2 = 0", "  (E.1.3, flexo-torção)")
    r0 = dc["r0"]
    _eq(e.doc, f"(N.e - {_kn(dc['Ne1'])})*(N.e - {_kn(dc['Ne2'])})*(N.e - {_kn(dc['Nez'])}) - N.e^2*(N.e - "
               f"{_kn(dc['Ne1'])})*({_n(s1, 2)}/{_n(r0, 2)})^2 - N.e^2*(N.e - {_kn(dc['Ne2'])})*({_n(s2, 2)}/"
               f"{_n(r0, 2)})^2 = 0", "  (N.e em kN)")
    e(f"N.e = {_kn(dc['Ne'])}'kN", f"  (menor raiz positiva → {dc['modo']})")


def _chi(e, l0, chi):
    if l0 <= 1.5:
        e(f"chi = 0.658^(lambda.0^2) = 0.658^({_n(l0, 3)}^2) = {_n(chi, 4)}", "  (λ0 ≤ 1,5)")
    else:
        e(f"chi = 0.877/lambda.0^2 = 0.877/{_n(l0, 3)}^2 = {_n(chi, 4)}", "  (λ0 > 1,5)")


def _aef(e, sec, E, sigma, cd, todas: bool = False):
    """Área efetiva pela largura efetiva (NBR 14762, 9.2.2.1): tabela das paredes e a soma das perdas (todas: cada
    parede n vezes, como na compressão; sem: o lado comprimido da flexão — CE.n_parede)."""
    lin, perdas = [], []
    for p in cd["paredes"]:
        if p["tipo"] not in ("AA", "AL") or not p["t"]:
            continue
        k = 4.0 if p["tipo"] == "AA" else 0.43
        lp = p["b"] / p["t"] / (0.95 * math.sqrt(k * E / sigma))
        bef = p["b"] * (1 - 0.22 / lp) / lp if lp > 0.673 else p["b"]
        lin.append([f"{p['parte'] + 1} – {p['nome']}", p["tipo"], _c(p["b"], 2), _c(p["t"], 3), _c(k, 2), _c(lp, 3),
                    _c(bef, 2)])
        if lp > 0.673:
            perdas.append((p["b"], bef, p["t"], CE.n_parede(p, todas)))
    e.doc.tabela(f"Larguras efetivas (σ = {_c(sigma, 1)} MPa)", ["Parede", "Tipo", "b (mm)", "t (mm)", "k", "λp",
                                                                "bef (mm)"], lin)
    e("lambda.p = (b/t)/(0.95*sqrt(k*E/sigma))", "  (9.2.2.1; AA: k = 4; AL: k = 0,43)")
    e("b.ef = b*(1 - 0.22/lambda.p)/lambda.p", "  (λp > 0,673; senão bef = b)")
    Aef = CE.area_efetiva_14762(cd["paredes"], sec.A, E, sigma, todas)
    if perdas:
        e(f"A.ef = A - Σ(b - b.ef)*t = {_n(sec.A, 1)} - (" + " + ".join(
            (f"{n}*" if n > 1 else "") + f"({_n(b, 2)} - {_n(bf, 2)})*{_n(t, 3)}" for b, bf, t, n in perdas)
          + f") = {_n(Aef, 1)}'mm^2")
    else:
        e(f"A.ef = A = {_n(Aef, 1)}'mm^2", "  (todas as paredes com λp ≤ 0,673)")
    return Aef


def _q8800(e, sec, E, fy, dc, cd):
    """Q pelo Anexo F: tabela das paredes (b/t × limite da Tabela F.1) e Q = Qs·Qa."""
    r_ = math.sqrt(E / fy)
    lin = []
    for p in cd["paredes"]:
        g = p["grupo"]
        lim = 0.11 * E / fy if g == "tubo" else CE.LIMITE_8800.get(g, 0.0) * r_
        bt = p["b"] / p["t"] if p["t"] else 0.0
        lin.append([f"{p['parte'] + 1} – {p['nome']}", g, _c(bt, 2), _c(lim, 2), "sim" if bt <= lim else "não"])
    e.doc.tabela("Paredes — b/t e limite da Tabela F.1", ["Parede", "Grupo", "b/t", "(b/t)lim", "Atende"], lin)
    qs = re.search(r"Qs = ([\d.]+)", dc.get("Q_det", ""))
    qa = re.search(r"Qa = ([\d.]+)", dc.get("Q_det", ""))
    if qs and qa:
        e(f"Q = Q.s*Q.a = {qs.group(1)}*{qa.group(1)} = {_n(dc['Q'], 3)}", "  (Anexo F)")
    else:
        e(f"Q = {_n(dc['Q'], 3)}", f"  (Anexo F: {dc.get('Q_det', '').replace('.', ',')})")


def flambagem_composto(doc, sec, E, nu, fy, L, Cb, ga1=1.10) -> dict:
    G = E / (2 * (1 + nu))
    cd = sec.composto
    frio = bool(cd.get("formado_frio"))
    norma = C.N14762 if frio else C.N8800
    Nc, dc = C.compressao(sec, E, G, fy, L, frio, ga1)
    out = {"Pc_c": Nc}
    e = _P(doc)
    doc.par(f"1. Compressão — {norma}" + (" (perfil composto)" if sec.forma == "General" else ""), negrito=True)
    e(f"G = E/(2*(1 + nu)) = {_n(E, 0)}/(2*(1 + {_n(nu, 2)})) = {_n(G, 0)}'MPa")
    e(f"J = {_n(sec.J, 0)}'mm^4", "  (seção fechada: Bredt)" if cd.get("fechada") else "")
    e(f"C.w = {_n(sec.Cw, 0)}'mm^6")
    e(f"x.0 = {_n(dc['x0'], 2)}'mm", "  (centro de cisalhamento − centroide)")
    e(f"y.0 = {_n(dc['y0'], 2)}'mm")
    _ne(e, sec, E, G, dc)
    l0, chi, Ne = dc["lambda0"], dc["chi"], dc["Ne"]
    if frio:
        e(f"lambda.0 = sqrt(A*f.y/N.e) = sqrt({_n(sec.A, 1)}*{_n(fy, 1)}/{_n(Ne, 0)}) = {_n(l0, 3)}", "  (9.7.2)")
        _chi(e, l0, chi)
        sigma = chi * fy
        e(f"sigma = chi*f.y = {_n(chi, 4)}*{_n(fy, 1)} = {_n(sigma, 1)}'MPa")
        Aef = _aef(e, sec, E, sigma, cd, todas=True)
        e(f"N.cRd = chi*A.ef*f.y/gamma = {_n(chi, 4)}*{_n(Aef, 1)}*{_n(fy, 1)}/(1.2*1000) = {_n(Nc / 1e3, 2)}'kN",
          "  (9.7.2, γ = 1,20)")
        out["Pc_t"] = sec.A * fy / C.GAMA_14762["t"]
        e(f"N.tRd = A*f.y/gamma = {_n(sec.A, 1)}*{_n(fy, 1)}/(1.1*1000) = {_n(out['Pc_t'] / 1e3, 2)}'kN",
          "  (9.6, γ = 1,10)")
    else:
        _q8800(e, sec, E, fy, dc, cd)
        Q = dc["Q"]
        e(f"lambda.0 = sqrt(Q*A.g*f.y/N.e) = sqrt({_n(Q, 3)}*{_n(sec.A, 1)}*{_n(fy, 1)}/{_n(Ne, 0)}) = {_n(l0, 3)}",
          "  (5.3.3.2)")
        _chi(e, l0, chi)
        e(f"N.cRd = chi*Q*A.g*f.y/gamma.a1 = {_n(chi, 4)}*{_n(Q, 3)}*{_n(sec.A, 1)}*{_n(fy, 1)}/"
          f"({_n(ga1, 2)}*1000) = {_n(Nc / 1e3, 2)}'kN", "  (5.3.2)")
        out["Pc_t"] = sec.A * fy / ga1
        e(f"N.tRd = A.g*f.y/gamma.a1 = {_n(sec.A, 1)}*{_n(fy, 1)}/({_n(ga1, 2)}*1000) = "
          f"{_n(out['Pc_t'] / 1e3, 2)}'kN", "  (5.2.2 a)")
    for k, eixo in enumerate(("3", "2")):
        M, d = C.flexao(sec, E, G, fy, L, Cb, eixo, frio, ga1)
        doc.par(f"{k + 2}. Momento fletor em torno do eixo {eixo} (M{eixo}{eixo}).", negrito=True)
        (_flexao_14762 if frio else _flexao_8800)(e, sec, E, G, fy, eixo, ga1, M, d, cd)
        out["Mcx" if eixo == "3" else "Mcy"] = M
    return out


def _me(e, sec, E, G, eixo, d, cd):
    """Momento crítico elástico da FLT (CE.mcr) com a fórmula e os números."""
    Ib, ib = (sec.Iy, "I.22") if eixo == "3" else (sec.Ix, "I.33")
    Lb, Cb, beta, Me = d["Lb"], d["Cb"], d.get("beta", 0.0), d["Me"]
    e(f"C.b = {_n(Cb, 3)}")
    e(f"L.b = {_n(Lb, 0)}'mm")
    if cd.get("fechada") or not beta:
        e(f"M.e = C.b*pi/L.b*sqrt(E*{ib}*G*J) = {_n(Cb, 3)}*pi/{_n(Lb, 0)}*sqrt({_n(E, 0)}*{_n(Ib, 0)}*{_n(G, 0)}*"
          f"{_n(sec.J, 0)})/10^6 = {_n(Me / 1e6, 3)}'kN*'m", "  (Cw = 0)")
        return
    e(f"beta = {_n(beta, 2)}'mm", "  (coeficiente de Wagner)")
    e(f"M.e = C.b*pi^2*E*{ib}/L.b^2*(sqrt((beta/2)^2 + G*J*L.b^2/(pi^2*E*{ib})) - abs(beta)/2) = {_n(Cb, 3)}*pi^2*"
      f"{_n(E, 0)}*{_n(Ib, 0)}/{_n(Lb, 0)}^2*(sqrt(({_n(beta, 2)}/2)^2 + {_n(G, 0)}*{_n(sec.J, 0)}*{_n(Lb, 0)}^2/"
      f"(pi^2*{_n(E, 0)}*{_n(Ib, 0)})) - {_n(abs(beta), 2)}/2)/10^6 = {_n(Me / 1e6, 3)}'kN*'m", "  (Cw = 0)")


def _chi_flt(e, l0, chi):
    if l0 <= 0.6:
        e("chi.FLT = 1", "  (λ0 ≤ 0,6)")
    elif l0 < 1.336:
        e(f"chi.FLT = 1.11*(1 - 0.278*lambda.0FLT^2) = 1.11*(1 - 0.278*{_n(l0, 3)}^2) = {_n(chi, 4)}",
          "  (0,6 < λ0 < 1,336)")
    else:
        e(f"chi.FLT = 1/lambda.0FLT^2 = 1/{_n(l0, 3)}^2 = {_n(chi, 4)}", "  (λ0 ≥ 1,336)")


def _flexao_14762(e, sec, E, G, fy, eixo, ga1, M, d, cd):
    """NBR 14762, 9.8.2: Wef (largura efetiva com σ = fy), FLT pela curva χFLT."""
    nome = "x" if eixo == "3" else "y"
    W = d["W"]
    e(f"W = {_n(W, 0)}'mm^3", f"  (eixo {eixo}, menor módulo elástico)")
    Aef = CE.area_efetiva_14762(cd["paredes"], sec.A, E, fy)
    if Aef < sec.A and "aef_fy" not in e.feitos:            # mesma tabela nos dois eixos: uma vez só
        e.feitos.add("aef_fy")
        _aef(e, sec, E, fy, cd)
    e(f"W.ef = W*A.ef/A = {_n(W, 0)}*{_n(Aef, 1)}/{_n(sec.A, 1)} = {_n(d['Wef'], 0)}'mm^3", "  (σ = fy)")
    chi = d["chi_FLT"]
    if d.get("FLT"):
        _me(e, sec, E, G, eixo, d, cd)
        l0 = d["lambda0_FLT"]
        e(f"lambda.0FLT = sqrt(W.ef*f.y/M.e) = sqrt({_n(d['Wef'], 0)}*{_n(fy, 1)}/{_n(d['Me'], 0)}) = {_n(l0, 3)}",
          "  (9.8.2.2)")
        _chi_flt(e, l0, chi)
    e(f"M.{nome}Rd = chi.FLT*W.ef*f.y/gamma = {_n(chi, 4)}*{_n(d['Wef'], 0)}*{_n(fy, 1)}/(1.1*10^6) = "
      f"{_n(M / 1e6, 3)}'kN*'m", f"  ({d['eq']}, γ = 1,10)")


def _flexao_8800(e, sec, E, G, fy, eixo, ga1, M, d, cd):
    """NBR 8800, 5.4.2.2: Z·fy ≤ 1,5·W·fy, Anexo F (paredes esbeltas) e FLT (Tabela G.1 ou curva da 14762)."""
    nome = "x" if eixo == "3" else "y"
    W, Z = d["W"], d["Z"]
    Mpl = Z * fy
    e(f"W = {_n(W, 0)}'mm^3", f"  (eixo {eixo}, menor módulo elástico)")
    e(f"Z = {_n(Z, 0)}'mm^3")
    e(f"M.pl = Z*f.y = {_n(Z, 0)}*{_n(fy, 1)}/10^6 = {_n(Mpl / 1e6, 3)}'kN*'m", "  (5.4.2.2)")
    e(f"1.5*W*f.y = 1.5*{_n(W, 0)}*{_n(fy, 1)}/10^6 = {_n(1.5 * W * fy / 1e6, 3)}'kN*'m", "  (5.4.2.2)")
    cand = [Mpl, 1.5 * W * fy]
    if CE.esbeltas_8800(cd["paredes"], E, fy):
        Q = CE.fator_q_8800(cd["paredes"], sec.A, E, fy)[0]
        e(f"Q*W*f.y = {_n(Q, 3)}*{_n(W, 0)}*{_n(fy, 1)}/10^6 = {_n(Q * W * fy / 1e6, 3)}'kN*'m", "  (Anexo F)")
        cand.append(Q * W * fy)
    if d.get("FLT") and cd.get("fechada"):
        Ib = sec.Iy if eixo == "3" else sec.Ix
        rb = math.sqrt(Ib / sec.A)
        ja, Mr = math.sqrt(sec.J * sec.A), 0.7 * fy * W
        lam, lp, lr = d["lambda_FLT"], d["lp_FLT"], d["lr_FLT"]
        e(f"r.b = sqrt({'I.22' if eixo == '3' else 'I.33'}/A) = sqrt({_n(Ib, 0)}/{_n(sec.A, 1)}) = {_n(rb, 2)}'mm")
        e(f"lambda.FLT = L.b/r.b = {_n(d['Lb'], 0)}/{_n(rb, 2)} = {_n(lam, 2)}", "  (Tabela G.1)")
        e(f"M.r = 0.7*f.y*W = 0.7*{_n(fy, 1)}*{_n(W, 0)}/10^6 = {_n(Mr / 1e6, 3)}'kN*'m")
        e(f"lambda.pFLT = 0.13*E*sqrt(J*A)/M.pl = 0.13*{_n(E, 0)}*{_n(ja, 1)}/{_n(Mpl, 0)} = {_n(lp, 2)}")
        e(f"lambda.rFLT = 2*E*sqrt(J*A)/M.r = 2*{_n(E, 0)}*{_n(ja, 1)}/{_n(Mr, 0)} = {_n(lr, 2)}")
        Mf = C._faixa(lam, lp, lr, Mpl, Mr, lambda x: 2.00 * d["Cb"] * E * ja / x, d["Cb"])
        if lam <= lp:
            e(f"M.FLT = M.pl = {_n(Mf / 1e6, 3)}'kN*'m", "  (G.2.1, λ ≤ λp)")
        elif lam <= lr:
            e(f"M.FLT = C.b*(M.pl - (M.pl - M.r)*(lambda.FLT - lambda.pFLT)/(lambda.rFLT - lambda.pFLT)) = "
              f"{_n(d['Cb'], 3)}*({_n(Mpl / 1e6, 3)} - ({_n(Mpl / 1e6, 3)} - {_n(Mr / 1e6, 3)})*({_n(lam, 2)} - "
              f"{_n(lp, 2)})/({_n(lr, 2)} - {_n(lp, 2)})) = {_n(Mf / 1e6, 3)}'kN*'m", "  (G.2.1, ≤ Mpl)")
        else:
            e(f"M.FLT = 2*C.b*E*sqrt(J*A)/lambda.FLT = 2*{_n(d['Cb'], 3)}*{_n(E, 0)}*{_n(ja, 1)}/({_n(lam, 2)}*10^6) = "
              f"{_n(Mf / 1e6, 3)}'kN*'m", "  (G.2.1, λ > λr; ≤ Mpl)")
        cand.append(Mf)
    elif d.get("FLT"):
        _me(e, sec, E, G, eixo, d, cd)
        l0 = d["lambda0_FLT"]
        e(f"lambda.0FLT = sqrt(W*f.y/M.e) = sqrt({_n(W, 0)}*{_n(fy, 1)}/{_n(d['Me'], 0)}) = {_n(l0, 3)}",
          "  (curva 9.8.2.2 da NBR 14762)")
        if l0 > 0.6:
            chi = C._chi_flt(l0)
            _chi_flt(e, l0, chi)
            Mf = chi * W * fy
            e(f"M.FLT = chi.FLT*W*f.y = {_n(chi, 4)}*{_n(W, 0)}*{_n(fy, 1)}/10^6 = {_n(Mf / 1e6, 3)}'kN*'m")
        else:
            Mf = Mpl
            e(f"M.FLT = M.pl = {_n(Mf / 1e6, 3)}'kN*'m", "  (λ0 ≤ 0,6)")
        cand.append(Mf)
    e(f"M.{nome}Rd = {_n(min(cand) / 1e6, 3)}/{_n(ga1, 2)} = {_n(M / 1e6, 3)}'kN*'m", f"  (menor; {d['eq']})")
