"""Eixos locais 1, 2, 3 de muitas barras de uma vez (rodada 6 de tempo, 23/dez).

ModeloSAP.eixos(f) é chamado barra a barra em laços que passam por todas as barras: montar_mastan (uma vez por malha)
e o diagrama por trecho (a cada desenho, ~0,5 s em 17 mil barras). eixos_lote faz as MESMAS operações IEEE, na mesma
ordem, em colunas numpy:
- produto escalar do numpy em 3 componentes = ((0 + a₀b₀) + a₁b₁) + a₂b₂ (acumulador em +0,0 — importa no sinal
  do zero): norma = √(d·d) (np.linalg.norm; os quadrados nunca são −0,0, então sem o 0 inicial);
- eixo 2 padrão: barra vertical pelo math.hypot de antes (o mesmo teste, por barra); demais Z − (Z·x1)·x1;
- giro do ângulo com math.cos/math.sin de cada barra (não np.cos: pode diferir no último bit).
Igual bit a bit a ModeloSAP.eixos (testes/test_tempo_eixos_lote.py)."""
from __future__ import annotations

import math

import numpy as np

from nucleo.sap.constantes import SENO_VERTICAL


def _norma(v: np.ndarray) -> np.ndarray:
    return np.sqrt((v[:, 0] * v[:, 0] + v[:, 1] * v[:, 1]) + v[:, 2] * v[:, 2])


def eixos_lote(m, fs) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(X1, E2, E3), arrays (n, 3): linha k = m.eixos(fs[k])."""
    fs = list(fs)
    n = len(fs)
    if not n:
        z = np.zeros((0, 3))
        return z, z.copy(), z.copy()
    J, B = m.juntas, m.barras
    xi = np.array([J[B[f]["i"]] for f in fs], float).reshape(n, 3)
    xj = np.array([J[B[f]["j"]] for f in fs], float).reshape(n, 3)
    d = xj - xi
    x1 = d / _norma(d)[:, None]
    vert = np.fromiter((math.hypot(float(a), float(b)) < SENO_VERTICAL for a, b in x1[:, :2].tolist()), bool, n)
    t = ((0.0 + 0.0 * x1[:, 0]) + 0.0 * x1[:, 1]) + 1.0 * x1[:, 2]
    e2 = np.column_stack([0.0 - t * x1[:, 0], 0.0 - t * x1[:, 1], 1.0 - t * x1[:, 2]])
    with np.errstate(invalid="ignore", divide="ignore"):    # verticais: trocadas logo abaixo
        e2 = e2 / _norma(e2)[:, None]
    e2[vert] = (1.0, 0.0, 0.0)
    e3 = np.column_stack([x1[:, 1] * e2[:, 2] - x1[:, 2] * e2[:, 1], x1[:, 2] * e2[:, 0] - x1[:, 0] * e2[:, 2],
                          x1[:, 0] * e2[:, 1] - x1[:, 1] * e2[:, 0]])
    ang = [math.radians(B[f].get("ang", 0.0) or 0.0) for f in fs]
    k = [i for i, a in enumerate(ang) if a]
    if k:
        c = np.array([math.cos(ang[i]) for i in k])[:, None]
        s = np.array([math.sin(ang[i]) for i in k])[:, None]
        a2, a3 = e2[k], e3[k]
        e2[k], e3[k] = c * a2 + s * a3, -s * a2 + c * a3
    return x1, e2, e3


def eixos_sap_lote(m, fs) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """O mesmo para ModeloSAP.eixos_sap: no U (Channel) 2 e 3 com o sentido trocado."""
    from nucleo.sap.modelo_sap import gira_180
    fs = list(fs)
    x1, e2, e3 = eixos_lote(m, fs)
    g = np.fromiter((gira_180(m, f) for f in fs), bool, len(fs))
    if g.any():
        e2[g], e3[g] = -e2[g], -e3[g]
    return x1, e2, e3
