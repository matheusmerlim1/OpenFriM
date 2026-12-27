"""Detalhes da verificação de uma barra (como o Steel Design Details do SAP2000): a razão decomposta nas parcelas que
somadas dão o total — força normal, flexão no eixo forte (M33) e no fraco (M22) —, a equação que governou e os
valores de entrada (Pr, Pc, Mrx, Mcx, Mry, Mcy, Cb, KL/r, φ/Ω, Fy).

Fontes (não refaz a verificação, só decompõe o resultado já calculado):
- norma de barras (Projeto.verificar_aisc → {razao, eq, combo, estacao, detalhes}): AISC 360-16/-22 e DNV-OS-C101
  (H1-1a/H1-1b), NBR 8800 (5.5.1.2 a/b), AISC ASD 89 e API RP 2A-WSD (H1-1, H1-2, H1-3, H2-1, 6.20–6.22);
- tubo de andaime pela EN 12811-1 equação (9) (nucleo.tubos_en12811): M/Mpl,N,d = M/Mpl,d + o acréscimo pela força
  normal (Mpl,N,d = Mpl,d·cos(π/2·N/Npl,d));
- abraçadeira (nucleo.abracadeiras): escorregamento Fs/Fs,d ou a expressão (10) termo a termo.
Cada resultado: {"equacao", "formula", "termos": [{"nome", "expr", "valor"}], "total", "entradas": [(nome, valor,
unidade)], "notas": [...]}; a soma dos termos é o total (os testes conferem)."""
from __future__ import annotations

import math

KN, KNM = 1e3, 1e6                       # N → kN, N·mm → kN·m


def _termo(nome: str, expr: str, valor: float) -> dict:
    return {"nome": nome, "expr": expr, "valor": float(valor)}


def _resultado(equacao: str, formula: str, termos: list, total: float, entradas: list, notas=None) -> dict:
    return {"equacao": equacao, "formula": formula, "termos": termos, "total": float(total), "entradas": entradas,
            "notas": list(notas or [])}


def fator_resistencia(r: dict) -> tuple[str, str]:
    """("Ω", "1,67") / ("φ", "0,90") / ("γM", "1,15") / ("γa1", "1,10") do método da verificação."""
    norma, met, d = r.get("norma", ""), str(r.get("metodo", "")), r.get("detalhes", {})
    if norma.startswith("NBR"):
        return "γa1", f"{d.get('gama_a1', 1.10):.2f}".replace(".", ",")
    if norma.startswith("DNV"):
        return "γM", met
    if "ASD 1989" in norma or norma.startswith("API"):
        return "tensões admissíveis", "—"
    return ("φ", "0,90") if met == "LRFD" else ("Ω", "1,67")


def parcelas_norma(r: dict, sec=None, E: float | None = None, Fy: float | None = None) -> dict:
    """Parcelas da razão da barra pela norma de barras. sec (nucleo.normas.aisc360_16.Secao), E e Fy (MPa) são
    opcionais: dão KL/r e, na H1-1 da ASD 89, separam as duas flexões amplificadas."""
    d = r.get("detalhes", {}) or {}
    if "fa" in d:
        return _parcelas_asd(r, d, sec, E, Fy)
    return _parcelas_h1(r, d, sec, Fy)


def _klr(sec, L) -> float | None:
    if sec is None or not L or not sec.A:
        return None
    return L / min(sec.rx, sec.ry)


