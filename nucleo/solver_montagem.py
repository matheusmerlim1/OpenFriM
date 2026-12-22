"""Montagem densa (matriz cheia) do solver interno, barra a barra: o caminho de antes do lote (nucleo/solver_lote).
Segue em uso nos modelos com casca ou diafragma/corpo rígido e como referência nos testes de igualdade do lote."""
from __future__ import annotations

import numpy as np

from .modelo import Modelo, Resultados
from .solver import GDL_ESPARSO, _areas, _kg_barra, _sem_rigidez, _vinculos, dados_barra


def _montar_esparsa(ndof: int, blocos: list, mod: Modelo, fator: float = 1e5):
    """K esparsa (CSR) das barras + vínculos por penalidade (mesma regra de _vinculos)."""
    from scipy.sparse import coo_matrix
    I = np.concatenate([np.repeat(d, len(d)) for d, _ in blocos]) if blocos else np.zeros(0, int)
    J = np.concatenate([np.tile(d, len(d)) for d, _ in blocos]) if blocos else np.zeros(0, int)
    V = np.concatenate([kg.ravel() for _, kg in blocos]) if blocos else np.zeros(0)
    K = coo_matrix((V, (I, J)), shape=(ndof, ndof)).tocsr()
    if getattr(mod, "vinculos", None):
        d = np.abs(K.diagonal())
        pi, pj, pv = [], [], []
        for a, b, gdl in mod.vinculos:
            for g, v in enumerate(gdl):
                if v:
                    ia, ib = 6 * (a - 1) + g, 6 * (b - 1) + g
                    kp = fator * max(d[ia], d[ib], 1.0)
                    pi += [ia, ib, ia, ib]
                    pj += [ia, ib, ib, ia]
                    pv += [kp, kp, -kp, -kp]
        K = K + coo_matrix((pv, (pi, pj)), shape=(ndof, ndof)).tocsr()
    from .sapatas_molas import triplas
    mi, mj, mv = triplas(mod)                            # molas de apoio (sapatas, 22/dez)
    return K + coo_matrix((mv, (mi, mj)), shape=(ndof, ndof)).tocsr() if mv else K


def _resolver(K: np.ndarray, F: np.ndarray) -> np.ndarray:
    """K·d = F; sistema grande por LU esparsa (a matriz de pórtico é quase toda zero). Singular → LinAlgError."""
    if len(K) <= GDL_ESPARSO:
        return np.linalg.solve(K, F)
    from scipy.sparse import csc_matrix
    from scipy.sparse.linalg import splu
    try:
        return splu(csc_matrix(K)).solve(F)
    except RuntimeError as e:
        raise np.linalg.LinAlgError(str(e)) from None


def _blocos_casca(mod: Modelo) -> list:
    """[(GDL, k global)] das cascas — a mesma k de solver._areas, para a montagem esparsa (22/dez: laje de 12 m com
    malha de 200 mm, 22 mil GDL, montava a matriz CHEIA de 4 GB e a resolvia densa)."""
    from . import areas as AR
    out = []
    for c in getattr(mod, "cascas", None) or []:
        xyz = np.array([[mod.no(n).x, mod.no(n).y, mod.no(n).z] for n in c["nos"]])
        k = AR.k_casca(xyz, c["E"], c["nu"], c["t"], c["tipo"])
        out.append((np.r_[[6 * (n - 1) + g for n in c["nos"] for g in range(6)]], k))
    return out


