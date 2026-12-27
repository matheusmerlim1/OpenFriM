"""Superfícies médias da seção (como o "converter membro estrutural em casca" do SOLIDWORKS): cada perfil vira um
conjunto de PAREDES — segmentos na seção (coordenadas a2, a3 dos eixos locais 2 e 3 da barra) com a espessura da
parede. Convenções de nucleo/perfil_3d (U com as abas para +3, cantoneira com o talão em (−2, +3)); a origem vai
para o CENTROIDE das paredes (é onde a barra fica na análise em barras — ponto de inserção 10).

- I / H / W ("I/Wide Flange"): mesa de cima, mesa de baixo (cada uma partida no meio, onde a alma chega) e alma;
- U / C ("Channel"): alma (dorso) e duas mesas;
- cantoneira ("Angle"): duas abas; T ("Tee"): mesa e alma;
- tubo retangular / caixão ("Box/Tube"): 4 paredes; tubo circular ("Pipe"): cilindro facetado (N_TUBO lados no
  mínimo, mais se o tamanho do elemento pedir).
Seção sem paredes conhecidas (maciça, cabo, perfil desenhado…): None — a barra continua barra na análise em cascas."""
from __future__ import annotations

import math

import numpy as np

N_TUBO = 12


def _f(s, k) -> float:
    try:
        return float(s.get(k) or 0.0)
    except (TypeError, ValueError):
        return 0.0


def paredes(s: dict) -> list[tuple] | None:
    """[(nome, (a2, a3) início, (a2, a3) fim, t)] da seção (origem no centro da caixa); None = sem paredes."""
    forma = str(s.get("Shape", ""))
    d, b, tf, tw = _f(s, "t3"), _f(s, "t2"), _f(s, "tf"), _f(s, "tw")
    if d <= 0 or (forma != "Pipe" and b <= 0):
        return None
    if forma == "I/Wide Flange" and tf > 0 and tw > 0:
        bb, tfb = _f(s, "t2b") or b, _f(s, "tfb") or tf
        ys, yi = d / 2 - tf / 2, -(d / 2 - tfb / 2)
        return [("mesa superior (lado −3)", (ys, -b / 2), (ys, 0.0), tf), ("mesa superior (lado +3)", (ys, 0.0), (ys, b / 2), tf),
                ("mesa inferior (lado −3)", (yi, -bb / 2), (yi, 0.0), tfb),
                ("mesa inferior (lado +3)", (yi, 0.0), (yi, bb / 2), tfb), ("alma", (yi, 0.0), (ys, 0.0), tw)]
    if forma == "Channel" and tf > 0 and tw > 0:
        x = -b / 2 + tw / 2
        ys = d / 2 - tf / 2
        return [("mesa superior", (ys, x), (ys, b / 2), tf), ("mesa inferior", (-ys, x), (-ys, b / 2), tf),
                ("alma", (-ys, x), (ys, x), tw)]
    if forma == "Angle" and tf > 0 and tw > 0:
        yb, xa = -d / 2 + tf / 2, b / 2 - tw / 2
        return [("aba horizontal", (yb, xa), (yb, -b / 2), tf), ("aba vertical", (yb, xa), (d / 2, xa), tw)]
    if forma == "Tee" and tf > 0 and tw > 0:
        ys = d / 2 - tf / 2
        return [("mesa (lado −3)", (ys, -b / 2), (ys, 0.0), tf), ("mesa (lado +3)", (ys, 0.0), (ys, b / 2), tf),
                ("alma", (ys, 0.0), (-d / 2, 0.0), tw)]
    if forma == "Box/Tube" and tf > 0 and tw > 0:
        y, x = d / 2 - tf / 2, b / 2 - tw / 2
        return [("parede inferior", (-y, -x), (-y, x), tf), ("parede lateral (+3)", (-y, x), (y, x), tw),
                ("parede superior", (y, x), (y, -x), tf), ("parede lateral (−3)", (y, -x), (-y, -x), tw)]
    if forma == "Pipe" and tw > 0:
        return [("tubo", None, None, tw)]            # o cilindro é feito em secao()
    return None


def secao(s: dict, tam: float) -> dict | None:
    """Pontos da seção e linhas de cada parede, discretizadas com lado ≤ tam:
    {"pts": (n, 2) [a2, a3] com origem no centroide, "linhas": [(nome, [índices], t)]}; None = sem paredes."""
    ps = paredes(s)
    if ps is None:
        return None
    tam = max(float(tam), 1e-6)
    pts: list = []

    def idx(p):
        p = np.asarray(p, float)
        for k, q in enumerate(pts):
            if np.linalg.norm(q - p) < 1e-6:
                return k
        pts.append(p)
        return len(pts) - 1
    linhas = []
    if ps[0][1] is None:                                 # tubo circular facetado
        D, t = _f(s, "t3"), ps[0][3]
        r = (D - t) / 2
        n = max(N_TUBO, 2 * math.ceil(math.pi * r / tam))
        # polígono de n lados com a MESMA área (2·π·r·t) e o MESMO momento de inércia (π·r³·t) do tubo de parede
        # fina: área n·s1·R·t_eq e inércia t_eq·R³·i1 (s1 e i1 do polígono de raio 1) → R = r·√(n·s1 / (2·i1))
        s1 = 2 * math.sin(math.pi / n)                       # lado do polígono de raio 1
        ang = np.linspace(0, 2 * math.pi, n, endpoint=False)
        y = np.sin(ang)
        yc, dy = (y + np.roll(y, -1)) / 2, np.roll(y, -1) - y
        i1 = float(np.sum(s1 * (yc ** 2 + dy ** 2 / 12)))     # Σ s·(y² + Δy²/12) do polígono de raio 1
        R = r * math.sqrt(n * s1 / (2 * i1))
        t_eq = t * (2 * math.pi * r) / (n * s1 * R)          # mesma área de aço do tubo
        ids = [idx((R * math.sin(a), R * math.cos(a))) for a in ang]
        linhas.append(("tubo", ids + [ids[0]], t_eq))
    else:
        for nome, a, b, t in ps:
            a, b = np.asarray(a, float), np.asarray(b, float)
            nd = max(1, math.ceil(np.linalg.norm(b - a) / tam - 1e-9))
            linhas.append((nome, [idx(a + (b - a) * k / nd) for k in range(nd + 1)], t))
    P = np.array(pts, float)
    # centroide das paredes (comprimento × espessura)
    soma, c = 0.0, np.zeros(2)
    for _, ids, t in linhas:
        for i, j in zip(ids, ids[1:]):
            w = np.linalg.norm(P[j] - P[i]) * t
            soma += w
            c += w * (P[i] + P[j]) / 2
    if soma > 0:
        P = P - c / soma
    return {"pts": P, "linhas": linhas}


def tamanho_auto(s: dict) -> float:
    """Tamanho do elemento automático do perfil: ~ 1/4 da maior dimensão da seção (alma de 4 elementos)."""
    return max(max(_f(s, "t3"), _f(s, "t2")) / 4.0, 1.0)
