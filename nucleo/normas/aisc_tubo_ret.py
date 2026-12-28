"""AISC 360-16 (ASD/LRFD) para tubo retangular/quadrado (Shape "Box/Tube") como o Steel Frame Design do SAP2000 26.

Regras do SAP2000 medidas em 24/dez (instância própria, 25 barras de tubo de canto vivo; testes/bateria_sap_box.py),
onde ele se afasta do texto da norma ou do manual dele:
- larguras planas: b = B − 2·tw (mesa) e h = D − 2·tf (alma) — a distância livre entre paredes, sem o "− 3t" do
  HSS sem raio conhecido — na classificação, na área efetiva, na flexão, no cortante e na torção;
- espessura de projeto = a nominal (sem o 0,93 do ERW: o padrão dele não reduz a parede do Box/Tube);
- compressão (E3 + E7): só flambagem por flexão (seção fechada: sem torção/flexo-torção); área efetiva com
  λr = 1,49·√(E/Fy), c1 = 0,18 e c2 = (1 − √(1 − 4·c1))/(2·c1) em cada parede (os coeficientes do elemento
  enrijecido genérico, não os 1,40 / 0,20 / 1,38 da parede de HSS da Tab. E7.1);
- flexão (F7), nos dois eixos com as mesmas fórmulas: escoamento Mp = Fy·Z; mesa não compacta (λp = 1,12·√(E/Fy),
  λr = 1,49·√(E/Fy), não 1,40) Mp − (Mp − Fy·S)(3,57·λ·√(Fy/E) − 4,0); mesa esbelta Fy·Seff com
  be = 1,92·t·√(E/Fy)·(1 − 0,34/λ·√(E/Fy)) ≤ b (o 0,34 da edição 2005) e Seff na fibra comprimida da seção sem a
  parte não efetiva da mesa (linha neutra deslocada); alma (λp = 2,42·√(E/Fy)) não compacta OU esbelta
  Mp − (Mp − Fy·S)(0,305·λ·√(Fy/E) − 0,738); sem flambagem lateral com torção;
- cortante (G4): Vn = 0,6·Fy·(2·h·t)·Cv2, kv = 5 (G2-9 a G2-11), nos dois eixos;
- torção (H3.1): Tn = Fcr·C, C = 2(B − t)(D − t)t − 4,5(4 − π)t³, Fcr pela maior entre h/t e b/t (H3-3 a H3-5);
  com Tr > 0,2·Tc a razão é a H3-6 com os dois eixos: (Pr/Pc + Mr33/Mc33 + Mr22/Mc22) + (Vr2/Vc2 + Vr3/Vc3 + Tr/Tc)²;
  na 360-22 (SAP2000 26, erros-11) só o MAIOR dos dois cortantes: (… + máx(Vr2/Vc2; Vr3/Vc3) + Tr/Tc)²;
- interação H1-1a/b (sem H1.3; na tração o SAP2000 escreve "H1.2", mas sem FLT o Mc não muda).
"""
from __future__ import annotations

import math

LAMR_E7, C1 = 1.49, 0.18
C2 = (1 - math.sqrt(1 - 4 * C1)) / (2 * C1)


def paredes(sec) -> tuple[float, float, float, float]:
    """(D, B, tf, tw): altura (eixo 2), largura (eixo 3), espessura das mesas (paredes de largura B) e das almas."""
    tf = sec.tf or sec.tw
    return sec.d, sec.bf, tf, sec.tw or tf


def esbeltez(sec) -> tuple[float, float]:
    """(λ da mesa b/tf, λ da alma h/tw) com b = B − 2tw e h = D − 2tf."""
    D, B, tf, tw = paredes(sec)
    return (B - 2 * tw) / tf, (D - 2 * tf) / tw


