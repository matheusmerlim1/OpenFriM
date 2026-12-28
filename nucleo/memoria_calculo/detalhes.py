"""Detalhe da verificação de uma barra por norma (ASD 89, AISC 360, NBR 8800)."""
from __future__ import annotations
import math
from nucleo.memoria import br
from nucleo.projeto import Projeto
from nucleo.memoria_calculo.documento import _Doc
from nucleo.passo.base import _n


def _secao_norma(s):
    from nucleo.normas.aisc360_16 import Secao
    from nucleo.sap.props_sap import de_projeto     # como o SAP2000 dimensiona (24/dez)
    return Secao.do_sap(de_projeto(s))


def detalhe_barra(doc: _Doc, proj: Projeto, f: int, r: dict):
    """Verificação desenvolvida da barra (a mais solicitada de cada seção), com os valores substituídos."""
    m = proj.sap
    b = m.barras[f]
    s = m.secoes.get(r.get("secao")) or m.secoes[b["secao"]]      # lista Auto Select: a escolhida (erros-38)
    mat = m.materiais[s["Material"]]
    E, Fy, nu = mat["E"], mat["Fy"], mat.get("nu", 0.3)
    L = r["L"]
    if s.get("np"):                                   # não prismática: a seção da estação (erros-38)
        from nucleo.normas.nao_prismatica import material, secao_norma
        sec, mat = secao_norma(m.secoes, s, L, r["estacao"]), material(m, s)
        E, Fy, nu = mat["E"], mat["Fy"], mat.get("nu", 0.3)
    else:
        sec = _secao_norma(s)
    d = r["detalhes"]
    norma = r.get("norma", "")
    nm = r.get("secao") or b["secao"]
    doc.par(f"Barra {f} — {nm} ({s['Material']}), L = {br(L, 0)} mm; combinação {r['combo']}, estação "
            f"{br(r['estacao'], 0)} mm; equação determinante {r['eq']}.", negrito=True)
    from nucleo.normas.envoltoria_aco import texto_passo      # "ENV Max/Min": o que é o passo (erros-24)
    if texto_passo(m, r["combo"]):
        doc.par(texto_passo(m, r["combo"]))
    doc.eq(f"E = {_n(E, 0)}'MPa")
    doc.eq(f"F.y = {_n(Fy, 1)}'MPa")
    doc.eq(f"A = {_n(sec.A, 1)}'mm^2")
    doc.eq(f"S.x = {_n(sec.Sx, 0)}'mm^3")
    doc.eq(f"S.y = {_n(sec.Sy, 0)}'mm^3")
    if sec.r33 or sec.r22:                            # não prismática: R33/R22 lineares entre as pontas
        doc.eq(f"r.x = {_n(sec.rx, 2)}'mm")
        doc.eq(f"r.y = {_n(sec.ry, 2)}'mm")
    else:
        doc.eq(f"r.x = sqrt(I.x/A) = sqrt({_n(sec.Ix, 0)}/{_n(sec.A, 1)}) = {_n(sec.rx, 2)}'mm")
        doc.eq(f"r.y = sqrt(I.y/A) = sqrt({_n(sec.Iy, 0)}/{_n(sec.A, 1)}) = {_n(sec.ry, 2)}'mm")
    _kl_global(doc, sec, E, L, d.get("kl_global"))
    if norma in ("AISC ASD 1989", "API RP 2A-WSD"):
        _detalhe_asd(doc, sec, E, Fy, L, r, d)
    elif norma.startswith("NBR"):
        _detalhe_nbr(doc, sec, E, Fy, nu, L, r, d)
    else:
        _detalhe_aisc360(doc, sec, E, Fy, L, r, d, norma)
    ok = r["razao"] <= 1.0
    doc.par(f"Razão {br(r['razao'], 3)} {'≤' if ok else '>'} 1,00 → {'ATENDE' if ok else 'NÃO ATENDE'}.",
            negrito=True)