def _parcelas_h1(r, d, sec, Fy) -> dict:
    """AISC 360 / DNV (H1-1a/b) e NBR 8800 (5.5.1.2 a/b): Pr/Pc + 8/9·(Mrx/Mcx + Mry/Mcy) ou Pr/(2Pc) + Mrx/Mcx + …"""
    Pr, Pc = abs(d.get("Pr", 0.0)), abs(d.get("Pc", 0.0))
    Mrx, Mcx, Mry, Mcy = abs(d.get("Mrx", 0.0)), d.get("Mcx", 0.0), abs(d.get("Mry", 0.0)), d.get("Mcy", 0.0)
    a = Pr / Pc if Pc else 0.0
    mx = Mrx / Mcx if Mcx else 0.0
    my = Mry / Mcy if Mcy else 0.0
    eq = str(r.get("eq", ""))
    nbr = eq.startswith(("5.5.1.2", "NBR 14762"))
    if eq.startswith("NBR 14762"):                       # perfil composto formado a frio: soma linear (9.9)
        termos = [_termo("Força normal", "NSd/NRd", a), _termo("Flexão M33", "MxSd/MxRd", mx),
                  _termo("Flexão M22", "MySd/MyRd", my)]
        ent = [("NSd", Pr / KN, "kN"), ("NRd", Pc / KN, "kN"), ("MxSd (M33)", Mrx / KNM, "kN·m"),
               ("MxRd (M33)", Mcx / KNM, "kN·m"), ("MySd (M22)", Mry / KNM, "kN·m"), ("MyRd (M22)", Mcy / KNM, "kN·m"),
               *entradas_kl(d)]
        return _resultado(eq, "NSd/NRd + MxSd/MxRd + MySd/MyRd ≤ 1,0  (NBR 14762, 9.9)", termos,
                          r.get("razao", a + mx + my), ent, d.get("avisos", []))
    forte = a >= 0.2 if eq not in ("H1-1a", "H1-1b", "5.5.1.2 a)", "5.5.1.2 b)") else eq.endswith(("a", "a)"))
    if eq.startswith("H1.3a,"):                          # H1.3a: H1-1 com o Mc no plano (aisc_h1)
        forte = eq.endswith("a")
    tubo = sec is not None and sec.forma == "Pipe" and not getattr(sec, "conjunto", False)
    nome_mx = "Flexão M resultante (√(M2² + M3²), tubo)" if tubo else "Flexão no eixo forte (M33)"
    if eq == "H2-1":                                     # cantoneira simples (seção assimétrica): soma linear
        termos = [_termo("Força normal", "Pr/Pc", a), _termo("Flexão no eixo principal maior (w)", "Mrw/Mcw", mx),
                  _termo("Flexão no eixo principal menor (z)", "Mrz/Mcz", my)]
        formula = "Pr/Pc + Mrw/Mcw + Mrz/Mcz  (H2-1)"
    elif "H1-2" in eq:                                   # H1.3b: fora do plano (Mcx = Cb·Mc com Cb = 1, aisc_h1)
        fora = a * (1.5 - 0.5 * a) + mx * mx
        termos = ([_termo("Força normal", "Pr/Pc·(1,5 − 0,5·Pr/Pc)", a * (1.5 - 0.5 * a)),
                   _termo(nome_mx, "(Mrx/(Cb·Mcx))²", mx * mx)] if fora >= mx else
                  [_termo("Força normal", "—", 0.0), _termo(nome_mx, "Mrx/(Cb·Mcx)", mx)])
        formula = "max[Pr/Pc·(1,5 − 0,5·Pr/Pc) + (Mrx/(Cb·Mcx))², Mrx/(Cb·Mcx)]  (H1.3b, H1-2)"
    elif eq == "H3-6":                                   # tubo retangular com torção significativa (H3.2)
        v = _parcela_torcao(d)
        termos = [_termo("Força normal", "Pr/Pc", a), _termo(nome_mx, "Mrx/Mcx", mx),
                  _termo("Flexão no eixo fraco (M22)", "Mry/Mcy", my),
                  _termo("Cortante e torção", VT_MAX if d.get("Vmax") else VT_SOMA, v * v)]
        formula = H36_MAX if d.get("Vmax") else H36_SOMA
    elif forte:
        termos = [_termo("Força normal", "Pr/Pc", a), _termo(nome_mx, "8/9·Mrx/Mcx", 8 / 9 * mx),
                  _termo("Flexão no eixo fraco (M22)", "8/9·Mry/Mcy", 8 / 9 * my)]
        formula = "Pr/Pc + 8/9·(Mrx/Mcx + Mry/Mcy)  (Pr/Pc ≥ 0,2)"
    else:
        termos = [_termo("Força normal", "Pr/(2·Pc)", a / 2), _termo(nome_mx, "Mrx/Mcx", mx),
                  _termo("Flexão no eixo fraco (M22)", "Mry/Mcy", my)]
        formula = "Pr/(2·Pc) + (Mrx/Mcx + Mry/Mcy)  (Pr/Pc < 0,2)"
    if tubo:
        termos = termos[:2]
    if nbr:
        formula = _nbr(formula)
        for t in termos:
            t["expr"] = _nbr(t["expr"])
    sinal = "compressão" if d.get("Pr", 0.0) < 0 else "tração"
    simb, val = fator_resistencia(r)
    dc = d.get("compressao", {}) or {}
    ent = [(f"Pr — força normal ({sinal})", Pr / KN, "kN"), ("Pc — resistência disponível", Pc / KN, "kN"),
           ("Pr/Pc", a, ""), ("Mrx — momento solicitante (eixo forte)", Mrx / KNM, "kN·m"),
           ("Mcx — resistência disponível (eixo forte)", Mcx / KNM, "kN·m"),
           ("Mry — momento solicitante (eixo fraco)", Mry / KNM, "kN·m"),
           ("Mcy — resistência disponível (eixo fraco)", Mcy / KNM, "kN·m"), ("Cb", d.get("Cb", 1.0), "")]
    klr = _klr(sec, r.get("L"))
    if klr is not None:
        ent.append(("KL/r (K = 1)", klr, ""))
    if dc.get("Fcr"):
        ent.append((f"Fcr — compressão ({dc.get('modo', 'E3')})", dc["Fcr"], "MPa"))
    if d.get("Tc"):                                      # tubo retangular: torção e cortante na estação
        ent += [("Tr — torção na estação", d["Tr"] / KNM, "kN·m"), ("Tc — resistência à torção (H3-1)",
                d["Tc"] / KNM, "kN·m"), ("Tr/Tc", d["Tr"] / d["Tc"], "")]
    ent += entradas_kl(d)
    ent.append((f"{simb} — fator de resistência", val, ""))
    if Fy:
        ent.append(("Fy", Fy, "MPa"))
    notas = ["Tubo circular: os dois momentos somados vetorialmente (SRSS) antes da interação."] if tubo else []
    if sec is not None and sec.forma == "Box/Tube":
        notas.append("Tubo retangular (F7, sem flambagem lateral com torção): larguras planas b = B − 2t e h = D − 2t, "
                     "como o SAP2000; torção só entra na interação (H3-6) com Tr > 0,2·Tc.")
    return _resultado(eq, formula, termos, r.get("razao", sum(t["valor"] for t in termos)), ent, notas)


