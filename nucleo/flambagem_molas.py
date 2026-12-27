"""Flambagem com mola de rigidez parcial na ponta da barra: GDL internos mantidos no problema de autovalores
(erros-24, decisão do usuário de 27/dez: o λ acompanha a rigidez da mola — a lógica física, não o SAP2000).

Na 1ª ordem a ponta com mola termina num GDL interno q_a eliminado por condensação estática (solver_molas_ponta). Na
flambagem a K_G era condensada com a MESMA relação elástica q = T·u — uma restrição do campo de deslocamentos
(Rayleigh–Ritz), que só pode subir o λ: com mola V3 de 1e4 N/mm a barra dava λ1 = 93,7, ACIMA do caso rígido
(92,709). Aqui os GDL internos (rótulas e molas da barra) entram como GDL a mais da K e da K_G — a condensação
exata em λ —, e o λ fica entre o da liberação e o rígido, crescente com k. Barras sem mola não mudam (rótula pura
continua condensada como antes: solver._kg_condensada).

estender(mod, K, KG, livre, cache, N) → (K, KG, livre, dono): matrizes densas com os GDL internos no fim; dono[i] =
nó (base 0) da ponta de cada GDL interno (parte do modelo em flambagem_partes). Sem mola: as mesmas, dono vazio."""
from __future__ import annotations

import numpy as np


def _locais(mod, b, N: float):
    """(k elástica local 12 × 12 sem condensar, kg local sem torção, rótulas, molas) da barra."""
    from . import solver as S
    from .carga_linear import phi
    from .solver_molas_ponta import molas
    s, m = mod.secoes[b.secao - 1], mod.materiais[b.material - 1]
    L = mod.comprimento(b)
    kg = S._kg_local(N, L, s.A, s.Izz, s.Iyy, float(phi(m.E, m.G, s.Izz, s.Ayy, L)),
                     float(phi(m.E, m.G, s.Iyy, s.Azz, L)))
    kg[[3, 3, 9, 9], [3, 9, 3, 9]] = 0.0                    # sem a torção, como em solver._kg_barra(torcao=False)
    k = S._k_local(m.E, m.G, s.A, s.Izz, s.Iyy, s.J, L, s.Ayy, s.Azz, s.ysc, s.zsc, s.acop)
    rel = [base + g for base, lig in ((0, b.lig_i), (6, b.lig_j)) for g in lig.zerados()]
    return k, kg, rel, molas(b)


def estender(mod, K: np.ndarray, KG: np.ndarray, livre: np.ndarray, cache: list, N: np.ndarray):
    """K e K_G com os GDL internos das barras com mola (ver o módulo). cache = o de solver_montagem._montar (k local
    condensada, T e GDL de cada barra); a K_G recebida tem a de solver._kg_barra (condensada), trocada aqui."""
    from .solver_molas_ponta import _grande, molas
    com = [e for e, b in enumerate(mod.barras) if molas(b)]
    if not com:
        return K, KG, livre, np.zeros(0, np.int64)
    blocos, dono, n0 = [], [], K.shape[0]
    n = n0
    for e in com:
        b = mod.barras[e]
        kc, _kgc, _f, T, dofs = cache[e]
        k, kg, rel, ms = _locais(mod, b, float(N[e]))
        B, i, mapa = _grande(k, rel, ms)
        G = np.zeros_like(B)
        G[np.ix_(mapa, mapa)] = kg
        novos = np.arange(n, n + len(i))
        n += len(i)
        aux = list(rel) + [g for g, _ in ms]                # GDL local da ponta de cada interno (0–5 i, 6–11 j)
        dono += [(b.ni if g < 6 else b.nj) - 1 for g in aux]
        blocos.append((dofs, T, kc, B, G, i, novos))
    K2, KG2 = np.zeros((n, n)), np.zeros((n, n))
    K2[:n0, :n0], KG2[:n0, :n0] = K, KG
    e12 = np.arange(12)
    from .solver import _kg_barra
    for (dofs, T, kc, B, G, i, novos), e in zip(blocos, com):
        kgc = _kg_barra(mod, mod.barras[e], float(N[e]), torcao=False)    # a condensada que está na KG
        K2[np.ix_(dofs, dofs)] += T.T @ (B[np.ix_(e12, e12)] - kc) @ T     # condensada → completa
        KG2[np.ix_(dofs, dofs)] += T.T @ (G[np.ix_(e12, e12)] - kgc) @ T
        for M, A in ((K2, B), (KG2, G)):
            M[np.ix_(dofs, novos)] = T.T @ A[np.ix_(e12, i)]
            M[np.ix_(novos, dofs)] = A[np.ix_(i, e12)] @ T
            M[np.ix_(novos, novos)] = A[np.ix_(i, i)]
    return K2, KG2, np.concatenate([livre, np.ones(n - n0, bool)]), np.asarray(dono, np.int64)
