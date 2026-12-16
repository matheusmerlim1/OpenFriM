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
    # Vetorizado (16/dez, andaime de 7 mil barras: ~1 s por combinação no laço barra a barra, 60 s antes disso com a
    # busca barras × elementos). Por barra: os nós dos seus elementos em ordem crescente (o 1º é a referência de t),
    # t = posição relativa ao longo do eixo (0 a 1), ni/nj = o de menor/maior t (o 1º em caso de empate), e a flecha
    # = maior |δ − interpolação| perpendicular ao eixo (o 1º em caso de empate).
    E = np.asarray(g["elementos"], np.int64).reshape(-1, 2)
    bar = np.asarray(g["barra"], np.int64)
    ok = np.isin(bar, np.fromiter(m.barras, np.int64, len(m.barras)))
    if not ok.any():
        return {}
    nn = max(len(P), 1)
    chave = np.unique(np.concatenate([bar[ok] * nn + E[ok, 0], bar[ok] * nn + E[ok, 1]]))
    fb, no = chave // nn, chave % nn                          # (barra, nó) ordenados por barra e nó
    barras, ini, seg = np.unique(fb, return_index=True, return_inverse=True)
    pi = np.array([m.juntas[m.barras[int(f)]["i"]] for f in barras], float)
    pj = np.array([m.juntas[m.barras[int(f)]["j"]] for f in barras], float)
    L = np.linalg.norm(pj - pi, axis=1)
    U = (pj - pi) / np.where(L < 1e-6, 1.0, L)[:, None]
    t = np.clip(np.einsum("kx,kx->k", P[no] - P[no[ini]][seg], U[seg]) / np.where(L < 1e-6, 1.0, L)[seg], 0, 1)

    def primeiro(v):                                          # índice (em no) do 1º menor v de cada barra
        o = np.lexsort((v, seg))
        return o[np.r_[0, np.flatnonzero(np.diff(seg[o])) + 1]]
    ni, nj = no[primeiro(t)][seg], no[primeiro(-t)][seg]
    rel = D[no] - ((1 - t)[:, None] * D[ni] + t[:, None] * D[nj])
    rel = rel - np.einsum("kx,kx->k", rel, U[seg])[:, None] * U[seg]      # só a parte perpendicular ao eixo
    d = np.linalg.norm(rel, axis=1)
    k = primeiro(-d)
    res = {int(f): ((float(d[q]), float(L[s]), float(t[q] * L[s])) if d[q] > 0 else (0.0, float(L[s]), 0.0))
           for s, (f, q) in enumerate(zip(barras, k)) if L[s] >= 1e-6}
    return {f: res[f] for f in m.barras if f in res}