def _kl_global(doc, sec, E, L, k):
    """Comprimento de flambagem pela flambagem global (AISC 360 Ap. 7 / NBR 8800 Anexo E com Ne da análise)."""
    if not k:
        return
    doc.par("Comprimento de flambagem pela análise de flambagem global da estrutura (Ne = λ·N):")
    if k.get("partes"):
        doc.par(f"Parte {k['parte']} de {k['partes']} do modelo (estruturas sem nó em comum): λ desta parte.")
    doc.eq(f"lambda = {_n(k['lambda'], 3)}", "  (1º modo positivo, mesma combinação)")
    doc.eq(f"N = {_n(k['N'] / 1e3, 2)}'kN")
    doc.eq(f"K.L3 = pi*sqrt(E*I.x/(lambda*N)) = pi*sqrt({_n(E, 0)}*{_n(sec.Ix, 0)}/({_n(k['lambda'], 3)}*"
           f"{_n(k['N'], 0)})) = {_n(k['KL3'], 0)}'mm")
    doc.eq(f"K.L2 = pi*sqrt(E*I.y/(lambda*N)) = pi*sqrt({_n(E, 0)}*{_n(sec.Iy, 0)}/({_n(k['lambda'], 3)}*"
           f"{_n(k['N'], 0)})) = {_n(k['KL2'], 0)}'mm", f"  (K = 1: L = {_n(L, 0)} mm)")


