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


def _mecanismo(M, fator) -> np.ndarray:
    """Índices (em M) dos GDL de mecanismo da K livre M: densa → pivôs ~0 da LU (dgetrf, ~ms até GDL_ESPARSO);
    esparsa → só olha a diagonal da LU simétrica (fator, a que vai para o eigsh) e, se ela falhou ou tem pivô ~0, localiza os
    GDL com nucleo.mecanismos.gdl_mecanismo (só nesse caso uma fatoração a mais)."""
    from . import mecanismos as MC
    if not hasattr(M, "tocsc"):
        from scipy.linalg.lapack import dgetrf
        return MC.pivos_pequenos(dgetrf(M)[0], M)
    lu = fator[0]
    if lu is not None:
        d = MC._diag(M)
        col = np.asarray(lu.perm_c)
        if not np.any(np.abs(lu.U.diagonal()) <= MC.TOL_PIVO * np.maximum(d[col], 1e-300)):
            return np.zeros(0, int)
    return MC.gdl_mecanismo(M)


def _nao_definida_lu(lu) -> bool:
    """Pivô negativo de verdade na LU simétrica da K livre (os de arredondamento de um mecanismo, ~0, não contam:
    galpão sem contraventamento continua com λ ≈ 0)."""
    if lu is None:
        return False
    d = lu.U.diagonal()
    return bool(d.size) and bool(np.any(d < -1e-6 * np.abs(d).max()))


def _nao_definida(r: tuple, n_modos: int) -> tuple[np.ndarray, np.ndarray]:
    """(μ, modos) reais dos n_modos maiores μ de um eig/eigs não simétrico (K não definida: o elemento de U com
    JMod ≠ 1 do SAP2000 26 tem a flexibilidade cortante–torção indefinida em trechos curtos — solver_lote.
    acoplamento_sap; o SAP2000 resolve assim mesmo). Os complexos (parte imaginária relevante) ficam de fora."""
    w, v = r
    ok = np.flatnonzero(np.isfinite(w) & (np.abs(w.imag) <= 1e-9 * np.maximum(np.abs(w.real), 1e-300)))
    ok = ok[np.argsort(w.real[ok])][-n_modos:]
    return w.real[ok], np.real(v[:, ok])


def _sem(K, KG, livre, gdl, n_modos, gdl_esparso, achados):
    """autovalores sem os GDL de mecanismo gdl (globais)."""
    livre = np.array(livre, bool, copy=True)
    livre[gdl] = False
    if achados is not None:
        achados.extend(int(i) for i in gdl)
    return autovalores(K, KG, livre, n_modos, gdl_esparso, True, achados)


def normais(esforcos: np.ndarray) -> np.ndarray:
    """Esforço normal de cada elemento para a KG (tração +): a média das pontas I e J, como o SAP2000. Antes era o
    da ponta I: com carga distribuída na direção da barra (peso próprio do pilar) o N varia no elemento e o da ponta
    de baixo deixava o λ até ~1 % abaixo do SAP2000 (pórtico de tubos com peso próprio, 24/dez)."""
    esforcos = np.asarray(esforcos)
    if esforcos.size == 0:                          # só cascas, sem barra (análise em casca, 27/dez)
        return np.zeros(0)
    if esforcos.ndim != 2 or esforcos.shape[1] < 7:
        return -esforcos[:, 0]
    return 0.5 * (esforcos[:, 6] - esforcos[:, 0])


