"""Link linear COM comprimento e rigidez finita entre dois nós (erros-26). Antes virava barra rígida (aviso "rigidez
finita tratada como rígida"). Agora é a matriz do elemento de link do SAP2000 (CSI Analysis Reference, link de dois
nós — deformações internas):

    δ1 = u1j − u1i                         δ4 = r1j − r1i
    δ2 = u2j − u2i − dj2·r3j − (L − dj2)·r3i    δ5 = r2i − r2j
    δ3 = u3j − u3i + dj3·r2j + (L − dj3)·r2i    δ6 = r3j − r3i

(eixos locais 1, 2, 3 do link; dj = distância da mola de cortante à ponta J — 0 = mola na ponta J, o que o SAP2000
põe sem dado). K = Σ k·bᵀb das rigidezes finitas; GDL fixo = penalidade na mesma deformação; livre, nada. A matriz
vai para nucleo/molas_par como 12×12 inteira."""
from __future__ import annotations

import numpy as np


def linhas(L: float, dj=(0.0, 0.0)) -> np.ndarray:
    """6×12: deformações δ1..δ6 pelos GDL (u1 u2 u3 r1 r2 r3 de I, depois de J) nos eixos do link."""
    d2, d3 = (float(x or 0.0) for x in dj)
    B = np.zeros((6, 12))
    for g in range(6):
        B[g, g], B[g, 6 + g] = -1.0, 1.0
    B[1, 5], B[1, 11] = -(L - d2), -d2
    B[2, 4], B[2, 10] = (L - d3), d3
    B[4, 4], B[4, 10] = 1.0, -1.0
    return B


def _numero(v) -> bool:
    return v is not None and v is not True


def aplicar(mod, a: int, b: int, eixos, g, L: float, dj=(0.0, 0.0)) -> None:
    """Soma em mod.molas_par a matriz do link (nós da malha a → b; eixos = e1, e2, e3 na malha; g = 6 rigidezes do
    SAP2000: número, True = fixo, None = livre)."""
    from nucleo.molas_par import adicionar
    E = np.asarray(eixos, float)
    T = np.kron(np.eye(4), E)                               # local = T · malha (4 blocos de 3)
    Bm = linhas(L, dj) @ T
    k = [float(v) if _numero(v) else 0.0 for v in g]
    adicionar(mod, a, b, Bm.T @ np.diag(k) @ Bm)
    pen = None
    for tipo, gs in (("t", range(3)), ("r", range(3, 6))):
        f = [1.0 if g[x] is True and x in gs else 0.0 for x in range(6)]
        Mp = Bm.T @ np.diag(f) @ Bm
        adicionar(mod, a, b, Mp, penalidade=tipo)
        if tipo == "t" and any(f):
            i = int(np.argmax(np.diag(Mp)[:3]))
            pen = (6 * (a - 1) + i, float(Mp[i, i]))
    from nucleo.links_pdelta import registrar                # P-Δ da corda na flambagem (SAP2000)
    registrar(mod, a, b, E[0], k[0] if _numero(g[0]) else None, g[0] is True, L, pen)
