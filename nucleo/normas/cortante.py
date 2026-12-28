"""Cisalhamento pela AISC 360-16 Cap. G, como o Steel Frame Design do SAP2000 (20/dez).

O SAP2000 dá como razão da barra o maior entre a flexo-compressão (H1-1) e o cisalhamento em cada eixo (tabela
"STEEL DESIGN 3 - SHEAR DETAILS": VMajorRatio = V2/Vc2, VMinorRatio = V3/Vc3). Sem isto o programa ficava abaixo do
SAP2000 em pedaços curtos que transmitem força cortante (galpão: pedaço de 7 mm do banzo de U 3" × 1/8" entre nós K,
V3 = 13,86 kN, Vc = 21,73 kN → 0,638 no SAP2000 contra 0,129 só de PMM).

Resistências nominais (Vn) por eixo local:
- I e U, eixo 2 (alma, G2.1): Vn = 0,6 Fy Aw Cv1, Aw = d·tw, kv = 5,34; I laminado com h/tw ≤ 2,24 √(E/Fy):
  Cv1 = 1 e φ = 1,00 / Ω = 1,50 (G2.1(a)); demais φ = 0,90 / Ω = 1,67. Erros-38: I fora da biblioteca do SAP2000
  (soldado, FromFile = No) também vai pelo G2.1(b), Ω = 1,67 (medido: W200X35.9 do catálogo, Vc 111,5 kN).
- I e U, eixo 3 (mesas, G6): Vn = 0,6 Fy (2 bf tf) Cv2, kv = 1,2, b/t = bf/tf (U) ou bf/(2 tf) (I).
- Tubo retangular (G4): Vn = 0,6 Fy (2 h t) Cv2, kv = 5, h = D − 2t (eixo 2) ou B − 2t (eixo 3), como o SAP2000.
- Tubo (G5): Vn = Fcr·A/2, Fcr = máx(1,60E/(√(Lv/D)(D/t)^1,25); 0,78E/(D/t)^1,5) ≤ 0,6 Fy, Lv = comprimento da barra.
Conferido no SAP2000 26: U 3" × 1/8" → Vc = 21 730,7 N nos dois eixos (ASD).
"""
from __future__ import annotations

import math


def _cv(h_t: float, kv: float, E: float, Fy: float) -> float:
    """Cv1 (G2-3/G2-4) = Cv2 (G2-9/G2-10) no trecho sem flambagem; acima, a redução elástica/inelástica."""
    lim = 1.10 * math.sqrt(kv * E / Fy)
    if h_t <= lim:
        return 1.0
    if h_t <= 1.37 * math.sqrt(kv * E / Fy):
        return lim / h_t
    return 1.51 * kv * E / (h_t ** 2 * Fy)


def resistencias(sec, E: float, Fy: float, L: float, fator) -> tuple | None:
    """(Vc2, Vc3, eq2, eq3) de projeto (já com φ ou 1/Ω pelo `fator`), ou None se a forma não é verificada aqui."""
    if sec.forma in ("I/Wide Flange", "Channel"):
        h = sec.d - 2 * sec.tf
        hw = h / sec.tw if sec.tw else math.inf
        if sec.forma == "I/Wide Flange" and hw <= 2.24 * math.sqrt(E / Fy) and not sec.soldado:
            V2, eq2 = fator("v_laminado_I") * 0.6 * Fy * sec.d * sec.tw, "G2-1 (G2.1a)"
        else:
            V2, eq2 = fator("v") * 0.6 * Fy * sec.d * sec.tw * _cv(hw, 5.34, E, Fy), "G2-1"
        bt = sec.bf / sec.tf if sec.forma == "Channel" else sec.bf / (2 * sec.tf)
        V3 = fator("v") * 0.6 * Fy * 2 * sec.bf * sec.tf * _cv(bt, 1.2, E, Fy)
        return V2, V3, eq2, "G6-1"
    if sec.forma == "Box/Tube":                      # G4 (nucleo.normas.aisc_tubo_ret): h = D − 2t, kv = 5
        from .aisc_tubo_ret import cortante as vn_box
        Vn2, Vn3 = vn_box(sec, E, Fy)
        return fator("v") * Vn2, fator("v") * Vn3, "G4-1", "G4-1"
    if sec.forma == "Pipe":
        D, t = sec.d, sec.tw
        if not (D and t):
            return None
        Dt = D / t
        Fcr = max(1.60 * E / (math.sqrt(max(L, 1e-9) / D) * Dt ** 1.25), 0.78 * E / Dt ** 1.5)
        V = fator("v") * min(Fcr, 0.6 * Fy) * sec.A / 2
        return V, V, "G5-1", "G5-1"
    return None


def razao(Vc: tuple, V2: float, V3: float) -> tuple[float, str, dict]:
    """Maior razão de cortante (V2/Vc2 ou V3/Vc3), a equação e os números."""
    Vc2, Vc3, eq2, eq3 = Vc
    r2, r3 = abs(V2) / Vc2 if Vc2 else 0.0, abs(V3) / Vc3 if Vc3 else 0.0
    det = {"V2": abs(V2), "Vc2": Vc2, "V3": abs(V3), "Vc3": Vc3, "razao2": r2, "razao3": r3}
    return (r2, f"{eq2} cortante eixo 2", det) if r2 >= r3 else (r3, f"{eq3} cortante eixo 3", det)
