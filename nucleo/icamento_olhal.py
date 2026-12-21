"""Olhal (padeye) do içamento pela DNV-ST-N001 (ed. set/2018, emenda jan/2020) Anexo P — contas LRFD:

- cargas (P.2.6): Fd = FSD·cos ν·γc·γf, Fdl = FSD·sen ν·γc·γf, Me = Fdl·h. A força lateral não fica abaixo de 3 % da
  força da linga (16.9.3.1): sen ν é tomado como no mínimo 0,03. γc = 1,30 (Tab. 16-5, olhal e ligação ao
  apoio), γf = 1,30 (16.8.2.4, DAF padrão da Tab. 16-1);
- pressão de contato no furo (P.2.7): Dpin/DH < 0,96 → σy/γm ≥ 0,18·√(Fd·(1/Dpin − 1/DH)·E·β/t); senão
  σy/γm ≥ 0,036·√(Fd·E·β/(DH·t)); com δ > 1,3, β' = β·(δ − 0,3);
- arrancamento (P.2.8): σy/γm ≥ 1,7·Fd/((2·Rpad − DH)·t), Rpad = (Rpl·tpl + 2·Rch·tch)/t, t = tpl + 2·tch;
- solda das chapas de reforço (P.2.9): σy/γm ≥ Fd·tch/(1,5·t·Dch·a)·δ, δ = 4·tan ν·h/t + 1 (a = garganta);
- base (P.2.10.2: combinadas por norma reconhecida): AISC 360-16 H1-1 na seção retangular da chapa na base
  (D2 tração φ = 0,90; F11 flexão φ = 0,90, Cb = 1) e J4.2(a) no cortante (φ = 1,00, 0,60·Fy·Agv);
- requisitos geométricos (P.2.4.2 / 16.9.5): raio externo ≥ Ø do furo; espessura no furo ≥ 75 % da largura
  interna da manilha; reforço de um lado ≤ espessura da chapa principal.

γm = 1,15 (5.9.8.4, aço estrutural no ULS); E = 200 000 MPa. Premissas do programa: chapa do olhal vertical e no
plano da linga (16.9.2.2), furo centrado sobre a base, força lateral aplicada a h acima do furo (Me = Fdl·h no furo e
Fdl·(h + hb) na base). Unidades N e mm."""
from __future__ import annotations

import math

GAMA_C = 1.30             # Tab. 16-5: olhais e sua ligação à estrutura
GAMA_M = 1.15             # 5.9.8.4: aço estrutural, ULS
E_ACO = 200000.0          # MPa
LATERAL_MIN = 0.03        # 16.9.3.1: força lateral de 3 % da força da linga
PHI_T = PHI_B = 0.90      # AISC 360-16 D2(a) e F1
PHI_V = 1.00              # AISC 360-16 J4.2(a)


def espessuras(g: dict, corrosao_mm: float = 0.0, faces: str = "internas") -> dict:
    """Cópia de g com as chapas descontadas da corrosão: faces = "todas" tira corrosao_mm de cada face da chapa
    (olhal é chapa aberta, sem face interna); "internas"/"nenhuma" não mudam o olhal."""
    g = dict(g)
    if faces == "todas" and corrosao_mm > 0:
        for k in ("tpl", "tch"):
            if float(g.get(k) or 0) > 0:
                g[k] = max(float(g[k]) - 2 * corrosao_mm, 0.0)
    return g


def espessura_total(g: dict) -> float:
    return float(g["tpl"]) + 2 * float(g.get("tch") or 0)


def rpad(g: dict) -> float:
    """P.2.5.1: raio equivalente Rpad = (Rpl·tpl + 2·Rch·tch)/t."""
    t = espessura_total(g)
    return (float(g["Rpl"]) * float(g["tpl"]) + 2 * float(g.get("Rch") or 0) * float(g.get("tch") or 0)) / t


def cargas(FSD: float, g: dict, gama_f: float, gama_c: float = GAMA_C) -> dict:
    """P.2.6 com o mínimo lateral de 16.9.3.1: Fd, Fdl (N), Me (N·mm), tan ν efetivo e δ (P.2.9.1)."""
    nu = math.radians(float(g.get("nu") or 0.0))
    k = FSD * gama_c * gama_f
    Fd = k * math.cos(nu)
    Fdl = k * max(math.sin(nu), LATERAL_MIN)
    h = float(g.get("h") or 0.0)
    tan = Fdl / Fd if Fd else 0.0
    delta = 4 * tan * h / espessura_total(g) + 1
    return {"Fd": Fd, "Fdl": Fdl, "Me": Fdl * h, "tan": tan, "delta": delta, "gama_c": gama_c, "gama_f": gama_f}


def limite(g: dict) -> float:
    """σy/γm (MPa)."""
    return float(g["fy"]) / GAMA_M


def mancal(Fd: float, g: dict, delta: float) -> dict:
    """P.2.7: tensão de referência exigida (MPa) e UF = exigida/(σy/γm)."""
    t, DH, Dp = espessura_total(g), float(g["DH"]), float(g["Dpin"])
    beta = float(g.get("beta") or 1.0) * max(1.0, delta - 0.3)
    if Dp / DH < 0.96:
        req, eq = 0.18 * math.sqrt(Fd * (1 / Dp - 1 / DH) * E_ACO * beta / t), "P.2.7.2"
    else:
        req, eq = 0.036 * math.sqrt(Fd * E_ACO * beta / (DH * t)), "P.2.7.3"
    return {"exigida": req, "limite": limite(g), "uf": req / limite(g), "eq": eq, "beta": beta}