def classe(sec, E, Fy) -> dict:
    """Classes da Tab. B4.1 como o SAP2000: compressão (λr 1,49) e flexão de mesa (1,12/1,49) e alma (2,42/5,70)."""
    s = math.sqrt(E / Fy)
    lf, lw = esbeltez(sec)

    def c(lam, lp, lr):
        return "compacta" if lam <= lp * s else ("não compacta" if lam <= lr * s else "esbelta")
    return {"lam_mesa": lf, "lam_alma": lw, "compressao": "esbelta" if max(lf, lw) > LAMR_E7 * s else "não esbelta",
            "mesa": c(lf, 1.12, 1.49), "alma": c(lw, 2.42, 5.70)}


def _fcr(Fy, Fe):
    return Fy * 0.658 ** (Fy / Fe) if Fy / Fe <= 2.25 else 0.877 * Fe


def area_efetiva(sec, E, Fy, Fcr) -> float:
    """E7.1: área efetiva com a largura efetiva de cada parede esbelta (as 2 mesas e as 2 almas)."""
    D, B, tf, tw = paredes(sec)
    lr = LAMR_E7 * math.sqrt(E / Fy)
    Ae = sec.A
    for b, t in ((B - 2 * tw, tf), (D - 2 * tf, tw)):
        lam = b / t
        if lam > lr * math.sqrt(Fy / Fcr):
            x = math.sqrt((C2 * lr / lam) ** 2 * Fy / Fcr)
            Ae -= 2 * (b - b * (1 - C1 * x) * x) * t
    return Ae


def compressao(sec, E, Fy, L) -> tuple[float, dict]:
    """Pn = Fcr·Ae (E3/E7), Lc = kx·L e ky·L (flambagem por flexão nos dois eixos)."""
    Fe = min(math.pi ** 2 * E / (sec.kx * L / sec.rx) ** 2, math.pi ** 2 * E / (sec.ky * L / sec.ry) ** 2)
    Fcr = _fcr(Fy, Fe)
    Ae = area_efetiva(sec, E, Fy, Fcr)
    return Fcr * Ae, {"Fe": Fe, "Fcr": Fcr, "Ae": Ae, "modo": "E7" if Ae < sec.A else "E3"}


def _s_efetivo(D, B, tf, tw, rem) -> float:
    """Módulo resistente na fibra comprimida da seção de canto vivo sem o trecho `rem` (largura) da mesa comprimida."""
    bi, di = B - 2 * tw, D - 2 * tf
    A = B * D - bi * di
    I = (B * D ** 3 - bi * di ** 3) / 12
    a, y = rem * tf, D / 2 - tf / 2
    yc = -a * y / (A - a)                            # linha neutra desce
    Ie = I + A * yc ** 2 - a * (y - yc) ** 2 - rem * tf ** 3 / 12
    return Ie / (D / 2 - yc)