def _detalhe_asd(doc, sec, E, Fy, L, r, d):
    k = 4 / 3 if d.get("acrescimo_1_3") else 1.0
    rmin = min(sec.rx, sec.ry)
    klr = L / rmin
    Cc = math.sqrt(2 * math.pi ** 2 * E / Fy)
    doc.par("Compressão — AISC ASD E2 (K = 1):")
    doc.eq(f"K*L/r = {_n(L, 0)}/{_n(rmin, 2)} = {_n(klr, 1)}")
    doc.eq(f"C.c = sqrt(2*pi^2*E/F.y) = sqrt(2*pi^2*{_n(E, 0)}/{_n(Fy, 1)}) = {_n(Cc, 1)}")
    Fa = d["Fa"] / k
    if d.get("eq_Fa") == "E2-1":
        doc.eq(f"F.a = (1 - {_n(klr, 1)}^2/(2*{_n(Cc, 1)}^2))*{_n(Fy, 1)}/(5/3 + 3/8*{_n(klr, 1)}/{_n(Cc, 1)} - "
               f"{_n(klr, 1)}^3/(8*{_n(Cc, 1)}^3)) = {_n(Fa, 1)}'MPa", "  (E2-1)")
    else:
        doc.eq(f"F.a = 12*pi^2*{_n(E, 0)}/(23*{_n(klr, 1)}^2) = {_n(Fa, 1)}'MPa", "  (E2-2)")
    doc.par(f"Flexão — Fbx pela {d.get('eq_Fbx', '')} (Cb = {br(d.get('Cb', 1), 2)}), Fby pela {d.get('eq_Fby', '')}:")
    doc.eq(f"F.bx = {_n(d['Fbx'] / k, 1)}'MPa")
    doc.eq(f"F.by = {_n(d['Fby'] / k, 1)}'MPa")
    if k > 1:
        doc.par("Combinação com carga ambiental: tensões admissíveis × 4/3 (A5.2 / API 6.1.2):")
        doc.eq(f"F.a = 4/3*{_n(Fa, 1)} = {_n(d['Fa'], 1)}'MPa")
        doc.eq(f"F.bx = 4/3*{_n(d['Fbx'] / k, 1)} = {_n(d['Fbx'], 1)}'MPa")
        doc.eq(f"F.by = 4/3*{_n(d['Fby'] / k, 1)} = {_n(d['Fby'], 1)}'MPa")
    fa, fbx, fby = abs(d["fa"]), d["fbx"], d["fby"]
    doc.par("Tensões atuantes:")
    doc.eq(f"f.a = P/A = {_n(fa * sec.A / 1e3, 2)}*1000/{_n(sec.A, 1)} = {_n(fa, 2)}'MPa",
           "  (compressão)" if d["fa"] < 0 else "  (tração)")
    doc.eq(f"f.bx = M.3/S.x = {_n(fbx * sec.Sx / 1e6, 3)}*10^6/{_n(sec.Sx, 0)} = {_n(fbx, 2)}'MPa")
    doc.eq(f"f.by = M.2/S.y = {_n(fby * sec.Sy / 1e6, 3)}*10^6/{_n(sec.Sy, 0)} = {_n(fby, 2)}'MPa")
    Fa_, Fbx_, Fby_, cm = d["Fa"], d["Fbx"], d["Fby"], d.get("Cm", 0.85)
    eqn = r["eq"]
    kk = "*4/3" if k > 1 else ""          # o símbolo vem antes: o SMath refaz a razão com os valores da folha
    if eqn == "H1-1":
        Fex = 12 * math.pi ** 2 * E / (23 * (L / sec.rx) ** 2) * k
        Fey = 12 * math.pi ** 2 * E / (23 * (L / sec.ry) ** 2) * k
        doc.eq(f"F.ex' = 12*pi^2*E/(23*(L/r.x)^2){kk} = {_n(Fex, 1)}'MPa")
        doc.eq(f"F.ey' = 12*pi^2*E/(23*(L/r.y)^2){kk} = {_n(Fey, 1)}'MPa")
        doc.eq(f"C.m = {_n(cm, 2)}", "  (H1)")
        if fa >= min(Fex, Fey):
            doc.par(f"fa = {br(fa, 2)} MPa ≥ F'e = {br(min(Fex, Fey), 1)} MPa: a amplificação 1/(1 − fa/F'e) não existe "
                    "(barra instável): sem razão — a verificação não prossegue, como no SAP2000 "
                    "(\"Design can not proceed\"); NÃO atende.", negrito=True)
            return
        doc.eq(f"f.a/F.a + C.m*f.bx/((1 - f.a/F.ex')*F.bx) + C.m*f.by/((1 - f.a/F.ey')*F.by) = "
               f"{_n(fa, 2)}/{_n(Fa_, 1)} + {_n(cm, 2)}*{_n(fbx, 2)}/((1 - {_n(fa, 2)}/{_n(Fex, 1)})*{_n(Fbx_, 1)}) + "
               f"{_n(cm, 2)}*{_n(fby, 2)}/((1 - {_n(fa, 2)}/{_n(Fey, 1)})*{_n(Fby_, 1)}) = {_n(r['razao'], 3)}",
               "  (H1-1)")
    elif eqn == "H1-2":
        doc.eq(f"f.a/(0.60*F.y{kk}) + f.bx/F.bx + f.by/F.by = "
               f"{_n(fa, 2)}/(0.60*{_n(Fy * k, 1)}) + {_n(fbx, 2)}/{_n(Fbx_, 1)} + {_n(fby, 2)}/{_n(Fby_, 1)} = "
               f"{_n(r['razao'], 3)}", "  (H1-2)")
    elif eqn in ("H1-3", "6.22"):
        doc.eq(f"f.a/F.a + f.bx/F.bx + f.by/F.by = "
               f"{_n(fa, 2)}/{_n(Fa_, 1)} + {_n(fbx, 2)}/{_n(Fbx_, 1)} + {_n(fby, 2)}/{_n(Fby_, 1)} = "
               f"{_n(r['razao'], 3)}", f"  ({eqn}: fa/Fa ≤ 0,15)")
    else:
        doc.eq(f"f.a/(0.60*F.y{kk}) + f.bx/F.bx + f.by/F.by = "
               f"{_n(fa, 2)}/(0.60*{_n(Fy * k, 1)}) + {_n(fbx, 2)}/{_n(Fbx_, 1)} + {_n(fby, 2)}/{_n(Fby_, 1)} = "
               f"{_n(r['razao'], 3)}", f"  ({eqn})")


