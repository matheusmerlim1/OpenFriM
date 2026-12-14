"""Cálculos auxiliares da memória: nome do apoio, comprimento, resultantes por padrão e flechas."""
from __future__ import annotations
import numpy as np
from nucleo.projeto import Projeto
from nucleo.memoria_calculo.constantes import APOIOS, GDL


# ---- dados que o relatório usa ----------------------------------------------------------------------------------
def nome_apoio(r, mu: float | None = None) -> str:
    """mu: apoio deslizante com atrito (Coulomb, só compressão — nucleo/atrito.py)."""
    if mu is not None:
        return f"Deslizante com atrito (μ = {mu:g}; só compressão)".replace(".", ",")
    r = tuple(bool(x) for x in r)
    return APOIOS.get(r) or "Restrito em " + " ".join(g for g, x in zip(GDL, r) if x)


def comprimento(m, f) -> float:
    b = m.barras[f]
    return float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))


def resultantes_padrao(m, p) -> np.ndarray:
    """(Fx, Fy, Fz) total do padrão em kN (peso próprio, forças nos nós, distribuídas, pontuais e de área)."""
    pad = m.padroes[p]
    F = np.zeros(3)
    if pad.peso_proprio:
        for f, b in m.barras.items():
            s = m.secoes[b["secao"]]
            g = m.materiais.get(s.get("Material"), {}).get("gama", 0.0)
            F[2] -= pad.peso_proprio * float(s.get("Area", 0.0)) * comprimento(m, f) * g
    for _, v in pad.nos:
        F += np.asarray(v[:3], float)
    for c in pad.barras:
        for a, b, qa, qb in c.trechos:
            F += np.asarray(c.direcao, float) * (b - a) * (qa + qb) / 2
    for c in pad.pontos:
        F += np.asarray(c.direcao, float) * float(c.P)
    for c in getattr(pad, "areas", []):                      # cargas de área: q (N/mm²) × área (mm²)
        if c.area in m.areas:
            from nucleo.areas import area_poligono
            A = area_poligono(np.array([m.juntas[j] for j in m.areas[c.area]["nos"]]))
            F += np.asarray(c.direcao, float) * float(c.q) * A
    return F / 1e3


def flechas(proj: Projeto, rod, passo: int = -1) -> dict:
    """Flecha relativa de cada barra: maior deslocamento perpendicular ao eixo, descontada a reta entre as pontas
    (Δ = δ − interpolação de δi e δj, como a 'deformação diferencial' das memórias). {barra: (Δ mm, L mm, x mm)}."""
    g = proj.geometria(rod.combo)
    D = proj.deslocamentos_sap(rod, passo)[:, :3]
    P = np.asarray(g["pontos"], float)
    m = proj.sap
    out = {}
    for f, b in m.barras.items():
        els = [e for e in range(len(g["barra"])) if int(g["barra"][e]) == f]
        if not els:
            continue
        nos = sorted({int(n) for e in els for n in g["elementos"][e]})
        pi, pj = m.juntas[b["i"]], m.juntas[b["j"]]
        L = float(np.linalg.norm(pj - pi))
        if L < 1e-6:
            continue
        u = (pj - pi) / L
        ini = min(nos, key=lambda n: np.linalg.norm(P[n] - P[nos[0]]))
        t_de = {n: float(np.clip((P[n] - P[ini]) @ u / L, 0, 1)) for n in nos}
        ni = min(nos, key=lambda n: t_de[n])
        nj = max(nos, key=lambda n: t_de[n])
        melhor = (0.0, L, 0.0)
        for n in nos:
            t = t_de[n]
            rel = D[n] - ((1 - t) * D[ni] + t * D[nj])
            rel = rel - (rel @ u) * u                          # só a parte perpendicular ao eixo
            d = float(np.linalg.norm(rel))
            if d > melhor[0]:
                melhor = (d, L, t * L)
        out[f] = melhor
    return out
