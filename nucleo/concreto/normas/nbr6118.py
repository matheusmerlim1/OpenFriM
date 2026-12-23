"""ABNT NBR 6118:2023 — projeto de estruturas de concreto (itens citados pelo número; textos nossos).

γc = 1,4 e γs = 1,15 (12.4.1); diagrama parábola-retângulo trocado pelo retangular (17.2.2): σ = αc·fcd até λ·x
(0,9·αc·fcd quando a largura diminui para a borda comprimida, caso do círculo), αc = 0,85 e λ = 0,8 até C50, εc2 = 2‰
e εcu = 3,5‰ até C50 (8.2.10.1; acima, as expressões da norma); alongamento máximo do aço 10‰ (17.2.2).
Cortante pelo modelo de cálculo I (17.4.2.2): VRd2 = 0,27·αv2·fcd·bw·d, αv2 = 1 − fck/250; Vc = 0,6·fctd·bw·d
(flexo-compressão a favor: Vc0; tração: Vc = 0); Vsw = (Asw/s)·0,9·d·fywd, fywd ≤ 435 MPa.
Momento mínimo de 1ª ordem (11.3.3.4.3): M1d,min = Nd·(15 mm + 0,03·h). Efeitos locais de 2ª ordem (15.8.3.3.2):
pilar-padrão com curvatura aproximada, 1/r = 0,005/[h·(ν + 0,5)] ≤ 0,005/h, M = M1d,A + Nd·le²/10·1/r, quando
λ > λ1 = 25 (αb = 1, e1 = 0: o menor λ1 de 15.8.2, a favor da segurança) ≥ 35; λ > 90 exige método mais refinado."""
from __future__ import annotations

import math

from .comum import aviso
from ..armadura import area, fmt
from ..materiais import GAMA_C, GAMA_S, fctk_inf, fctm

NOME = "NBR 6118:2023"
TITULO = "ABNT NBR 6118:2023 — Projeto de estruturas de concreto"
GAMA_F = 1.4
# Tabela 7.2: cobrimento nominal (mm) por classe de agressividade — laje / viga e pilar
COBRIMENTO = {"I": (20, 25), "II": (25, 30), "III": (35, 40), "IV": (45, 50)}
# Tabela 17.3: taxa mínima de armadura de flexão (%), seção retangular, CA-50
RHO_MIN = ((20, 0.150), (30, 0.150), (35, 0.164), (40, 0.179), (45, 0.194), (50, 0.208), (55, 0.211), (60, 0.219),
           (65, 0.226), (70, 0.233), (75, 0.239), (80, 0.245), (85, 0.251), (90, 0.256))
# 13.2.4.1: espessura mínima de laje maciça (mm)
LAJE_MIN = {"Cobertura (sem balanço)": 70, "Piso (sem balanço)": 80, "Balanço": 100,
            "Veículos ≤ 30 kN": 100, "Veículos > 30 kN": 120, "Laje lisa": 160, "Laje-cogumelo": 140}


def cobrimento(classe: str, elemento: str) -> float:
    return float(COBRIMENTO.get(classe, COBRIMENTO["II"])[0 if elemento == "laje" else 1])


def deformacoes(fck: float) -> tuple[float, float]:
    if fck <= 50:
        return 0.0035, 0.002
    return (2.6 + 35 * ((90 - fck) / 100) ** 4) / 1e3, (2.0 + 0.085 * (fck - 50) ** 0.53) / 1e3


def bloco(fck: float) -> tuple[float, float]:
    """(αc, λ) do diagrama retangular."""
    if fck <= 50:
        return 0.85, 0.8
    return 0.85 * (1 - (fck - 50) / 200), 0.8 - (fck - 50) / 400


def parametros(fck: float, fyk: float, forma: str = "Rectangular", espiral: bool = False) -> dict:
    ac, lam = bloco(fck)
    ecu, ec2 = deformacoes(fck)
    fcd = fck / GAMA_C
    return {"fc_bloco": (0.9 if forma == "Circle" else 1.0) * ac * fcd, "lam": lam, "ecu": ecu, "ec2": ec2,
            "esu": 0.010, "Es": 210000.0, "fy": fyk / GAMA_S, "phi": lambda _e: 1.0, "Ncap": None,
            "fcd": fcd, "fyd": fyk / GAMA_S}


def rho_min(fck: float) -> float:
    xs, ys = zip(*RHO_MIN)
    import numpy as np
    return float(np.interp(fck, xs, ys)) / 100