def flexao(sec, E, Fy, eixo: int = 3, edicao: int = 16) -> tuple[float, dict]:
    """Mn (F7) em torno do eixo 3 (forte: mesas = paredes de largura B) ou 2 (fraco: papéis trocados).
    edicao=22 (AISC 360-22, como o SAP2000 26 — erros-11): mesa e alma não compactas pela interpolação linear
    Mp − (Mp − Fy·S)(λ − λp)/(λr − λp) (F7-2 e F7-6 da 360-22), com λr = 1,49 (mesa) e 5,70 (alma) √(E/Fy); a
    F7-2 da 360-16 (3,57·λ·√(Fy/E) − 4,0) dava Mn 4 % menor no tubo 150 × 3,5."""
    D, B, tf, tw = paredes(sec)
    if eixo == 2:
        D, B, tf, tw = B, D, tw, tf
        Z, S = sec.Zy, sec.Sy
    else:
        Z, S = sec.Zx, sec.Sx
    s = math.sqrt(E / Fy)
    Mp = Fy * Z
    b, h = B - 2 * tw, D - 2 * tf
    lf, lw = b / tf, h / tw
    if lf <= 1.12 * s:
        Mf, eqf = Mp, "F7-1"
    elif lf <= 1.49 * s and edicao >= 22:
        Mf, eqf = min(Mp, Mp - (Mp - Fy * S) * (lf - 1.12 * s) / ((1.49 - 1.12) * s)), "F7-2"
    elif lf <= 1.49 * s:
        Mf, eqf = min(Mp, Mp - (Mp - Fy * S) * (3.57 * lf / s - 4.0)), "F7-2"
    else:
        be = min(b, 1.92 * tf * s * (1 - 0.34 / lf * s))
        Mf, eqf = Fy * _s_efetivo(D, B, tf, tw, b - be), "F7-3"
    Mw, eqw = Mp, "F7-1"
    if lw > 2.42 * s and edicao >= 22:
        Mw, eqw = min(Mp, Mp - (Mp - Fy * S) * (lw - 2.42 * s) / ((5.70 - 2.42) * s)), "F7-6"
    elif lw > 2.42 * s:
        Mw, eqw = min(Mp, Mp - (Mp - Fy * S) * (0.305 * lw / s - 0.738)), "F7-5"
    Mn = min(Mp, Mf, Mw)
    eq = "F7-1" if Mn == Mp else (eqf if Mf <= Mw else eqw)
    return Mn, {"eq": eq, "Mp": Mp, "Mflb": Mf, "Mwlb": Mw, "lam_mesa": lf, "lam_alma": lw}


def _cv2(ht, E, Fy, kv=5.0):
    r = math.sqrt(kv * E / Fy)
    if ht <= 1.10 * r:
        return 1.0
    return 1.10 * r / ht if ht <= 1.37 * r else 1.51 * kv * E / (ht ** 2 * Fy)


def cortante(sec, E, Fy) -> tuple[float, float]:
    """(Vn2, Vn3) nominais, G4: 0,6·Fy·Aw·Cv2, Aw = 2·h·t da direção, kv = 5."""
    D, B, tf, tw = paredes(sec)
    h, b = D - 2 * tf, B - 2 * tw
    return (0.6 * Fy * 2 * h * tw * _cv2(h / tw, E, Fy), 0.6 * Fy * 2 * b * tf * _cv2(b / tf, E, Fy))


def torcao(sec, E, Fy) -> tuple[float, dict]:
    """Tn = Fcr·C (H3-1, H3-3 a H3-5)."""
    D, B, tf, tw = paredes(sec)
    t = min(tf, tw)
    C = 2 * (B - tw) * (D - tf) * t - 4.5 * (4 - math.pi) * t ** 3
    ht = max((D - 2 * tf) / tw, (B - 2 * tw) / tf)
    s = math.sqrt(E / Fy)
    if ht <= 2.45 * s:
        Fcr = 0.6 * Fy
    elif ht <= 3.07 * s:
        Fcr = 0.6 * Fy * 2.45 * s / ht
    else:
        Fcr = 0.458 * math.pi ** 2 * E / ht ** 2
    return Fcr * C, {"C": C, "Fcr": Fcr, "h_t": ht}


def capacidades(sec, E, Fy, L, fator, edicao: int = 16) -> dict:
    """Resistências de cálculo (× φ ou ÷ Ω pelo `fator`) e os detalhes de cada estado-limite."""
    Pnc, dc = compressao(sec, E, Fy, L)
    Mnx, dx = flexao(sec, E, Fy, 3, edicao)
    Mny, dy = flexao(sec, E, Fy, 2, edicao)
    Vn2, Vn3 = cortante(sec, E, Fy)
    Tn, dt = torcao(sec, E, Fy)
    from .aisc_fatores import pc_tracao
    return {"Pc_c": fator("c") * Pnc, "Pc_t": pc_tracao(sec, Fy, fator), "Mcx": fator("b") * Mnx,
            "Mcy": fator("b") * Mny, "Vc2": fator("v") * Vn2, "Vc3": fator("v") * Vn3, "Tc": _fator_vt(fator) * Tn,
            "Vmax": edicao >= 22,
            "compressao": dc, "flexao_x": dx, "flexao_y": dy, "torcao": dt}


