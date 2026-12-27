"""Eixos locais de todas as barras em lote (eixos_z, eixos_lote) e a transformação PDelta do cortante lido do
OpenSees (cortante_pdelta).

Saiu de nucleo/opensees.py (tempo r50, organização: o arquivo tinha 384 linhas), o mesmo código na mesma ordem;
opensees continua exportando os três nomes."""
from __future__ import annotations

import numpy as np

from .modelo import Modelo, Resultados


def eixos_z(xi: np.ndarray, xj: np.ndarray, beta: np.ndarray) -> np.ndarray:
    """(m, 3) eixo z' de cada barra = solver.eixos_locais(xi, xj, β)[2] em lote, com AS MESMAS operações IEEE na
    mesma ordem (soma, produto, divisão e raiz são exatas por elemento no numpy; cos/sin de β elemento a elemento,
    como lá) — igual bit a bit, inclusive o sinal do zero (testes/test_opensees_saida.py)."""
    d0, d1, d2 = (xj - xi).T
    n = np.sqrt(d0 * d0 + d1 * d1 + d2 * d2)
    x0, x1, x2 = d0 / n, d1 / n, d2 / n
    t = 0.0 * x0 + 1.0 * x1 + 0.0 * x2
    p0, p1, p2 = 0.0 - t * x0, 1.0 - t * x1, 0.0 - t * x2
    npr = np.sqrt(p0 * p0 + p1 * p1 + p2 * p2)
    vert = npr < 1e-9
    with np.errstate(invalid="ignore", divide="ignore"):
        y0 = np.where(vert, -1.0, p0 / npr)
        y1 = np.where(vert, 0.0, p1 / npr)
        y2 = np.where(vert, 0.0, p2 / npr)
    z = np.stack([x1 * y2 - x2 * y1, x2 * y0 - x0 * y2, x0 * y1 - x1 * y0], axis=1)
    for k in np.flatnonzero(beta != 0):                   # z' girado: −s·y' + c·z'
        c, s = float(np.cos(beta[k])), float(np.sin(beta[k]))
        ms = -s
        z[k] = [ms * float(y0[k]) + c * float(z[k, 0]), ms * float(y1[k]) + c * float(z[k, 1]),
                ms * float(y2[k]) + c * float(z[k, 2])]
    return z


def eixos_lote(mod: Modelo) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(x', y', z', L) de todas as barras, (m, 3) e (m,): x' = corda, z' = eixos_z, y' = z' × x'."""
    xyz = {n.id: (n.x, n.y, n.z) for n in mod.nos}
    xi = np.array([xyz[b.ni] for b in mod.barras], float).reshape(-1, 3)
    xj = np.array([xyz[b.nj] for b in mod.barras], float).reshape(-1, 3)
    d = xj - xi
    L = np.sqrt((d * d).sum(axis=1))
    x = d / np.where(L > 0, L, 1.0)[:, None]
    z = eixos_z(xi, xj, np.array([b.beta for b in mod.barras], float))
    return x, np.cross(z, x), z, L


def cortante_pdelta(res: list[Resultados], mod: Modelo) -> None:
    """Transformação PDelta: o OpenSees dá V = (Mi + Mj)/L (equilíbrio na corda), que inclui N·Δ/L; o SAP2000 (e o
    solver interno) dão a força transversal sem essa parcela. V_i −= N·Δ/L, V_j += N·Δ/L (Δ = deslocamento
    relativo das pontas nos eixos y', z' do elemento). Balanço de 3 m com 100 kN de compressão e 1 kN lateral: V3 =
    1,089 → 1,591 kN ao longo da barra contra 1,000 constante do SAP2000 (23/dez)."""
    if not mod.barras:
        return
    _, y, z, L = eixos_lote(mod)
    idx = {n.id: k for k, n in enumerate(mod.nos)}
    ii = np.array([idx[b.ni] for b in mod.barras])
    jj = np.array([idx[b.nj] for b in mod.barras])
    for r in res:
        du = r.desloc[jj, :3] - r.desloc[ii, :3]
        m = min(len(mod.barras), len(r.esforcos))
        N = r.esforcos[:m, 6]
        for col, eixo in ((1, y), (2, z)):
            c = N * (du[:m] * eixo[:m]).sum(axis=1) / L[:m]
            r.esforcos[:m, col] -= c
            r.esforcos[:m, col + 6] += c
