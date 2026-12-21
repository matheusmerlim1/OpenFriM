"""Soldas do olhal (içamento): resistência pela AISC 360-16 J2 e dimensões pela AWS D1.1:2020.

- filete (J2.4, Tab. J2.5): φRn = 0,75·0,60·FEXX·Awe, Awe = garganta (perna/√2) × comprimento; sem o aumento
  direcional kds (J2.4(a) permite desprezá-lo — a favor da segurança);
- penetração total (Tab. J2.5): a resistência da junta é a do metal-base → UF = UF da base da chapa (H1-1 / J4.2);
- dimensão mínima do filete pela espessura da parte mais fina (AWS D1.1:2020 Tab. 7.7: até 6 mm → 3; 6 a 12 → 5;
  12 a 20 → 6; acima de 20 → 8 mm) e máxima ao longo de borda (AISC J2.2b: chapa < 6 mm → a espessura; ≥ 6 mm →
  espessura − 2 mm).

Solda da base (filete dos dois lados ao longo do comprimento Lb da chapa, extremidades desprezadas): propriedades de
linha Aw = 2·Lb, Sx = Lb²/3 (flexão no plano), Sy = Lb·tpl (flexão fora do plano, braço = espessura da chapa);
força por mm f = √((P/Aw + Mx/Sx + My/Sy)² + (V² + Fdl²)/Aw²). Solda das chapas de reforço: força de uma chapa
1,2·Fd·(tch/t)·δ (mesmas premissas de DNV-ST-N001 P.2.9.2: 1,2 = distribuição desigual) no perímetro π·Dch."""
from __future__ import annotations

import math

PHI_W = 0.75


def filete_minimo(t_fina: float) -> float:
    """AWS D1.1:2020 Tab. 7.7 (processo de baixo hidrogênio: parte mais fina), mm; não precisa passar da espessura."""
    m = 3.0 if t_fina <= 6 else 5.0 if t_fina <= 12 else 6.0 if t_fina <= 20 else 8.0
    return min(m, t_fina)


def filete_maximo_borda(t: float) -> float:
    """AISC 360-16 J2.2b: filete ao longo da borda de chapa."""
    return t if t < 6 else t - 2.0


def resistencia_filete(perna: float, fexx: float) -> float:
    """φ·Fnw·garganta (N/mm de solda)."""
    return PHI_W * 0.60 * fexx * perna / math.sqrt(2)


def solda_base(b: dict, g: dict) -> dict:
    """b = olhal.base(...) (esforços na base); g = geometria. → {tipo, f, cap, uf, eq, min, perna}."""
    tpl, Lb = float(g["tpl"]), float(g["Lb"])
    t_ap = float(g.get("t_apoio") or 0) or tpl
    if str(g.get("solda_base", "penetracao")).startswith("pen"):
        return {"tipo": "penetração total", "uf": b["uf"], "eq": "Tab. J2.5 (metal-base)", "f": None, "cap": None,
                "perna": None, "min": None, "uf_min": 0.0}
    w = float(g.get("wb") or 0)
    Aw, Sx, Sy = 2 * Lb, Lb * Lb / 3, Lb * tpl
    fn = b["P"] / Aw + b["Mx"] / Sx + b["My"] / Sy
    fv = math.hypot(b["V"], b["Vl"]) / Aw
    f = math.hypot(fn, fv)
    cap = resistencia_filete(w, float(g["fexx"]))
    wmin = filete_minimo(min(tpl, t_ap))
    return {"tipo": "filete", "f": f, "cap": cap, "uf": f / cap if cap else math.inf, "eq": "J2.4", "perna": w,
            "min": wmin, "uf_min": wmin / w if w else math.inf}


def solda_reforco(Fd: float, delta: float, g: dict) -> dict | None:
    """Filete em volta de cada chapa de reforço (None sem reforço)."""
    tch, Rch, w = (float(g.get(k) or 0) for k in ("tch", "Rch", "wch"))
    if tch <= 0:
        return None
    t = float(g["tpl"]) + 2 * tch
    F = 1.2 * Fd * tch / t * delta
    f = F / (math.pi * 2 * Rch) if Rch > 0 else math.inf
    cap = resistencia_filete(w, float(g["fexx"]))
    wmin, wmax = filete_minimo(min(tch, float(g["tpl"]))), filete_maximo_borda(tch)
    uf_dim = max(wmin / w if w else math.inf, w / wmax if wmax > 0 else math.inf)
    return {"tipo": "filete (reforço)", "F": F, "f": f, "cap": cap, "uf": f / cap if cap else math.inf,
            "eq": "J2.4", "perna": w, "min": wmin, "max": wmax, "uf_min": uf_dim}