CORTANTE_N_SINAL = True        # cortante() usa N só pelo sinal (concreto.cortante_lote agrupa por ele)


def cortante(fck, fywk, bw, d, asw_s, N=0.0) -> dict:
    fcd = fck / GAMA_C
    av2 = 1 - fck / 250
    vrd2 = 0.27 * av2 * fcd * bw * d
    vc = 0.6 * fctk_inf(fck) / GAMA_C * bw * d if N >= 0 else 0.0
    vsw = asw_s * 0.9 * d * min(fywk / GAMA_S, 435.0)
    return {"VRd_max": vrd2, "VRd": vc + vsw, "Vc": vc, "Vs": vsw, "eq_max": "17.4.2.2 VRd2",
            "eq": "17.4.2.2 VRd3 = Vc + Vsw"}


def momento_minimo(N: float, h: float) -> float:
    return abs(N) * (15.0 + 0.03 * h) if N > 0 else 0.0


def curvatura(N, Ac, fcd, h) -> float:
    nu = N / (Ac * fcd) if Ac * fcd else 0.0
    return min(0.005 / (h * (nu + 0.5)), 0.005 / h)


def segunda_ordem(N, M1, le, h, Ac, fck) -> tuple[float, float, str]:
    """(M total, λ, nota) pelo pilar-padrão com curvatura aproximada (15.8.3.3.2)."""
    if N <= 0 or h <= 0 or le <= 0:
        return abs(M1), 0.0, ""
    lam = le * math.sqrt(12) / h
    if lam <= 35.0:
        return abs(M1), lam, ""
    r = curvatura(N, Ac, fck / GAMA_C, h)
    M2 = N * le * le / 10 * r
    nota = f"λ = {fmt(round(lam, 1))} > 35: 2ª ordem local pelo pilar-padrão (15.8.3.3.2)"
    if lam > 90:
        nota += "; λ > 90 pede método geral (15.8.3.3.1) — resultado só indicativo"
    return abs(M1) + M2, lam, nota


def detalhar_pilar(ctx: dict) -> list:
    b, h, forma, bs = ctx["b"], ctx["h"], ctx["forma"], ctx["barras"]
    Ac, As = ctx["Ac"], ctx["As"]
    e = ctx["conc"].get("estribo") or {}
    out = []
    bmin = min(b, h) if forma != "Circle" else h
    if bmin < 140:
        out.append(aviso("erro", "13.2.3", f"menor dimensão {fmt(bmin)} mm < 140 mm: não é permitido"))
    elif bmin < 190:
        out.append(aviso("aviso", "13.2.3", f"menor dimensão {fmt(bmin)} mm < 190 mm: esforços majorados por "
                                            f"γn = {1.95 - 0.05 * bmin / 10:.2f} (Tabela 13.1); área ≥ 360 cm²"))
    rho = As / Ac if Ac else 0.0
    if rho < 0.004:
        out.append(aviso("erro", "17.3.5.3.1", f"ρ = {rho * 100:.2f} % < 0,40 % (armadura mínima de pilar)"))
    elif rho > 0.08:
        out.append(aviso("erro", "17.3.5.3.2", f"ρ = {rho * 100:.2f} % > 8 % (máximo, já com as emendas)"))
    elif rho > 0.04:
        out.append(aviso("aviso", "17.3.5.3.2", f"ρ = {rho * 100:.2f} % > 4 %: só vale fora das emendas por "
                                                "traspasse (com elas, máximo 8 %)"))
    dl = [d for *_, d in bs]
    if dl and min(dl) < 10:
        out.append(aviso("erro", "18.4.2.1", f"barra longitudinal Ø{fmt(min(dl))} < Ø10 mm"))
    if dl and max(dl) > bmin / 8:
        out.append(aviso("erro", "18.4.2.1", f"Ø{fmt(max(dl))} > b/8 = {fmt(round(bmin / 8, 1))} mm"))
    if len(bs) < (6 if forma == "Circle" else 4):
        out.append(aviso("erro", "18.4.2.2", "mínimo de uma barra por canto (4 na seção retangular, 6 na circular)"))
    out += _espacamentos(ctx, 1.2, "18.4.2.2", maximo=min(400.0, 2 * bmin))
    et, s = float(e.get("d", 0)), float(e.get("s", 0))
    if dl and et < max(5.0, max(dl) / 4):
        out.append(aviso("erro", "18.4.3", f"estribo Ø{fmt(et)} < máx(5 mm; Ø/4 = {fmt(max(dl) / 4)} mm)"))
    smax = min(200.0, bmin, 12 * min(dl)) if dl else 200.0
    for nome, sv in (("s", s), ("nas pontas", float(e.get("s_ext") or 0))):
        if sv and sv > smax + 1e-9:
            out.append(aviso("erro", "18.4.3", f"espaçamento dos estribos {nome} = {fmt(sv)} mm > "
                                               f"{fmt(round(smax, 1))} mm (mín. de 200 mm, b e 12·Ø)"))
    return out