VT_SOMA, VT_MAX = "(Vr2/Vc2 + Vr3/Vc3 + Tr/Tc)²", "(máx(Vr2/Vc2; Vr3/Vc3) + Tr/Tc)²"
H36_SOMA = "(Pr/Pc + Mrx/Mcx + Mry/Mcy) + (Vr2/Vc2 + Vr3/Vc3 + Tr/Tc)²  (H3-6, Tr > 0,2·Tc)"
H36_MAX = "(Pr/Pc + Mrx/Mcx + Mry/Mcy) + (máx(Vr2/Vc2; Vr3/Vc3) + Tr/Tc)²  (H3-6 da 360-22, Tr > 0,2·Tc)"


def _parcela_torcao(d: dict) -> float:
    """Vr2/Vc2 + Vr3/Vc3 + Tr/Tc da H3-6 (0 sem as resistências no detalhe)."""
    from nucleo.normas.aisc_tubo_ret import parcela_detalhe
    return parcela_detalhe(d)


def entradas_kl(d: dict) -> list:
    """Razões pelas duas normas (opção NBR 8800 + NBR 14762) e λ, N e KL da flambagem global (opção da
    verificação) comparados com K = 1 (comprimento do objeto)."""
    out = [(f"Razão pela {n}", v, "") for n, v in (d.get("razoes_normas") or {}).items()]
    k = d.get("kl_global")
    if not k:
        return out
    if k.get("partes"):
        out = out + [("Parte independente do modelo (sem nó em comum)", k["parte"], f"/ {k['partes']}")]
    return out + [("λ — 1º modo positivo da flambagem global", k["lambda"], ""), ("N — compressão na combinação",
                                                                          k["N"] / KN, "kN"),
            ("KL3 = π·√(E·I33/(λ·N))", k["KL3"], "mm"), ("KL2 = π·√(E·I22/(λ·N))", k["KL2"], "mm"),
            ("L do objeto (K = 1)", k["L"], "mm")]