def autovalores(K, KG, livre: np.ndarray, n_modos: int = 5, gdl_esparso: int = 600,
                _local: bool = False, achados: list | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(λ crescentes > 0, modos (n_gdl, n)) de K φ = −λ KG φ nos GDL livres. Dentro de um lote de processos
    (nucleo.flambagem_processos.pool) e problema grande, a conta vai a um trabalhador (a mesma, _local=True lá).
    GDL de mecanismo (pivô ~0 na K livre: nucleo/mecanismos) saem dos livres, como se presos num apoio — K e KG
    nulas neles deixavam o problema singular ("not positive definite"/"Singular matrix"): ex. pilar birrotulado de
    modelo plano, cuja torção a 1ª ordem trava pelo plano e a flambagem (todos os GDL) não (24/dez). achados =
    lista que recebe esses GDL (índices globais), para o aviso."""
    import scipy.linalg as sla
    ntot = K.shape[0]
    idx = np.flatnonzero(livre)
    n = len(idx)
    if not _local:
        from . import flambagem_processos as FPR
        if FPR.em_processo(n):
            r = FPR.resolver(K, KG, livre, n_modos, gdl_esparso, achados)
            if r is not None:
                return r
    if not n:
        return np.zeros(0), np.zeros((ntot, 0))
    if n <= max(gdl_esparso, n_modos + 1):           # eigsh pede k < n
        if hasattr(K, "toarray"):
            Kf, Gf = K.toarray()[np.ix_(idx, idx)], KG.toarray()[np.ix_(idx, idx)]
        else:
            Kf, Gf = K[np.ix_(idx, idx)], KG[np.ix_(idx, idx)]
        G, M = -(Gf + Gf.T) / 2, (Kf + Kf.T) / 2
        mec = _mecanismo(M, None)
        if mec.size:
            return _sem(K, KG, livre, idx[mec], n_modos, gdl_esparso, achados)
        try:
            mu, vec = sla.eigh(G, M, subset_by_index=[max(0, n - n_modos), n - 1])
        except np.linalg.LinAlgError:                 # K não definida (U de catálogo: acoplamento_sap)
            mu, vec = _nao_definida(sla.eig(G, M), n_modos)
    else:
        from scipy.sparse.linalg import LinearOperator, eigsh
        from .solver_rapido import lu_simetrica          # LU simétrica (22/dez): bem menos preenchimento
        from .flambagem_fatores import k_livre
        G = _livre_sim(KG, idx, -1.0)
        if not np.any(G.data):          # parte sem barra com esforço normal: nenhum λ (o eigsh parava em "Starting
            return np.zeros(0), np.zeros((ntot, 0))    # vector is zero" — K⁻¹·KG·v0 = 0; 24/dez)
        M, fator = k_livre(K, livre, idx, _livre_sim)
        if fator is None:                               # a mesma LU que lu_simetrica faria (sem fatoração a mais)
            from .solver_rapido import fator_simetrico
            fator = fator_simetrico(M)
        mec = _mecanismo(M, fator)
        if mec.size:
            del G
            return _sem(K, KG, livre, idx[mec], n_modos, gdl_esparso, achados)
        resolve = lu_simetrica(M, fator)
        if _nao_definida_lu(fator[0]):                                    # K não definida: o eigsh (modo 2)
            from scipy.sparse.linalg import eigs                          # pede M definida → K⁻¹·(−KG) geral
            op = LinearOperator((n, n), lambda v: resolve(G @ v), dtype=float)
            mu, vec = _nao_definida(eigs(op, n_modos, which="LR", v0=np.ones(n)), n_modos)
        else:
            inv = LinearOperator((n, n), resolve, dtype=float)
            mu, vec = eigsh(G, n_modos, M, which="LA", Minv=inv, v0=np.ones(n))
            del inv
        del G
    ordem = [k for k in np.argsort(-mu) if mu[k] > 1e-12]
    modos = np.zeros((ntot, len(ordem)))
    modos[idx] = vec[:, ordem]
    return 1.0 / mu[ordem], modos


def flambagem_normais(mod, N: np.ndarray, n_modos: int = 5, lote: bool = True,
                      travados=None, desloc=None) -> tuple[np.ndarray, np.ndarray]:
    """λ e modos com os esforços normais N (tração +, um por barra da malha) — K e KG esparsas do solver_lote quando
    o modelo cabe nele; senão a montagem densa do solver (modelos pequenos com o que o lote não trata)."""
    from . import solver as S
    K, KG, livre, _dono = matrizes(mod, N, lote, travados=travados, internos=True, desloc=desloc)
    lam, vec = autovalores(K, KG, livre, n_modos, S.GDL_ESPARSO)
    return lam, vec[:6 * len(mod.nos)]                  # sem os GDL internos das molas (flambagem_molas)


def matrizes(mod, N: np.ndarray, lote: bool = True, est=None, travados=None, internos: bool = False,
             desloc=None) -> tuple:
    """(K, KG, livre) da flambagem com os esforços normais N (as de flambagem_normais); trechos rígidos como no
    SAP2000 (nucleo/trecho_rigido). est = a Estrutura de mod (vale só se o trecho rígido não trocar o modelo).
    travados = GDL globais do mecanismo sem carga travados na 1ª ordem (Resultados.travados, nucleo/mecanismos): saem
    dos livres também aqui — com K e KG nulas neles o problema de autovalores ficava singular ("not positive
    definite"/"Singular matrix"; pilar com a torção livre nas duas pontas, 24/dez). Sem mecanismo: nada muda.
    internos=True → (K, KG, livre, dono): barras com mola na ponta com os GDL internos no fim (nucleo/
    flambagem_molas, erros-24); dono = nó de cada GDL interno (vazio sem mola). desloc = deslocamentos da 1ª ordem
    (n, 6): P-Δ dos links de mola entre nós (nucleo/links_pdelta, erros-26)."""
    from . import solver as S, solver_lote as SL
    novo, N = _sem_trecho_rigido(mod, N)
    est, mod = (est if novo is mod else None), novo
    if lote and SL.pode(mod):                             # esparsas (a KG densa pedia 46 GiB num andaime real)
        from .solver_rapido import matrizes_flambagem
        K, KG, livre = matrizes_flambagem(mod, N, est)
    else:
        from .solver_montagem import _montar, esparsa_2a
        if esparsa_2a(mod):                      # erros-31: com diafragma/corpo/casca era sempre densa
            K, KG, _, cache = _montar(mod, N, True)
        else:
            K, _, _, cache = _montar(mod, None)
            KG = np.zeros_like(K)
            for e, b in enumerate(mod.barras):
                _, _, _, T, dofs = cache[e]      # sem a torção: sem a rigidez ao empenamento (Cw) ela daria λ baixo
                KG[np.ix_(dofs, dofs)] += T.T @ S._kg_barra(mod, b, N[e], torcao=False) @ T
        livre = ~np.array([r for no in mod.nos for r in no.restricao])
        livre &= ~S._sem_rigidez(mod, K, livre)
    from .links_pdelta import somar as _links_pdelta
    KG = _links_pdelta(mod, K, KG, desloc)
    dono = np.zeros(0, np.int64)
    if internos and not (lote and SL.pode(mod)):           # mola na ponta: GDL internos (erros-24)
        from .flambagem_molas import estender
        K, KG, livre, dono = estender(mod, K, KG, livre, cache, N)
    if travados is not None and len(travados):
        livre = np.array(livre, bool, copy=True)
        livre[np.asarray(travados, int)] = False
    return (K, KG, livre, dono) if internos else (K, KG, livre)


def modos_por_no(lams: np.ndarray, modos: np.ndarray, n_nos: int, n: int = 5) -> list[tuple[float, np.ndarray]]:
    """[(λ, φ (n_nos, 6) normalizado pela maior translação)] — o formato de Resultados.modos."""
    out = []
    for k in range(min(n, len(lams))):
        d = modos[:, k].reshape(n_nos, 6).copy()
        d /= np.abs(d[:, :3]).max() or 1.0
        out.append((float(lams[k]), d))
    return out