def _detalhe_aisc360(doc, sec, E, Fy, L, r, d, norma):
    dc, dx, dy = d.get("compressao", {}), d.get("flexao_x", {}), d.get("flexao_y", {})
    Pr, Pc = abs(d["Pr"]), abs(d["Pc"])
    dnv = norma.startswith("DNV")
    rmin = min(sec.rx, sec.ry)
    if d["Pr"] < 0 and dc:
        doc.par(f"Compressão — capítulo E (K = 1; modo {dc.get('modo', 'E3')}):")
        fe_flexao = math.pi ** 2 * E / (L / rmin) ** 2
        if abs(fe_flexao - dc["Fe"]) <= 1e-6 * dc["Fe"]:
            doc.eq(f"F.e = pi^2*E/(L/r)^2 = pi^2*{_n(E, 0)}/({_n(L, 0)}/{_n(rmin, 2)})^2 = {_n(dc['Fe'], 1)}'MPa")
        else:                       # modo de torção / flexo-torção: Fe não é a fórmula de flexão (ver flambagem)
            doc.eq(f"F.e = {_n(dc['Fe'], 1)}'MPa", f"  (modo {dc.get('modo', '')}: ver a flambagem acima)")
        if Fy / dc["Fe"] <= 2.25:
            doc.eq(f"F.cr = 0.658^(F.y/F.e)*F.y = 0.658^({_n(Fy, 1)}/{_n(dc['Fe'], 1)})*{_n(Fy, 1)} = "
                   f"{_n(dc['Fcr'], 1)}'MPa", "  (E3-2)")
        else:
            doc.eq(f"F.cr = 0.877*F.e = 0.877*{_n(dc['Fe'], 1)} = {_n(dc['Fcr'], 1)}'MPa", "  (E3-3)")
        doc.eq(f"P.n = F.cr*A.e = {_n(dc['Fcr'], 1)}*{_n(dc['Ae'], 1)}/1000 = {_n(dc['Fcr'] * dc['Ae'] / 1e3, 1)}'kN")
    else:
        doc.par("Tração — D2 (escoamento da seção bruta):")
        doc.eq(f"P.n = F.y*A.g = {_n(Fy, 1)}*{_n(sec.A, 1)}/1000 = {_n(Fy * sec.A / 1e3, 1)}'kN")
    fator = "γM" if dnv else ("Ω" if "ASD" in r.get("metodo", "ASD") else "φ")
    doc.eq(f"P.c = {_n(Pc / 1e3, 2)}'kN", f"  (resistência disponível, Pn com {fator})")
    if dx:
        doc.par(f"Flexão no eixo forte — capítulo F ({dx.get('eq', '')}):")
        if "Mp" in dx:
            doc.eq(f"M.p = F.y*Z.x = {_n(Fy, 1)}*{_n(sec.Zx, 0)}/10^6 = {_n(dx['Mp'] / 1e6, 2)}'kN*'m")
        if "Lp" in dx:
            doc.eq(f"L.p = 1.76*r.y*sqrt(E/F.y) = 1.76*{_n(sec.ry, 2)}*sqrt({_n(E, 0)}/{_n(Fy, 1)}) = {_n(dx['Lp'], 0)}'mm")
            doc.eq(f"L.r = {_n(dx['Lr'], 0)}'mm", "  (F2-6)")
            doc.eq(f"L.b = {_n(L, 0)}'mm")
            doc.eq(f"C.b = {_n(dx.get('Cb', d.get('Cb', 1)), 3)}", "  (F1-1)")
    doc.eq(f"M.cx = {_n(d['Mcx'] / 1e6, 2)}'kN*'m", "  (resistência disponível)")
    if d.get("Mcy"):
        doc.eq(f"M.cy = {_n(d['Mcy'] / 1e6, 2)}'kN*'m", f"  ({dy.get('eq', 'F6')})")
    doc.par("Solicitações e interação (capítulo H):")
    doc.eq(f"P.r = {_n(Pr / 1e3, 2)}'kN")
    doc.eq(f"M.rx = {_n(d['Mrx'] / 1e6, 3)}'kN*'m")
    doc.eq(f"M.ry = {_n(d['Mry'] / 1e6, 3)}'kN*'m")
    a = Pr / Pc if Pc else 0.0
    mx = abs(d["Mrx"]) / d["Mcx"] if d["Mcx"] else 0.0
    my = abs(d["Mry"]) / d["Mcy"] if d.get("Mcy") else 0.0
    eq = str(r.get("eq", ""))
    if eq == "H2-1":                                 # cantoneira simples: soma linear nos eixos principais
        doc.eq(f"P.r/P.c + M.rx/M.cx + M.ry/M.cy = {_n(a, 3)} + {_n(mx, 3)} + {_n(my, 3)} = {_n(r['razao'], 3)}",
               "  (H2-1; x, y = eixos principais w, z)")
    elif eq == "H3-6":                               # tubo retangular com torção significativa (H3.2)
        from nucleo.normas.aisc_tubo_ret import parcela_detalhe
        v = parcela_detalhe(d)
        doc.eq(f"T.r = {_n(d['Tr'] / 1e6, 3)}'kN*'m")
        doc.eq(f"T.c = {_n(d['Tc'] / 1e6, 3)}'kN*'m", "  (H3-1; Tr > 0,2·Tc)")
        vt = "(max(V.r2/V.c2, V.r3/V.c3) + T.r/T.c)" if d.get("Vmax") else "(V.r2/V.c2 + V.r3/V.c3 + T.r/T.c)"
        doc.eq(f"(P.r/P.c + M.rx/M.cx + M.ry/M.cy) + {vt}^2 = ({_n(a, 3)} + {_n(mx, 3)} + "
               f"{_n(my, 3)}) + {_n(v, 3)}^2 = {_n(r['razao'], 3)}", "  (H3-6)")
    elif "H1-2" in eq:                               # H1.3b (fora do plano), M.cx = Cb·Mc com Cb = 1
        doc.eq(f"max(P.r/P.c*(1.5 - 0.5*P.r/P.c) + (M.rx/M.cx)^2, M.rx/M.cx) = max({_n(a, 3)}*(1.5 - 0.5*{_n(a, 3)}) + "
               f"{_n(mx, 3)}^2, {_n(mx, 3)}) = {_n(r['razao'], 3)}", "  (H1.3b, H1-2)")
    elif (eq.endswith("a") if eq.startswith(("H1-1", "H1.3a")) else a >= 0.2):
        doc.eq(f"P.r/P.c + 8/9*(M.rx/M.cx + M.ry/M.cy) = {_n(a, 3)} + 8/9*({_n(mx, 3)} + {_n(my, 3)}) = "
               f"{_n(r['razao'], 3)}", f"  ({eq if eq.startswith('H1.3a') else 'H1-1a'})")
    else:
        doc.eq(f"P.r/(2*P.c) + (M.rx/M.cx + M.ry/M.cy) = {_n(a, 3)}/2 + {_n(mx, 3)} + {_n(my, 3)} = "
               f"{_n(r['razao'], 3)}", f"  ({eq if eq.startswith(('H1.3a', 'H1-1b')) else 'H1-1b'})")


