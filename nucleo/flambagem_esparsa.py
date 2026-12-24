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

from .trecho_rigido import sem_trecho_rigido as _sem_trecho_rigido


def _livre_sim(A, idx: np.ndarray, sinal: float):
    """sinal·(A + Aᵀ)/2 nos GDL idx, em CSC; só uma cópia intermediária viva por vez."""
    from scipy.sparse import csc_matrix
    B = A.tocsr()[idx][:, idx] if hasattr(A, "tocsr") else csc_matrix(A[np.ix_(idx, idx)])
    S = B + B.T
    del B
    S = csc_matrix(S)
    S.data *= 0.5 * sinal
    return S


def normais(esforcos: np.ndarray) -> np.ndarray:
    """Esforço normal de cada elemento para a KG (tração +): a média das pontas I e J, como o SAP2000. Antes era o
    da ponta I: com carga distribuída na direção da barra (peso próprio do pilar) o N varia no elemento e o da ponta
    de baixo deixava o λ até ~1 % abaixo do SAP2000 (pórtico de tubos com peso próprio, 24/dez)."""
    esforcos = np.asarray(esforcos)
    if esforcos.ndim != 2 or esforcos.shape[1] < 7:
        return -esforcos[:, 0]
    return 0.5 * (esforcos[:, 6] - esforcos[:, 0])


def autovalores(K, KG, livre: np.ndarray, n_modos: int = 5, gdl_esparso: int = 600,
                _local: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """(λ crescentes > 0, modos (n_gdl, n)) de K φ = −λ KG φ nos GDL livres. Dentro de um lote de processos
    (nucleo.flambagem_processos.pool) e problema grande, a conta vai a um trabalhador (a mesma, _local=True lá)."""
    import scipy.linalg as sla
    ntot = K.shape[0]
    idx = np.flatnonzero(livre)
    n = len(idx)
    if not _local:
        from . import flambagem_processos as FPR
        if FPR.em_processo(n):
            r = FPR.resolver(K, KG, livre, n_modos, gdl_esparso)
            if r is not None:
                return r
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
        from .flambagem_fatores import k_livre
        G = _livre_sim(KG, idx, -1.0)
        M, fator = k_livre(K, livre, idx, _livre_sim)
        inv = LinearOperator((n, n), lu_simetrica(M, fator), dtype=float)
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


def matrizes(mod, N: np.ndarray, lote: bool = True, est=None) -> tuple:
    """(K, KG, livre) da flambagem com os esforços normais N (as de flambagem_normais); trechos rígidos como no
    SAP2000 (nucleo/trecho_rigido). est = a Estrutura de mod (vale só se o trecho rígido não trocar o modelo)."""
    from . import solver as S, solver_lote as SL
    novo, N = _sem_trecho_rigido(mod, N)
    est, mod = (est if novo is mod else None), novo
    if lote and SL.pode(mod):                             # esparsas (a KG densa pedia 46 GiB num andaime real)
        from .solver_rapido import matrizes_flambagem
        K, KG, livre = matrizes_flambagem(mod, N, est)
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