def _nbr(txt: str) -> str:
    """Símbolos da AISC → os da NBR 8800 (5.5.1.2)."""
    for a, b in (("Pr", "NSd"), ("Pc", "NRd"), ("Mrx", "MxSd"), ("Mcx", "MxRd"), ("Mry", "MySd"), ("Mcy", "MyRd")):
        txt = txt.replace(a, b)
    return txt


def _parcelas_asd(r, d, sec, E, Fy) -> dict:
    """AISC ASD 89 / API RP 2A-WSD: tensões atuantes ÷ admissíveis (com o acréscimo de 1/3 já nas admissíveis)."""
    eq = str(r.get("eq", ""))
    fa, Fa, fbx, Fbx, fby, Fby = abs(d["fa"]), d["Fa"], d["fbx"], d["Fbx"], d["fby"], d.get("Fby") or 1e-9
    k = 4 / 3 if d.get("acrescimo_1_3") else 1.0
    F06 = 0.60 * (d.get("Fy_local") or Fy or 0.0) * k
    Ft = d.get("Ft") or F06                             # Ft sobrescrito no SAP2000 (erros-30): só no fa da tração
    cm = d.get("Cm", 0.85)
    total = r.get("razao", 0.0)
    if eq in ("H1-1", "6.20"):
        ta = _termo("Força normal", "fa/Fa", fa / Fa)
        if r.get("erro"):                               # fa ≥ F'e: sem razão, como o SAP2000 (erros-15)
            fe = min(d.get("Fex") or math.inf, d.get("Fey") or math.inf)
            termos = [ta, _termo("Barra instável: fa ÷ menor F'e (≥ 1)", "fa/F'e", fa / fe if fe < math.inf else 0.0)]
        elif sec is not None and E and r.get("L"):
            fex = d.get("Fex") or 12 * math.pi ** 2 * E / (23 * (r["L"] / sec.rx) ** 2) * k
            fey = d.get("Fey") or 12 * math.pi ** 2 * E / (23 * (r["L"] / sec.ry) ** 2) * k
            tx = cm * fbx / ((1 - fa / fex) * Fbx)
            ty = d.get("Cmy", cm) * fby / ((1 - fa / fey) * Fby) if eq == "H1-1" else 0.0
            termos = [ta, _termo("Flexão no eixo forte (amplificada)", "Cm·fbx/((1 − fa/F'ex)·Fbx)", tx),
                      _termo("Flexão no eixo fraco (amplificada)", "Cm·fby/((1 − fa/F'ey)·Fby)", ty)]
        else:
            termos = [ta, _termo("Flexão (amplificada)", "Cm·fb/((1 − fa/F'e)·Fb)", total - fa / Fa)]
        formula = "fa/Fa + Cm·fbx/((1 − fa/F'ex)·Fbx) + Cm·fby/((1 − fa/F'ey)·Fby)"
    elif eq in ("H1-3", "6.22"):
        termos = [_termo("Força normal", "fa/Fa", fa / Fa), _termo("Flexão no eixo forte", "fbx/Fbx", fbx / Fbx),
                  _termo("Flexão no eixo fraco", "fby/Fby", fby / Fby)]
        formula = "fa/Fa + fbx/Fbx + fby/Fby  (fa/Fa ≤ 0,15)"
    elif eq == "H2-1" and fa / Ft + fbx / max(Fbx, F06) + fby / max(Fby, F06) < fbx / Fbx + fby / Fby - 1e-12:
        termos = [_termo("Flexão no eixo forte", "fbx/Fbx", fbx / Fbx), _termo("Flexão no eixo fraco", "fby/Fby",
                                                                               fby / Fby)]
        formula = "fbx/Fbx + fby/Fby  (H2-1: só a flexão, com a FLT)"
    elif eq == "H2-1":                                  # tração: Fb ≥ 0,60·Fy (como o SAP2000)
        termos = [_termo("Força normal", "fa/Ft" if d.get("Ft") else "fa/(0,60·Fy)", fa / Ft if Ft else 0.0),
                  _termo("Flexão no eixo forte", "fbx/máx(Fbx; 0,60·Fy)", fbx / max(Fbx, F06)),
                  _termo("Flexão no eixo fraco", "fby/máx(Fby; 0,60·Fy)", fby / max(Fby, F06))]
        formula = "fa/(0,60·Fy) + fbx/máx(Fbx; 0,60·Fy) + fby/máx(Fby; 0,60·Fy)"
    else:                                               # H1-2, 6.21: fa/(0,60·Fy)
        termos = [_termo("Força normal", "fa/(0,60·Fy)", fa / F06 if F06 else 0.0),
                  _termo("Flexão no eixo forte", "fbx/Fbx", fbx / Fbx),
                  _termo("Flexão no eixo fraco", "fby/Fby", fby / Fby)]
        formula = "fa/(0,60·Fy) + fbx/Fbx + fby/Fby"
    if sec is not None and sec.forma == "Pipe" and not sec.conjunto:     # tubo: momento resultante em fbx
        termos = [t for t in termos if "fby" not in t["expr"]]
    ent = [(f"fa — tensão normal ({'compressão' if d['fa'] < 0 else 'tração'})", fa, "MPa"), ("Fa — admissível", Fa, "MPa"),
           ("fbx — tensão de flexão (eixo forte)", fbx, "MPa"), ("Fbx — admissível", Fbx, "MPa"),
           ("fby — tensão de flexão (eixo fraco)", fby, "MPa"), ("Fby — admissível", d.get("Fby", 0.0), "MPa"),
           ("Cm", cm, ""), ("Cb", d.get("Cb", 1.0), "")]
    if d.get("Cmy") is not None and d["Cmy"] != cm:
        ent.append(("Cm (eixo fraco)", d["Cmy"], ""))
    klr = _klr(sec, r.get("L"))
    if d.get("KLr") is not None:
        ent.append(("KL/r (K do pórtico deslocável, como o SAP2000)", d["KLr"], ""))
    elif klr is not None:
        ent.append(("KL/r (K = 1)", klr, ""))
    ent.append(("Acréscimo de 1/3 (carga ambiental)", "sim" if k > 1 else "não", ""))
    if Fy:
        ent.append(("Fy", Fy, "MPa"))
    if r.get("erro"):
        return {**_resultado(eq, formula, termos, total, ent, [r["erro"]]), "instavel": True}
    return _resultado(eq, formula, termos, total, ent)


