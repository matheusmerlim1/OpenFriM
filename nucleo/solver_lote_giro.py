"""Mudança de base dos vetores das barras em lote (T·v e Tᵀ·v, T = 4 blocos 3×3 de R por barra) — rodada 10 de tempo
(23/dez): o einsum de antes ("mpi,mai->map" / "mpi,map->mai") levava ~9 ms por chamada no andaime de 30 mil
elementos (laço interno de 3 termos); aqui as mesmas contas vão em vetores contíguos do tamanho do nº de barras
(R transposta para (3, 3, m) e v para (12, m)), ~3 ms.

Mesmo resultado BIT A BIT do einsum (conferido em testes/test_tempo_giro_lote.py, com ±0, inf e nan): o einsum
soma os 3 produtos com +0,0 (−0 vira +0) — T·v na ordem r₁v₁ + (r₀v₀ + r₂v₂) (o laço do numpy sobre o último
eixo contíguo junta o 1º e o 3º termo antes), Tᵀ·v na ordem (v₀r₀ + v₁r₁) + v₂r₂; a ordem dos operandos também é a
do einsum (com dois nan, o resultado é o do 1º operando: muda o bit de sinal do nan)."""
from __future__ import annotations

import numpy as np


def transposta(R: np.ndarray) -> np.ndarray:
    """(3, 3, m) contígua: Rt[p, i] = R[:, p, i] (guardada pela Estrutura para não transpor a cada combinação)."""
    return np.ascontiguousarray(np.transpose(R, (1, 2, 0)))


def _v(v: np.ndarray) -> np.ndarray:
    m = v.shape[0]
    return np.ascontiguousarray(v.T).reshape(4, 3, m)


def para_local(R: np.ndarray, v: np.ndarray, Rt: np.ndarray | None = None) -> np.ndarray:
    """T·v (v: (m, 12) global → local) = einsum("mpi,mai->map", R, v) bit a bit."""
    Rt = transposta(R) if Rt is None else Rt
    m = v.shape[0]
    V = _v(v)
    with np.errstate(all="ignore"):              # o einsum não avisa de inf/nan
        s = np.multiply(Rt[None, :, 0], V[:, None, 0])
        t = np.multiply(Rt[None, :, 2], V[:, None, 2])
        s += t
        np.multiply(Rt[None, :, 1], V[:, None, 1], out=t)
        out = np.add(t, s, out=t)                # r₁v₁ + (r₀v₀ + r₂v₂): a ordem decide o sinal do nan
        out += 0.0                               # o einsum parte de +0,0: −0 vira +0
    return np.ascontiguousarray(out.reshape(12, m).T)


def para_global(R: np.ndarray, v: np.ndarray, Rt: np.ndarray | None = None) -> np.ndarray:
    """Tᵀ·v (v: (m, 12) local → global) = einsum("mpi,map->mai", R, v) bit a bit."""
    Rt = transposta(R) if Rt is None else Rt
    m = v.shape[0]
    V = _v(v)
    with np.errstate(all="ignore"):
        out = np.multiply(V[:, None, 0], Rt[None, 0, :])     # v·r (não r·v): a ordem decide o sinal do nan
        t = np.multiply(V[:, None, 1], Rt[None, 1, :])
        out += t
        np.multiply(V[:, None, 2], Rt[None, 2, :], out=t)
        out += t
        out += 0.0
    return np.ascontiguousarray(out.reshape(12, m).T)