def _detalhe_nbr(doc, sec, E, Fy, nu, L, r, d):
    dc, dx, dy = d.get("compressao", {}), d.get("flexao_x", {}), d.get("flexao_y", {})
    ga1 = d.get("gama_a1", 1.10)
    N, NR = abs(d["Pr"]), abs(d["Pc"])
    if d["Pr"] < 0 and dc:
        doc.par(f"Compressão — {'9.7' if d.get('norma_composto') == 'NBR 14762:2010' else '5.3'} (flambagem por "
                f"{dc.get('modo', '')}; Anexo E):")
        doc.eq(f"N.e = {_n(dc['Ne'] / 1e3, 1)}'kN")
        doc.eq(f"Q = {_n(dc['Q'], 3)}", f"  (Anexo F: {dc.get('Q_det', '')})")
        doc.eq(f"lambda.0 = sqrt(Q*A.g*f.y/N.e) = sqrt({_n(dc['Q'], 3)}*{_n(sec.A, 1)}*{_n(Fy, 1)}/{_n(dc['Ne'], 0)}) = "
               f"{_n(dc['lambda0'], 3)}")
        if dc["lambda0"] <= 1.5:
            doc.eq(f"chi = 0.658^(lambda.0^2) = 0.658^({_n(dc['lambda0'], 3)}^2) = {_n(dc['chi'], 3)}")
        else:
            doc.eq(f"chi = 0.877/lambda.0^2 = 0.877/{_n(dc['lambda0'], 3)}^2 = {_n(dc['chi'], 3)}")
        ga_c = dc.get("gama", ga1)
        doc.eq(f"N.cRd = chi*Q*A.g*f.y/gamma = {_n(dc['chi'], 3)}*{_n(dc['Q'], 3)}*{_n(sec.A, 1)}*{_n(Fy, 1)}/"
               f"({_n(ga_c, 2)}*1000) = {_n(NR / 1e3, 1)}'kN")
    else:
        doc.par("Tração — 5.2.2 (escoamento da seção bruta):")
        doc.eq(f"N.tRd = A.g*f.y/gamma.a1 = {_n(sec.A, 1)}*{_n(Fy, 1)}/({_n(ga1, 2)}*1000) = {_n(NR / 1e3, 1)}'kN")
    if dx:
        doc.par(f"Momento fletor resistente no eixo x — Anexo G (determinante: {dx.get('eq', '')}):")
        if "lambda_FLT" in dx:
            doc.eq(f"lambda = L.b/r.y = {_n(L, 0)}/{_n(sec.ry, 2)} = {_n(dx['lambda_FLT'], 1)}")
            doc.eq(f"lambda.p = 1.76*sqrt(E/f.y) = {_n(dx['lp_FLT'], 1)}")
            doc.eq(f"lambda.r = {_n(dx['lr_FLT'], 1)}")
            doc.eq(f"C.b = {_n(dx.get('Cb', 1), 3)}", "  (5.4.2.3)")
        if "Mpl" in dx:
            doc.eq(f"M.pl = Z.x*f.y = {_n(sec.Zx, 0)}*{_n(Fy, 1)}/10^6 = {_n(dx['Mpl'] / 1e6, 2)}'kN*'m")
    doc.eq(f"M.xRd = {_n(d['Mcx'] / 1e6, 2)}'kN*'m")
    if d.get("Mcy"):
        doc.eq(f"M.yRd = {_n(d['Mcy'] / 1e6, 2)}'kN*'m", f"  ({dy.get('eq', '')})")
    item = "NBR 14762, 9.9" if d.get("norma_composto") == "NBR 14762:2010" else "5.5.1.2"
    doc.par(f"Solicitações de cálculo e interação ({item}):")     # modelo inteiro (o pedaço não traduzia)
    doc.eq(f"N.Sd = {_n(N / 1e3, 2)}'kN")
    doc.eq(f"M.xSd = {_n(d['Mrx'] / 1e6, 3)}'kN*'m")
    doc.eq(f"M.ySd = {_n(d['Mry'] / 1e6, 3)}'kN*'m")
    a = N / NR if NR else 0.0
    nr = "N.cRd" if d["Pr"] < 0 and dc else "N.tRd"
    mx = abs(d["Mrx"]) / d["Mcx"] if d["Mcx"] else 0.0
    my = abs(d["Mry"]) / d["Mcy"] if d.get("Mcy") else 0.0
    if str(r.get("eq", "")).startswith("NBR 14762"):
        doc.eq(f"N.Sd/{nr} + M.xSd/M.xRd + M.ySd/M.yRd = {_n(a, 3)} + {_n(mx, 3)} + {_n(my, 3)} = "
               f"{_n(r['razao'], 3)}", "  (NBR 14762, 9.9)")
    elif a >= 0.2:
        doc.eq(f"N.Sd/{nr} + 8/9*(M.xSd/M.xRd + M.ySd/M.yRd) = {_n(a, 3)} + 8/9*({_n(mx, 3)} + {_n(my, 3)}) = "
               f"{_n(r['razao'], 3)}", "  (5.5.1.2 a)")
    else:
        doc.eq(f"N.Sd/(2*{nr}) + (M.xSd/M.xRd + M.ySd/M.yRd) = {_n(a, 3)}/2 + {_n(mx, 3)} + {_n(my, 3)} = "
               f"{_n(r['razao'], 3)}", "  (5.5.1.2 b)")