def parcelas_tubo(x: dict, gama_f: float | None = None) -> dict:
    """Tubo de andaime pela EN 12811-1 equação (9) (um item de tubos_en12811.verificar()['tubos'])."""
    n = abs(x["N"]) / x["Npl_d"] if x["Npl_d"] else 0.0
    mm = x["M"] / x["Mpl_d"] if x["Mpl_d"] else 0.0
    if x.get("governa") == "V":
        termos = [_termo("Cortante", "V/Vpl,d", x["rv"])]
        formula = "V/Vpl,d (o cortante governa; a (9) só vale com V ≤ Vpl,d/3)"
    elif n >= 1:
        termos = [_termo("Força normal", "|N|/Npl,d", n), _termo("Flexão", "M/Mpl,d", mm)]
        formula = "|N|/Npl,d + M/Mpl,d  (|N| ≥ Npl,d)"
    else:
        termos = [_termo("Flexão", "M/Mpl,d", mm),
                  _termo("Acréscimo pela força normal", "M/Mpl,N,d − M/Mpl,d", x["r9"] - mm)]
        formula = "M/Mpl,N,d,  Mpl,N,d = Mpl,d·cos(π/2·N/Npl,d)"
    ent = [(f"N — força normal de cálculo ({'compressão' if x['N'] < 0 else 'tração'})", abs(x["N"]) / KN, "kN"),
           ("M — momento resultante de cálculo", x["M"] / KNM, "kN·m"), ("V — cortante resultante de cálculo",
                                                                        x["V"] / KN, "kN"),
           ("Npl,d", x["Npl_d"] / KN, "kN"), ("Mpl,d", x["Mpl_d"] / KNM, "kN·m"),
           ("Mpl,N,d", x["MplN_d"] / KNM, "kN·m"), ("Vpl,d", x["Vpl_d"] / KN, "kN"), ("N/Npl,d", n, ""),
           ("V/Vpl,d (limite 1/3)", x["rv"], ""), ("Ø D", x.get("D", 0.0), "mm"), ("Parede t", x.get("t", 0.0), "mm"),
           ("fy", x.get("fy", 0.0), "MPa"), ("Tubos no feixe", x.get("tubos", 1), "")]
    if gama_f:
        ent.append(("γF (esforços de cálculo = γF × característicos)", gama_f, ""))
    notas = [x["aviso"]] if x.get("aviso") else []
    return _resultado("EN 12811-1 eq. (9)" if x.get("governa") != "V" else "EN 12811-1 V/Vpl,d", formula, termos,
                      x["razao"], ent, notas)