def _espacamentos(ctx, fator_ag, item, maximo=None) -> list:
    """Espaço livre entre barras (18.3.2.2 / 18.4.2.2) e se cabem dentro do estribo."""
    from ..detalhamento import folgas
    return folgas(ctx, lambda d: max(20.0, d, fator_ag * ctx["agregado"]),
                  lambda d: max(20.0, d, 0.5 * ctx["agregado"]), item, maximo)


def detalhar_viga(ctx: dict) -> list:
    b, h, fck = ctx["b"], ctx["h"], ctx["fck"]
    out = []
    if b < 120:
        out.append(aviso("aviso" if b >= 100 else "erro", "13.2.2", f"bw = {fmt(b)} mm < 120 mm"))
    rmin = rho_min(fck)
    for face, As in (("inferior", ctx["As_inf"]), ("superior", ctx["As_sup"])):
        if As and As < rmin * b * h:
            out.append(aviso("aviso", "17.3.5.2.1", f"As {face} = {As:.0f} mm² < ρmin·Ac = {rmin * b * h:.0f} mm² "
                                                    f"(ρmin = {rmin * 100:.3f} %)"))
    if ctx["As_inf"] + ctx["As_sup"] > 0.04 * b * h:
        out.append(aviso("erro", "17.3.5.2.4", "As + As' > 4 % de Ac"))
    e = ctx["conc"].get("estribo") or {}
    et, s, ramos = float(e.get("d", 0)), float(e.get("s", 0)), int(e.get("ramos2", 2))
    rsw = ramos * area(et) / (s * b) if s and b else 0.0
    rsw_min = 0.2 * fctm(fck) / ctx["fywk"]
    if rsw < rsw_min:
        out.append(aviso("aviso", "17.4.1.1.1", f"ρsw = {rsw * 100:.3f} % < {rsw_min * 100:.3f} % (estribo mínimo)"))
    if et < 5 or et > b / 10:
        out.append(aviso("erro", "18.3.3.2", f"estribo Ø{fmt(et)} fora de 5 mm a bw/10 = {fmt(b / 10)} mm"))
    smax = min(0.6 * ctx["d"], 300.0)
    if s > smax + 1e-9:
        out.append(aviso("aviso", "18.3.3.2", f"s = {fmt(s)} mm > {fmt(round(smax))} mm (0,6·d ≤ 300 mm; vale "
                                              "se VSd ≤ 0,67·VRd2 — acima, 0,3·d ≤ 200 mm)"))
    return out + _espacamentos(ctx, 1.2, "18.3.2.2")


def laje_mrd(as_mm: float, d: float, fck: float, fyk: float) -> float:
    ac, lam = bloco(fck)
    fcd, fyd = fck / GAMA_C, fyk / GAMA_S
    x = as_mm * fyd / (ac * fcd * lam) if fcd else 0.0
    return max(as_mm * fyd * (d - lam * x / 2), 0.0)


def detalhar_laje(ctx: dict) -> list:
    h, fck, uso = ctx["h"], ctx["fck"], ctx.get("uso") or "Piso (sem balanço)"
    out = []
    hmin = LAJE_MIN.get(uso, 80)
    if h < hmin:
        out.append(aviso("erro", "13.2.4.1", f"h = {fmt(h)} mm < {hmin} mm ({uso})"))
    rmin = rho_min(fck)
    for nome, (d, s), face in ctx["camadas"]:
        if not d or not s:
            continue
        rho = area(d) / s / h
        lim = (0.67 if face == "inf" else 1.0) * rmin
        if rho < lim:
            out.append(aviso("aviso", "19.3.3.2", f"{nome}: ρs = {rho * 100:.3f} % < {lim * 100:.3f} %"))
        if s > min(2 * h, 200.0) + 1e-9:
            out.append(aviso("aviso", "20.1", f"{nome}: s = {fmt(s)} mm > mín(2h; 200 mm)"))
    return out