def arrancamento(Fd: float, g: dict) -> dict:
    """P.2.8: 1,7·Fd/((2·Rpad − DH)·t) ≤ σy/γm."""
    t, DH, R = espessura_total(g), float(g["DH"]), rpad(g)
    larg = 2 * R - DH
    req = math.inf if larg <= 0 else 1.7 * Fd / (larg * t)
    return {"exigida": req, "limite": limite(g), "uf": req / limite(g), "eq": "P.2.8.1", "Rpad": R}


def solda_reforco(Fd: float, g: dict, delta: float) -> dict | None:
    """P.2.9.1 (None sem chapa de reforço): Fd·tch/(1,5·t·Dch·a)·δ ≤ σy/γm, a = perna/√2, Dch = 2·Rch."""
    tch, Rch, w = (float(g.get(k) or 0) for k in ("tch", "Rch", "wch"))
    if tch <= 0:
        return None
    a = w / math.sqrt(2)
    den = 1.5 * espessura_total(g) * 2 * Rch * a
    req = math.inf if den <= 0 else Fd * tch / den * delta
    return {"exigida": req, "limite": limite(g), "uf": req / limite(g), "eq": "P.2.9.1", "a": a}


def mn_retangular(Fy: float, d: float, t: float, Lb: float, Cb: float = 1.0) -> tuple[float, str]:
    """AISC 360-16 F11 (barra retangular, eixo forte; d = altura no plano da flexão, t = espessura)."""
    Mp = min(Fy * t * d * d / 4, 1.6 * Fy * t * d * d / 6)
    My = Fy * t * d * d / 6
    lam = Lb * d / t ** 2
    if lam <= 0.08 * E_ACO / Fy:
        return Mp, "F11.1"
    if lam <= 1.9 * E_ACO / Fy:
        return min(Cb * (1.52 - 0.274 * lam * Fy / E_ACO) * My, Mp), "F11.2(b)"
    return min(1.9 * E_ACO * Cb / lam * t * d * d / 6, Mp), "F11.2(c)"


def base(Fd: float, Fdl: float, ang_h: float, g: dict) -> dict:
    """Seção da chapa principal na base (Lb × tpl) com os esforços de projeto: H1-1 (P + Mx no plano + My fora do
    plano) e cortante J4.2(a) com a resultante V no plano e Fdl. ang_h = ângulo da linga com a horizontal (°)."""
    tpl, Lb, hb, h = float(g["tpl"]), float(g["Lb"]), float(g["hb"]), float(g.get("h") or 0.0)
    Fy = float(g["fy"])
    a = math.radians(ang_h)
    P, V = Fd * math.sin(a), Fd * math.cos(a)
    Mx, My = V * hb, Fdl * (h + hb)
    A = Lb * tpl
    Pc = PHI_T * Fy * A
    Mnx, eqx = mn_retangular(Fy, Lb, tpl, hb)
    Mcx = PHI_B * Mnx
    Mcy = PHI_B * min(Fy * Lb * tpl ** 2 / 4, 1.6 * Fy * Lb * tpl ** 2 / 6)     # F11.1, eixo fraco (sem FLT)
    pr = P / Pc
    mx, my = Mx / Mcx, My / Mcy
    h1, eq = (pr + 8 / 9 * (mx + my), "H1-1a") if pr >= 0.2 else (pr / 2 + mx + my, "H1-1b")
    Vr = math.hypot(V, Fdl)
    Vc = PHI_V * 0.6 * Fy * A
    return {"P": P, "V": V, "Vl": Fdl, "Mx": Mx, "My": My, "Pc": Pc, "Mcx": Mcx, "Mcy": Mcy, "eq_f": eqx,
            "h1": h1, "eq": eq, "Vr": Vr, "Vc": Vc, "uf_v": Vr / Vc, "uf": max(h1, Vr / Vc)}


def requisitos(g: dict) -> list[tuple[str, float]]:
    """(requisito, UF) de P.2.4.2 / 16.9.5 (UF > 1 = não atende)."""
    out = [("Raio externo ≥ Ø do furo (P.2.4.2)", float(g["DH"]) / float(g["Rpl"]))]
    b = float(g.get("manilha_b") or 0)
    if b > 0:
        out.append(("Espessura no furo ≥ 75 % da largura interna da manilha (P.2.4.2)",
                    0.75 * b / espessura_total(g)))
    if float(g.get("tch") or 0) > 0:
        out.append(("Reforço de um lado ≤ chapa principal (16.9.5.4)", float(g["tch"]) / float(g["tpl"])))
    return out


def folga_furo(g: dict) -> str:
    """16.9.5.2 (recomendação): furo 2 mm ou 3 % maior que o pino (o maior), até 6 mm — texto informativo."""
    DH, Dp = float(g["DH"]), float(g["Dpin"])
    rec = min(max(2.0, 0.03 * Dp), 6.0)
    return f"folga do furo {DH - Dp:.1f} mm (recomendado {rec:.1f} mm, 16.9.5.2)".replace(".", ",", 2)


def verificar(FSD: float, ang_h: float, g: dict, gama_f: float) -> dict:
    """Todas as contas de um olhal → {cargas, mancal, arrancamento, reforco, base, requisitos, uf}."""
    c = cargas(FSD, g, gama_f)
    r = {"cargas": c, "mancal": mancal(c["Fd"], g, c["delta"]), "arrancamento": arrancamento(c["Fd"], g),
         "reforco": solda_reforco(c["Fd"], g, c["delta"]), "base": base(c["Fd"], c["Fdl"], ang_h, g),
         "requisitos": requisitos(g), "folga": folga_furo(g)}
    ufs = [r["mancal"]["uf"], r["arrancamento"]["uf"], r["base"]["uf"]] + [u for _, u in r["requisitos"]]
    if r["reforco"]:
        ufs.append(r["reforco"]["uf"])
    r["uf"] = max(ufs)
    return r