def parcelas_abracadeira(x: dict) -> dict:
    """Abraçadeira (um item de abracadeiras.verificar()['abracadeiras']): escorregamento ou expressão (10)."""
    ed, rd, gov, rz = x["Ed"], x["Rd"], x["governa"], x.get("razoes", {})
    if gov == "(10)":
        termos = [_termo("Escorregamento no tubo 1", "Fs1/(2·Fs,d)", ed["Fs1"] / (2 * rd["Fs"])),
                  _termo("Escorregamento no tubo 2", "Fs2/(2·Fs,d)", ed["Fs2"] / (2 * rd["Fs"])),
                  _termo("Arrancamento", "Fp/Fp,d", rz.get("Fp", 0.0))]
        if "MB" in rd:
            termos.append(_termo("Momento cruciforme", "MB/(2·MB,d)", ed["MB"] / (2 * rd["MB"])))
        formula = "(Fs1 + Fs2)/(2·Fs,d) + Fp/Fp,d + MB/(2·MB,d)  — expressão (10)"
    elif gov in ("Fs1", "Fs2"):
        termos = [_termo(f"Escorregamento no tubo {gov[-1]}", f"{gov}/Fs,d", rz[gov])]
        formula = f"{gov}/Fs,d" + ("  (abraçadeira que gira: só escorregamento)" if x.get("giro") else "")
    elif gov == "Fs":
        termos = [_termo("Escorregamento", "max(Fs1, Fs2)/Fs,d", rz["Fs"])]
        formula = "max(Fs1, Fs2)/Fs,d"
    else:
        termos = [_termo({"Fp": "Arrancamento", "MB": "Momento cruciforme", "MT": "Momento de rotação"}.get(gov, gov),
                         f"{gov}/{gov},d", rz.get(gov, x["razao"]))]
        formula = f"{gov}/{gov},d"
    ent = [(f"{k} — de cálculo", ed[k], "kN·m" if k in ("MB", "MT") else "kN") for k in ("Fs1", "Fs2", "Fp", "MB", "MT")
           if k in ed and (k not in ("MB", "MT") or not x.get("giro"))]
    ent += [(f"{k},d — resistência", v, "kN·m" if k in ("MB", "MT") else "kN") for k, v in rd.items()]
    ent += [(f"Razão {k}", v, "") for k, v in rz.items()]
    ent += [(f"{k}/{k},d (informativo)", v, "") for k, v in (x.get("info") or {}).items()]
    notas = [x["aviso"]] if x.get("aviso") else []
    return _resultado(f"EN 12811-1 abraçadeira — {gov}", formula, termos, x["razao"], ent, notas)


def abracadeiras_da_barra(m, f: int, res: dict | None) -> list[dict]:
    """Abraçadeiras ligadas à barra (nas pontas dela ou do tubo 2 dela), da maior razão para a menor."""
    if not res or f not in m.barras:
        return []
    b = m.barras[f]
    lst = [x for x in res.get("abracadeiras", []) if x.get("no") in (b["i"], b["j"]) or f in (x.get("tubo2") or [])]
    return sorted(lst, key=lambda x: -x["razao"])
