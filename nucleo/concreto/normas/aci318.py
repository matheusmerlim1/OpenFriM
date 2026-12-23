"""ACI 318-19 — Building Code Requirements for Structural Concrete (SI; items cited by number, wording ours).

Strength reduction φ (21.2.2): compression-controlled 0,65 (ties) / 0,75 (spiral) when εt ≤ εty, 0,90 when
εt ≥ εty + 0,003, linear between. Equivalent stress block (22.2.2): 0,85·f'c over a = β1·c, β1 = 0,85 up to 28 MPa,
−0,05 per 7 MPa, ≥ 0,65; εcu = 0,003. Max axial (22.4.2.1): φPn,max = 0,80·φPo (ties) / 0,85·φPo (spiral).
Shear (22.5): Vc = 0,17·λ·√f'c·bw·d (Av ≥ Av,min), Vs = Av·fyt·d/s (fyt ≤ 420 MPa), Vs ≤ 0,66·√f'c·bw·d, φ = 0,75.
f'c = fck of the model material (specified compressive strength). Slenderness (6.2.5): kl/r > 22 → moment
magnification not computed here (warning). Es = 200 GPa (20.2.2.2)."""
from __future__ import annotations

import math

from .comum import aviso
from ..armadura import area, fmt

NOME = "ACI 318-19"
TITULO = "ACI 318-19 — Building Code Requirements for Structural Concrete"
GAMA_F = 1.4                       # combinação de serviço sem majoração: 1,4·D (5.3.1a), a favor da segurança


def cobrimento(classe: str, elemento: str) -> float:
    """20.5.1.3.1 (não exposto ao tempo): lajes 20 mm; vigas e pilares 40 mm."""
    return 20.0 if elemento == "laje" else 40.0


def beta1(fc: float) -> float:
    return min(0.85, max(0.65, 0.85 - 0.05 * (fc - 28) / 7))


def parametros(fck: float, fyk: float, forma: str = "Rectangular", espiral: bool = False) -> dict:
    ety = fyk / 200000.0
    pc = 0.75 if espiral else 0.65

    def phi(et):
        if et <= ety:
            return pc
        if et >= ety + 0.003:
            return 0.90
        return pc + (0.90 - pc) * (et - ety) / 0.003
    return {"fc_bloco": 0.85 * fck, "lam": beta1(fck), "ecu": 0.003, "ec2": 0.003 * 0.999, "esu": 0.010,
            "Es": 200000.0, "fy": fyk, "phi": phi, "Ncap": lambda nmax, _p: (0.85 if espiral else 0.80) * nmax,
            "fcd": fck, "fyd": fyk}


CORTANTE_N_SINAL = True        # cortante() usa N só pelo sinal (concreto.cortante_lote agrupa por ele)


def cortante(fck, fywk, bw, d, asw_s, N=0.0) -> dict:
    r = math.sqrt(fck)
    vc = 0.17 * r * bw * d if N >= 0 else 0.0
    vs = asw_s * min(fywk, 420.0) * d
    vs_max = 0.66 * r * bw * d
    return {"VRd_max": 0.75 * (vc + vs_max), "VRd": 0.75 * (vc + min(vs, vs_max)), "Vc": 0.75 * vc,
            "Vs": 0.75 * min(vs, vs_max), "eq_max": "22.5.1.2", "eq": "22.5.1.1 φ(Vc + Vs)"}


def momento_minimo(N: float, h: float) -> float:
    return 0.0


def segunda_ordem(N, M1, le, h, Ac, fck):
    lam = le * math.sqrt(12) / h if h else 0.0           # k = 1; r = 0,3·h (6.2.5.2) ≈ h/√12
    nota = f"kl/r = {lam:.0f} > 22: amplificação de momentos (6.6.4) não calculada" if lam > 22 else ""
    return abs(M1), lam, nota


def detalhar_pilar(ctx: dict) -> list:
    b, h, forma, bs, Ac, As = ctx["b"], ctx["h"], ctx["forma"], ctx["barras"], ctx["Ac"], ctx["As"]
    e = ctx["conc"].get("estribo") or {}
    out = []
    rho = As / Ac if Ac else 0.0
    if not 0.01 <= rho <= 0.08:
        out.append(aviso("erro", "10.6.1.1", f"ρ = {rho * 100:.2f} % fora de 1 % a 8 %"))
    if len(bs) < (6 if forma == "Circle" else 4):
        out.append(aviso("erro", "10.7.3.1", "mínimo de 4 barras (estribos retangulares) ou 6 (circulares)"))
    out += _folgas(ctx, lambda d: max(40.0, 1.5 * d, 4 / 3 * ctx["agregado"]), "25.2.3")
    dl = [d for *_, d in bs]
    et, s = float(e.get("d", 0)), float(e.get("s", 0))
    if dl and et < (10.0 if max(dl) <= 32 else 13.0):
        out.append(aviso("erro", "25.7.2.2", f"estribo Ø{fmt(et)} < {10 if max(dl) <= 32 else 13} mm"))
    bmin = min(b, h) if forma != "Circle" else h
    smax = min(16 * min(dl), 48 * et, bmin) if dl else bmin
    if s > smax + 1e-9:
        out.append(aviso("erro", "25.7.2.1", f"s = {fmt(s)} mm > {fmt(round(smax, 1))} mm (16db, 48dtie, menor lado)"))
    return out


def _folgas(ctx, horiz, item):
    from ..detalhamento import folgas
    return folgas(ctx, horiz, lambda d: max(25.0, d), item, None)


def detalhar_viga(ctx: dict) -> list:
    b, fck, fyk, d = ctx["b"], ctx["fck"], ctx["fyk"], ctx["d"]
    out = []
    amin = max(0.25 * math.sqrt(fck) / fyk, 1.4 / fyk) * b * d
    if ctx["As_inf"] < amin:
        out.append(aviso("aviso", "9.6.1.2", f"As inferior = {ctx['As_inf']:.0f} mm² < As,min = {amin:.0f} mm²"))
    e = ctx["conc"].get("estribo") or {}
    s = float(e.get("s", 0))
    if s > min(d / 2, 600.0) + 1e-9:
        out.append(aviso("aviso", "9.7.6.2.2", f"s = {fmt(s)} mm > mín(d/2; 600 mm)"))
    av = int(e.get("ramos2", 2)) * area(float(e.get("d", 0)))
    avmin = max(0.062 * math.sqrt(fck), 0.35) * b * s / min(ctx["fywk"], 420.0) if s else 0.0
    if av < avmin:
        out.append(aviso("aviso", "9.6.3.4", f"Av = {av:.0f} mm² < Av,min = {avmin:.0f} mm²"))
    return out + _folgas(ctx, lambda dd: max(25.0, dd, 4 / 3 * ctx["agregado"]), "25.2.1")


def laje_mrd(as_mm: float, d: float, fck: float, fyk: float) -> float:
    a = as_mm * fyk / (0.85 * fck)
    return max(0.9 * as_mm * fyk * (d - a / 2), 0.0)


def detalhar_laje(ctx: dict) -> list:
    h = ctx["h"]
    out = []
    for nome, (d, s), face in ctx["camadas"]:
        if not d or not s:
            continue
        if area(d) / s < 0.0018 * h and face == "inf":
            out.append(aviso("aviso", "7.6.1.1", f"{nome}: As < 0,0018·Ag"))
        if s > min(2 * h, 450.0) + 1e-9:
            out.append(aviso("aviso", "7.7.2.3", f"{nome}: s = {fmt(s)} mm > mín(2h; 450 mm)"))
    return out
