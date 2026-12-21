"""Lingas e manilhas do içamento pelos requisitos mínimos da DNV-ST-N001 (ed. set/2018, emenda jan/2020) 16.4 e 16.5.

Linga (16.4): FSD ≤ MBL/γsf (16.4.2.1), FSD = força dinâmica da linga (16.3.4.1: contingência, DAF e SKL);
γsf = máx(γh·γc·γr·γw·γm; 2,3·γr·γw) (16.4.3.1), γh = 1,30 (16.4.4.1), γc = 1,30 (16.4.5.1), γr = máx(γs; γb)
(16.4.6.1), γs da Tab. 16-3 (dado da terminação), γb = 1/(1 − 0,5/√(D/d)) (16.4.8.1 — a fórmula reproduz a Tab. 16-4:
D/d = 1 → 2,00; 4 → 1,33), D/d < 1 não é permitido (16.4.8.5); γw = 1,0 (16.4.10.1) e γm = 1,5 (16.4.9.1) por padrão.
Manilha (16.5): carga estática (fatores de 16.3.4.1 sem o DAF) < WLL (16.5.2.5); carga dinâmica (com DAF) ≤ menor de
WLL·DAF e MBL/3 (16.5.2.6 a/b; o item c — carga de prova — fica a cargo do certificado).
Ângulo da linga com a horizontal ≥ 45° (16.3.4.2). Unidades N e mm; WLL em t (× g)."""
from __future__ import annotations

import math

G = 9.80665
GAMA_H = 1.30
GAMA_C = 1.30


def gama_b(D: float, d: float) -> float:
    """16.4.8.1: fator de dobra da linga de cabo de aço (inf se D < d — não permitido, 16.4.8.5)."""
    if d <= 0:
        return 1.0
    r = D / d
    return math.inf if r < 1.0 else 1 / (1 - 0.5 / math.sqrt(r))


def gama_sf(g: dict) -> dict:
    """γsf da linga (16.4.3.1) com os dados do olhal/linga g."""
    d = float(g.get("linga_d") or 0)
    D = float(g.get("linga_D") or 0) or float(g.get("Dpin") or 0)
    gb = gama_b(D, d)
    gs = float(g.get("gama_s") or 1.0)
    gr = max(gs, gb)
    gw, gm = float(g.get("gama_w") or 1.0), float(g.get("gama_m") or 1.5)
    return {"gama_b": gb, "gama_s": gs, "gama_r": gr, "gama_w": gw, "gama_m": gm,
            "gama_sf": max(GAMA_H * GAMA_C * gr * gw * gm, 2.3 * gr * gw)}


def verificar(F: float, daf: float, skl: float, angulo: float, g: dict) -> dict:
    """Uma linga + manilha. F = força estática da linga (N, com contingência). → UFs (None = dado não informado)."""
    FSD = F * daf * skl
    s = gama_sf(g)
    mbl = float(g.get("linga_mbl") or 0) * 1e3
    uf_l = FSD * s["gama_sf"] / mbl if mbl > 0 else None
    wll = float(g.get("manilha_wll") or 0) * G * 1e3
    mbl_m = float(g.get("manilha_mbl") or 0) * 1e3
    lim_din = min(wll * daf, mbl_m / 3) if mbl_m > 0 else wll * daf
    uf_est = F * skl / wll if wll > 0 else None
    uf_din = FSD / lim_din if wll > 0 else None
    return {"F": F, "FSD": FSD, **s, "mbl": mbl, "mbl_req": FSD * s["gama_sf"], "uf_linga": uf_l,
            "wll": wll, "uf_manilha_est": uf_est, "uf_manilha_din": uf_din, "lim_din": lim_din,
            "mbl_manilha": mbl_m, "angulo_ok": angulo >= 45.0}
