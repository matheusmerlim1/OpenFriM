"""Fatores de resistência do AISC 360 (Ω no ASD, φ no LRFD) e resistência à tração (D2), como o SAP2000 26.

Os Ω/φ diferentes dos padrão nas preferências do Steel Frame Design (sobrescritas.fatores_preferencias) entram pelo
argumento fatores de _fator; a ruptura da área líquida (D2-2) só vale com a AreaRatio sobrescrita (Secao.fu_an).
"""
from __future__ import annotations

# "tr": ruptura da tração (D2-2) — o SAP2000 26 divide o Pnt SOBRESCRITO por 2,00 (erros-29/30, medido); "vt": torção
OMEGA = {"t": 1.67, "c": 1.67, "b": 1.67, "v": 1.67, "v_laminado_I": 1.50, "tr": 2.00, "vt": 1.67}
PHI = {"t": 0.90, "c": 0.90, "b": 0.90, "v": 0.90, "v_laminado_I": 1.00, "tr": 0.75, "vt": 0.90}


def pc_tracao(sec, Fy: float, fator) -> float:
    """Resistência de projeto à tração: escoamento D2-1 e, com a área líquida sobrescrita, ruptura D2-2 (Ae = An)."""
    Pt = fator("t") * Fy * sec.A
    return min(Pt, fator("tr") * sec.fu_an * sec.A) if getattr(sec, "fu_an", 0.0) else Pt


def _fator(metodo: str, gama_m: float | None, fatores: tuple = ()):
    """Multiplicador da resistência nominal por estado-limite: 1/γm (DNV), 1/Ω (ASD) ou φ (LRFD); fatores = Ω/φ
    das preferências do SAP2000 diferentes dos padrão (sobrescritas.fatores_preferencias, erros-40)."""
    if gama_m:
        return lambda k: 1 / gama_m
    tab = dict(OMEGA if metodo == "ASD" else PHI, **dict(dict(fatores).get(metodo, ())))
    return (lambda k: 1 / tab[k]) if metodo == "ASD" else (lambda k: tab[k])
