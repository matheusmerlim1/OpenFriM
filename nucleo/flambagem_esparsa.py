"""Autovalores da flambagem elástica (K φ = −λ KG φ) com pouca memória — do solver interno e do OpenSees (23/dez).

- solver.flambagem_elastica: N da 1ª ordem do solver interno → flambagem_normais.
- opensees.rodar("flamb"): N da 1ª ordem do OpenSees → flambagem_normais. Antes o OpenSees tirava K0 e KT DENSAS
  pelo printA (system FullGeneral): passava de 5 GB no galpão e a KG era só a da transformação PDelta (P-Δ da corda,
  sem a parcela consistente do elemento) — λ 0,6 a 6,3 % acima do SAP2000 com a mesma malha. Agora as duas matrizes
  são as esparsas do solver interno (KG consistente, a do SAP2000) e os esforços normais são os do OpenSees.

autovalores: −KG φ = μ K φ, λ = 1/μ (só μ > 0, os λ positivos). Até GDL_ESPARSO GDL: scipy.linalg.eigh denso; acima,
eigsh (ARPACK) com K⁻¹ pela LU simétrica (modo 2: OP = K⁻¹·(−KG), maiores μ = menores λ positivos — o mesmo que o
shift-invert em σ = 0 do problema em λ). As matrizes livres são montadas uma vez, simetrizadas sem cópias que
sobrem (antes ficavam K, KG, K livre, KG livre, as simetrizadas e as CSC ao mesmo tempo: ~8 cópias)."""
from __future__ import annotations

import numpy as np


def _livre_sim(A, idx: np.ndarray, sinal: float):
    """sinal·(A + Aᵀ)/2 nos GDL idx, em CSC; só uma cópia intermediária viva por vez."""
    from scipy.sparse import csc_matrix
    B = A.tocsr()[idx][:, idx] if hasattr(A, "tocsr") else csc_matrix(A[np.ix_(idx, idx)])
    S = B + B.T
    del B
    S = csc_matrix(S)
    S.data *= 0.5 * sinal
    return S


def autovalores(K, KG, livre: np.ndarray, n_modos: int = 5, gdl_esparso: int = 600) -> tuple[np.ndarray, np.ndarray]:
    """(λ crescentes > 0, modos (n_gdl, n)) de K φ = −λ KG φ nos GDL livres."""
    import scipy.linalg as sla
    ntot = K.shape[0]
    idx = np.flatnonzero(livre)
    n = len(idx)
    if not n:
        return np.zeros(0), np.zeros((ntot, 0))
    if n <= gdl_esparso:
        if hasattr(K, "toarray"):
            Kf, Gf = K.toarray()[np.ix_(idx, idx)], KG.toarray()[np.ix_(idx, idx)]
        else:
            Kf, Gf = K[np.ix_(idx, idx)], KG[np.ix_(idx, idx)]
        G, M = -(Gf + Gf.T) / 2, (Kf + Kf.T) / 2
        mu, vec = sla.eigh(G, M, subset_by_index=[max(0, n - n_modos), n - 1])
    else:
        from scipy.sparse.linalg import LinearOperator, eigsh
        from .solver_rapido import lu_simetrica          # LU simétrica (22/dez): bem menos preenchimento
        G = _livre_sim(KG, idx, -1.0)
        M = _livre_sim(K, idx, 1.0)
        inv = LinearOperator((n, n), lu_simetrica(M), dtype=float)
        mu, vec = eigsh(G, n_modos, M, which="LA", Minv=inv, v0=np.ones(n))
        del G, inv
    ordem = [k for k in np.argsort(-mu) if mu[k] > 1e-12]
    modos = np.zeros((ntot, len(ordem)))
    modos[idx] = vec[:, ordem]
    return 1.0 / mu[ordem], modos


def flambagem_normais(mod, N: np.ndarray, n_modos: int = 5, lote: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """λ e modos com os esforços normais N (tração +, um por barra da malha) — K e KG esparsas do solver_lote quando
    o modelo cabe nele; senão a montagem densa do solver (modelos pequenos com o que o lote não trata)."""
    from . import solver as S
    return autovalores(*matrizes(mod, N, lote), n_modos, S.GDL_ESPARSO)


# trecho rígido (joint offset, ponto de inserção) na flambagem: o SAP2000 o trata como rígido e sem rigidez
# geométrica. Na 1ª ordem ele é rigido_fator (30) × a maior barra; aqui RIGIDO_FLAMB (1 000) × — com 30× a coluna de
# seção composta com joint offset de 50,8 mm saía 0,7 % abaixo do SAP2000 (24/dez; 1 000× e 100 000× = SAP2000).
RIGIDO_FLAMB = 1000.0


def _sem_trecho_rigido(mod, N: np.ndarray):
    """(modelo, N) da flambagem: trechos rígidos (seções RIGIDO*) sem esforço normal na KG e o RIGIDO (30×) com
    RIGIDO_FLAMB× a rigidez da maior barra. Sem trecho rígido: os mesmos objetos (bit a bit)."""
    import copy
    import dataclasses
    rig = {s.id for s in mod.secoes if s.nome.startswith("RIGIDO")}
    if not rig:
        return mod, N
    e_rig = np.array([b.secao in rig for b in mod.barras], bool)
    if not e_rig.any():
        return mod, N
    N = np.where(e_rig, 0.0, np.asarray(N, float))
    from .sap.mastan import RIGIDO_FATOR
    f = RIGIDO_FLAMB / RIGIDO_FATOR
    novo = copy.copy(mod)
    novo.secoes = [dataclasses.replace(s, A=s.A * f, Izz=s.Izz * f, Iyy=s.Iyy * f, J=s.J * f)
                   if s.nome == "RIGIDO" else s for s in mod.secoes]
    return novo, N


def matrizes(mod, N: np.ndarray, lote: bool = True) -> tuple:
    """(K, KG, livre) da flambagem com os esforços normais N (as de flambagem_normais); trechos rígidos como no
    SAP2000 (_sem_trecho_rigido)."""
    from . import solver as S, solver_lote as SL
    mod, N = _sem_trecho_rigido(mod, N)
    if lote and SL.pode(mod):                             # esparsas (a KG densa pedia 46 GiB num andaime real)
        from .solver_rapido import matrizes_flambagem
        K, KG, livre = matrizes_flambagem(mod, N)
    else:
        from .solver_montagem import _montar
        K, _, _, cache = _montar(mod, None)
        KG = np.zeros_like(K)
        for e, b in enumerate(mod.barras):
            _, _, _, T, dofs = cache[e]          # sem a torção: sem a rigidez ao empenamento (Cw) ela daria λ baixo
            KG[np.ix_(dofs, dofs)] += T.T @ S._kg_barra(mod, b, N[e], torcao=False) @ T
        livre = ~np.array([r for no in mod.nos for r in no.restricao])
        livre &= ~S._sem_rigidez(mod, K, livre)
    return K, KG, livre


def modos_por_no(lams: np.ndarray, modos: np.ndarray, n_nos: int, n: int = 5) -> list[tuple[float, np.ndarray]]:
    """[(λ, φ (n_nos, 6) normalizado pela maior translação)] — o formato de Resultados.modos."""
    out = []
    for k in range(min(n, len(lams))):
        d = modos[:, k].reshape(n_nos, 6).copy()
        d /= np.abs(d[:, :3]).max() or 1.0
        out.append((float(lams[k]), d))
    return out