def parcela_vt(v2: float, v3: float, t: float, vmax: bool = False):
    """Vr2/Vc2 + Vr3/Vc3 + Tr/Tc da H3-6; vmax (360-22, como o SAP2000 26): só o maior dos dois cortantes.
    Aceita números ou vetores (numpy)."""
    if vmax:
        import numpy as np
        return np.maximum(v2, v3) + t
    return v2 + v3 + t


def parcela_detalhe(d: dict) -> float:
    """Parcela da H3-6 com o detalhe da barra (0 sem as resistências no detalhe)."""
    v2, v3, t = (d.get(r, 0.0) / d[c] if d.get(c) else 0.0
                 for r, c in (("Vr2", "Vc2"), ("Vr3", "Vc3"), ("Tr", "Tc")))
    return float(parcela_vt(v2, v3, t, bool(d.get("Vmax"))))


def razao_estacao(p: dict, c: dict) -> tuple[float, str, float]:
    """(razão, equação, Pc usado) de uma estação {"P", "V2", "V3", "T", "M2", "M3"} com as capacidades c."""
    P = p["P"]
    Pr, Pc = (-P, c["Pc_c"]) if P < 0 else (P, c["Pc_t"])
    a, mx, my = Pr / Pc, abs(p["M3"]) / c["Mcx"], abs(p["M2"]) / c["Mcy"]
    T = abs(p.get("T", 0.0))
    if T > 0.2 * c["Tc"]:                            # H3.2: torção significativa
        v = parcela_vt(abs(p.get("V2", 0.0)) / c["Vc2"], abs(p.get("V3", 0.0)) / c["Vc3"], T / c["Tc"], c["Vmax"])
        return float(a + mx + my + v * v), "H3-6", Pc
    if a >= 0.2:
        return a + 8 / 9 * (mx + my), "H1-1a", Pc
    return a / 2 + mx + my, "H1-1b", Pc


def verificar(sec, E, nu, Fy, L, estacoes, fator, Resultado, edicao: int = 16, cb=None):
    """Maior razão entre as estações de todas as combinações (H1-1 ou H3-6), com os detalhes da barra. cb(pares,
    L) = Cb da F1-1 só para exibir (o Mn da F7 não depende dele), como o SAP2000 26 mostra (erros-22: era 1)."""
    c = capacidades(sec, E, Fy, L, fator, edicao)
    melhor = Resultado()
    for combo, pts in estacoes.items():
        Cb = cb([(p["x"], p["M3"]) for p in pts], L) if cb and pts else 1.0
        for p in pts:
            r, eq, Pc = razao_estacao(p, c)
            if r > melhor.razao:
                P = p["P"]
                melhor = Resultado(r, eq, p["x"], combo, {
                    "Pr": P, "Pc": Pc * (-1 if P < 0 else 1), "Mrx": abs(p["M3"]), "Mcx": c["Mcx"],
                    "Mry": abs(p["M2"]), "Mcy": c["Mcy"], "Tr": abs(p.get("T", 0.0)), "Tc": c["Tc"],
                    "Vr2": abs(p.get("V2", 0.0)), "Vc2": c["Vc2"], "Vr3": abs(p.get("V3", 0.0)), "Vc3": c["Vc3"],
                    "Vmax": c["Vmax"],
                    "Cb": Cb, "compressao": c["compressao"], "flexao_x": c["flexao_x"], "flexao_y": c["flexao_y"],
                    "torcao": c["torcao"], "classe": classe(sec, E, Fy)})
    return melhor


def _fator_vt(fator) -> float:
    """Ω/φ da torção (OmegaVT/PhiVT das preferências, erros-40); fator de antes do erros-40 sem "vt" usa o do corte."""
    try:
        return fator("vt")
    except KeyError:
        return fator("v")