def resolver_1a(mod: Modelo, tipo: str = "1a-elastica") -> Resultados:
    n = len(mod.nos)
    ndof = 6 * n
    esparsa = ndof > GDL_ESPARSO and not getattr(mod, "restricoes_lin", None)   # casca também (22/dez)
    F = np.array([c for no in mod.nos for c in no.carga], dtype=float)
    cache, blocos = [], []
    for b in mod.barras:
        k, f, T, L = dados_barra(mod, b)
        dofs = np.r_[6 * (b.ni - 1):6 * b.ni, 6 * (b.nj - 1):6 * b.nj]
        blocos.append((dofs, T.T @ k @ T))
        F[dofs] -= T.T @ f
        cache.append((k, f, T, dofs))
    if esparsa:                 # andaime com milhares de nós: a matriz cheia não cabe na memória (andaime real: 22 GB)
        K = _montar_esparsa(ndof, blocos + _blocos_casca(mod), mod)
    else:
        K = np.zeros((ndof, ndof))
        for dofs, kg in blocos:
            K[np.ix_(dofs, dofs)] += kg
        _areas(mod, K)
        _vinculos(mod, K)
    restr = np.array([r for no in mod.nos for r in no.restricao])
    if (not getattr(mod, "cascas", None) and not getattr(mod, "restricoes_lin", None)
            and all(no.z == 0 for no in mod.nos) and not any(no.carga[g] or no.recalque[g] for no in mod.nos for g in (2, 3, 4))
            and all(abs(np.sin(2 * b.beta)) < 1e-9 for b in mod.barras)):   # eixo principal fora do plano (cantoneira): 3D
        restr = restr.copy()          # pórtico plano XY (como o MASTAN2): trava UZ, RX, RY
        for g in (2, 3, 4):
            restr[g::6] = True
    pres = np.array([v for no in mod.nos for v in no.recalque])
    livre = ~restr
    # GDL sem rigidez (ex.: rotação de nó só com barras rotuladas) → trava para não ficar singular
    sem_rig = _sem_rigidez(mod, K, livre)
    livre &= ~sem_rig
    d = np.zeros(ndof)
    d[restr] = pres[restr]
    if esparsa:
        from .solver_rapido import lu_simetrica
        Kl = K[livre]
        d[livre] = lu_simetrica(Kl[:, livre].tocsc())(F[livre] - Kl[:, restr] @ d[restr])
    else:
        Kff = K[np.ix_(livre, livre)]
        d[livre] = _resolver(Kff, F[livre] - K[np.ix_(livre, restr)] @ d[restr])
    R = K @ d - F
    R[livre] = 0.0
    R[sem_rig] = 0.0
    esf = np.zeros((len(mod.barras), 12))
    for e, (k, f, T, dofs) in enumerate(cache):
        esf[e] = k @ (T @ d[dofs]) + f
    return Resultados(tipo=tipo, fator_carga=1.0, desloc=d.reshape(n, 6), reacoes=R.reshape(n, 6), esforcos=esf)



def _montar(mod: Modelo, forcas_normais: np.ndarray | None):
    n = len(mod.nos)
    K = np.zeros((6 * n, 6 * n))
    KG = np.zeros((6 * n, 6 * n))
    F = np.array([c for no in mod.nos for c in no.carga], dtype=float)
    cache = []
    for e, b in enumerate(mod.barras):
        k, f, T, L = dados_barra(mod, b)
        dofs = np.r_[6 * (b.ni - 1):6 * b.ni, 6 * (b.nj - 1):6 * b.nj]
        K[np.ix_(dofs, dofs)] += T.T @ k @ T
        F[dofs] -= T.T @ f
        kg = np.zeros((12, 12))
        if forcas_normais is not None:
            kg = _kg_barra(mod, b, forcas_normais[e])
            KG[np.ix_(dofs, dofs)] += T.T @ kg @ T
        cache.append((k, kg, f, T, dofs))
    _areas(mod, K)
    _vinculos(mod, K)
    return K, KG, F, cache


def _gdl_livres(mod: Modelo, K: np.ndarray):
    restr = np.array([r for no in mod.nos for r in no.restricao])
    if (not getattr(mod, "cascas", None) and not getattr(mod, "restricoes_lin", None)
            and all(no.z == 0 for no in mod.nos) and not any(no.carga[g] or no.recalque[g] for no in mod.nos for g in (2, 3, 4))
            and all(abs(np.sin(2 * b.beta)) < 1e-9 for b in mod.barras)):   # eixo principal fora do plano (cantoneira): 3D
        restr = restr.copy()
        for g in (2, 3, 4):
            restr[g::6] = True
    livre = ~restr
    livre &= ~_sem_rigidez(mod, K, livre)
    return livre


def resolver_2a(mod: Modelo, tol: float = 1e-6, max_iter: int = 50) -> Resultados:
    """2ª ordem elástica por iteração de P-Δ/P-δ (K + KG(N)) até convergir as forças normais (com recalques)."""
    r1 = resolver_1a(mod)
    pres = np.array([v for no in mod.nos for v in no.recalque], float)
    N = -r1.esforcos[:, 0]                       # tração positiva
    for it in range(max_iter):
        K, KG, F, cache = _montar(mod, N)
        Kt = K + KG
        livre = _gdl_livres(mod, K)
        d = np.zeros(len(F))
        d[~livre] = pres[~livre]                 # recalques de apoio (zero nos demais GDL presos)
        d[livre] = _resolver(Kt[np.ix_(livre, livre)], F[livre] - Kt[np.ix_(livre, ~livre)] @ d[~livre])
        esf = np.array([(k + kg) @ (T @ d[dofs]) + f for k, kg, f, T, dofs in cache])
        N_novo = -esf[:, 0]
        if np.abs(N_novo - N).max() <= tol * max(np.abs(N_novo).max(), 1.0):
            N = N_novo
            break
        N = N_novo
    R = Kt @ d - F
    R[livre] = 0.0
    n = len(mod.nos)
    return Resultados(tipo="2a-elastica", fator_carga=1.0, desloc=d.reshape(n, 6), reacoes=R.reshape(n, 6), esforcos=esf)
