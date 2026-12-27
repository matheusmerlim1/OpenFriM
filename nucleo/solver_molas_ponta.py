"""Ligação semirrígida (mola rotacional na ponta da barra, Partial Fixity do SAP2000) no solver interno — erros-16.

Até a erros-15 o solver interno recusava a mola (NotImplementedError: "troque o motor para OpenSees"). Agora, como no
SAP2000 e no OpenSees (nucleo/opensees_molas: nó auxiliar + zeroLength), a ponta da barra com mola termina num GDL
interno q_a, ligado ao GDL do nó u_a pela mola k_s (energia ½·k_s·(q_a − u_a)²); rótula = mola nula. Os GDL internos
são eliminados por condensação estática na matriz (12 + n_a) da barra:

    [K_ee K_ei] [u]   [f_e]                q_a = −K_ii⁻¹·(K_ie·u + f_i)
    [K_ie K_ii] [q] + [f_i] = forças  →     k* = K_ee − K_ei·K_ii⁻¹·K_ie,  f* = f_e − K_ei·K_ii⁻¹·f_i

com K_ii = k_aa + K_s (elemento nos GDL internos + molas), K_ei = colunas do elemento e −K_s nos GDL das molas. O
esforço de ponta k*·u + f* é o momento que passa pela mola (= o da ponta da barra). A rigidez geométrica usa a mesma
relação (q = T·u: linearização consistente de k + λ·kg, como solver._kg_condensada faz com a rótula).
O solver em lote (solver_lote) não tem a mola: com ela o modelo vai pela montagem densa/esparsa barra a barra
(solver_lote_plano.pode = False)."""
from __future__ import annotations

import math

import numpy as np


def molas(b) -> list[tuple[int, float]]:
    """[(GDL local, k)] das pontas com 0 < k < ∞ (giros θy = 4 / θz = 5 em i, +6 em j; e P/V2/V3/T = 0–3 com a
    mola de rigidez parcial — erros-22: a mesma condensação, o GDL interno ligado ao do nó pela mola)."""
    return [(base + g, float(k)) for base, lig in ((0, b.lig_i), (6, b.lig_j))
            for g, k in ((5, lig.kz), (4, lig.ky), *getattr(lig, "molas_ptv", ())) if 0 < k < math.inf]


def tem(mod) -> bool:
    """Alguma ponta com mola (0 < k < ∞ em θz/θy, ou mola de P/V2/V3/T)? Tempo r51: um laço só, sem geradores
    (pode() a chama 1× por combinação: andaime de 86 mil elementos 32 → 9 ms por chamada); a mesma resposta de
    any(0 < k < ∞ …) or any(molas_ptv …) — 0 < k < ∞ ⇔ k > 0 e k ≠ ∞ (NaN: falso nos dois)."""
    inf = math.inf
    for b in mod.barras:
        for lig in (b.lig_i, b.lig_j):
            kz, ky = lig.kz, lig.ky
            if (kz > 0 and kz != inf) or (ky > 0 and ky != inf) or lig.molas_ptv:
                return True
    return False


def _grande(k: np.ndarray, rel: list[int], ms: list[tuple[int, float]]):
    """(B (12 + n_a)², índices dos GDL internos, mapa elemento → B)."""
    aux = list(rel) + [g for g, _ in ms]
    mapa = np.arange(12)
    for p, g in enumerate(aux):
        mapa[g] = 12 + p
    n = 12 + len(aux)
    B = np.zeros((n, n))
    B[np.ix_(mapa, mapa)] = k
    for p, (g, ks) in enumerate(ms, start=len(rel)):
        i = 12 + p
        B[i, i] += ks
        B[g, g] += ks
        B[i, g] -= ks
        B[g, i] -= ks
    return B, np.arange(12, n), mapa


def condensa(k: np.ndarray, f: np.ndarray, rel: list[int], ms: list[tuple[int, float]]):
    """(k*, f*) 12 × 12 da barra com rótulas rel e molas ms."""
    B, i, mapa = _grande(k, rel, ms)
    fb = np.zeros(len(B))
    np.add.at(fb, mapa, f)
    e = np.arange(12)
    Kii, Kie = B[np.ix_(i, i)], B[np.ix_(i, e)]
    X = np.linalg.solve(Kii, np.column_stack([Kie, fb[i]]))
    kk = B[np.ix_(e, e)] - Kie.T @ X[:, :12]
    ff = fb[e] - Kie.T @ X[:, 12]
    return kk, ff


def kg(k: np.ndarray, kg_: np.ndarray, rel: list[int], ms: list[tuple[int, float]]) -> np.ndarray:
    """Tᵀ·kg·T com q = T·u (q = GDL do elemento; os internos pela relação da rigidez elástica)."""
    B, i, mapa = _grande(k, rel, ms)
    e = np.arange(12)
    Tb = np.zeros((len(B), 12))
    Tb[e, e] = 1.0
    Tb[i] = -np.linalg.solve(B[np.ix_(i, i)], B[np.ix_(i, e)])
    T = Tb[mapa]                                       # q do elemento: GDL normal = u, interno = q_a
    return T.T @ kg_ @ T
