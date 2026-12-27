"""Ver malha (pedido de 27/dez, como o "Mostrar malha" do SOLIDWORKS Simulation): a malha de ANÁLISE das cascas
(elementos e nós) e a das barras (nós de junta, nós intermediários e a divisão em elementos), com contagens e a
qualidade dos elementos de casca:

- razão de aspecto: quadrilátero = maior lado ÷ menor lado; triângulo (nó repetido) = L²max·√3 ÷ (4·área)
  (1 = triângulo equilátero) — o SOLIDWORKS sugere < 3 na maior parte e acusa > 10;
- jacobiano: menor ÷ maior determinante de J nos 4 cantos do quadrilátero (1 = paralelogramo; ≤ 0 = elemento
  dobrado, inválido); triângulo = 1.

dados(proj, combo) → dict só com numpy (a vista desenha; o relatório não usa)."""
from __future__ import annotations

import numpy as np

AR_RUIM = 10.0                 # razão de aspecto acima disto: elemento ruim (SOLIDWORKS: > 10 merece olhar)
JAC_RUIM = 0.2                 # jacobiano abaixo disto: elemento muito distorcido


def qualidade(P: np.ndarray, quads: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(razão de aspecto, jacobiano) de cada elemento (quads: índices em P, 4 por elemento; triângulo repete o nó)."""
    Q = np.asarray(P, float)[np.asarray(quads, int).reshape(-1, 4)]
    m = len(Q)
    ar, jac = np.ones(m), np.ones(m)
    if not m:
        return ar, jac
    tri = np.array([len(set(map(int, q))) == 3 for q in np.asarray(quads).reshape(-1, 4)])
    lados = np.linalg.norm(np.roll(Q, -1, axis=1) - Q, axis=2)          # (m, 4)
    # quadriláteros
    q = ~tri
    if q.any():
        L = lados[q]
        ar[q] = L.max(axis=1) / np.maximum(L.min(axis=1), 1e-12)
        a, b = np.roll(Q[q], -1, axis=1) - Q[q], np.roll(Q[q], 1, axis=1) - Q[q]
        n = np.cross(Q[q][:, 2] - Q[q][:, 0], Q[q][:, 3] - Q[q][:, 1])
        n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
        det = np.einsum("mki,mi->mk", np.cross(a, b), n)                  # área orientada em cada canto
        jac[q] = det.min(axis=1) / np.maximum(det.max(axis=1), 1e-12)
    if tri.any():
        T = Q[tri]
        A = np.array([0.5 * np.linalg.norm(np.cross(t[1] - t[0], t[2] - t[0]) + np.cross(t[2] - t[0], t[3] - t[0]))
                      for t in T])
        Lm = lados[tri].max(axis=1)
        ar[tri] = Lm ** 2 * np.sqrt(3.0) / (4 * np.maximum(A, 1e-12))
    return ar, jac


def dados(proj, combo: str) -> dict:
    """{"pontos" (n, 3) SAP, "quads" (e, 4), "barras" (b, 2), "nos_barra" [índices], "juntas" [índices],
    "ar", "jac", "n_nos", "n_cascas", "n_barras", "n_nos_casca", "n_nos_barra", "ruins"}."""
    g = proj.geometria(combo)
    P, E = g["pontos"], g["elementos"]
    cas = proj.cascas(combo)
    quads = cas["quads"] if cas is not None else np.zeros((0, 4), int)
    ar, jac = qualidade(P, quads)
    nos_barra = np.unique(E.reshape(-1)) if len(E) else np.zeros(0, int)
    nos_casca = np.unique(quads.reshape(-1)) if len(quads) else np.zeros(0, int)
    juntas = sorted(set(g["juntas"].values()) & set(nos_barra.tolist()))
    return {"pontos": P, "quads": quads, "barras": E, "nos_barra": nos_barra, "juntas": juntas,
            "ar": ar, "jac": jac, "n_nos": int(len(np.union1d(nos_barra, nos_casca))), "n_cascas": int(len(quads)),
            "n_barras": int(len(E)), "n_nos_casca": int(len(nos_casca)), "n_nos_barra": int(len(nos_barra)),
            "ruins": int(((ar > AR_RUIM) | (jac < JAC_RUIM)).sum())}


def resumo(d: dict) -> str:
    """Texto da legenda: contagens e a qualidade (como as informações da malha do SOLIDWORKS)."""
    linhas = [f"Malha de análise: {d['n_nos']} nós"]
    if d["n_cascas"]:
        linhas.append(f"Cascas: {d['n_cascas']} elementos, {d['n_nos_casca']} nós — razão de aspecto máx. "
                      f"{float(d['ar'].max()):.2f}, jacobiano mín. {float(d['jac'].min()):.2f}"
                      + (f"; {d['ruins']} elemento(s) ruim(ns)" if d["ruins"] else ""))
    if d["n_barras"]:
        linhas.append(f"Barras: {d['n_barras']} elementos, {d['n_nos_barra']} nós "
                      f"({len(d['juntas'])} de junta, {d['n_nos_barra'] - len(d['juntas'])} intermediários)")
    return "\n".join(linhas)
