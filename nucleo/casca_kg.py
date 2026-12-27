"""Rigidez geométrica (KG) das cascas pelas tensões de membrana da 1ª ordem (casca-3, 27/dez) — flambagem linear
e 2ª ordem (P-Delta iterado) com cascas, como o SOLIDWORKS/SAP2000 fazem com o elemento de casca.

Formulação padrão de placa/casca (Cook, Malkus & Plesha, "Concepts and Applications of FEA", cap. de estabilidade;
Zienkiewicz & Taylor, vol. 2): o trabalho das forças de membrana Nx, Ny, Nxy (N/mm, tração +) nos gradientes dos
deslocamentos dá, para cada componente de translação (u, v, w),

    KG_ab = ∫ [∂N_a/∂x  ∂N_a/∂y] · [[Nx, Nxy], [Nxy, Ny]] · [∂N_b/∂x  ∂N_b/∂y]ᵀ dA

(funções bilineares do quadrilátero, 2 × 2 pontos de Gauss). A mesma matriz escalar vale para as três translações
— KG ⊗ I₃ não depende do sistema de eixos — e os giros não entram. O termo de w dá a flambagem de placa (σcr =
k·π²E/(12(1−ν²))·(t/b)²); os de u e v dão a flambagem das paredes no próprio plano (coluna, flambagem lateral com
torção de viga em cascas). As forças de membrana são as do centro de cada elemento (Q4 compatível, como as tensões
de nucleo/casca_tensoes), vezes a espessura; tipo "placa" não tem membrana (sem KG). Tudo esparso (CSR), em lote."""
from __future__ import annotations

import numpy as np


def _locais(P: np.ndarray):
    """(xy (m, 4, 2), R (m, 3, 3)) de cada elemento (areas_pilha.local; os degenerados pela conta de um por vez)."""
    from . import areas_elemento as AE
    from . import areas_pilha as AP
    xy, R, ok = AP.local(P)
    for i in np.flatnonzero(~ok).tolist():
        xy[i], R[i] = AE._local_calc(P[i])
    return xy, R


def _dx(xy: np.ndarray, r: float, s: float):
    """(dN/dx (m, 2, 4), det J (m,)) num ponto (r, s); jacobiano singular (nó repetido no ponto) → 0."""
    from . import areas_elemento as AE
    dn = AE._dN(r, s)
    J = dn @ xy
    det = np.linalg.det(J)
    ok = np.abs(det) > 1e-12 * np.maximum(np.abs(J).max(axis=(1, 2)) ** 2, 1e-300)
    out = np.zeros((len(xy), 2, 4))
    if ok.any():
        out[ok] = np.linalg.solve(J[ok], np.broadcast_to(dn, (int(ok.sum()), 2, 4)))
    return out, np.where(ok, det, 0.0)


def forcas_membrana(X: np.ndarray, cascas: list, desloc, e0=None) -> np.ndarray:
    """(m, 3) Nx, Ny, Nxy (N/mm, tração +) no centro de cada casca, nos eixos locais (areas_pilha.local). Erros-36:
    com os modificadores de membrana da área (c["mod"]) N = D_modificada·ε e com temperatura (e0 = α·ΔT de cada
    casca) N = D·(ε − e0·[1, 1, 0]) — antes a placa com f11 = 0,5 flambava com a metade do λ do SAP2000 e a que
    dilatava livre ganhava tração falsa (bateria_sap_erros36 flamb_mod / flamb_temp)."""
    m = len(cascas)
    out = np.zeros((m, 3))
    idx = [i for i, c in enumerate(cascas) if c["tipo"] in ("membrana", "casca") and len(c["nos"]) == 4]
    if not idx:
        return out
    idx = np.asarray(idx)
    nos = np.array([cascas[i]["nos"] for i in idx]) - 1
    P = np.ascontiguousarray(X[nos])
    d = np.asarray(desloc, float).reshape(-1, 6)[nos][:, :, :3]          # (k, 4, 3)
    xy, R = _locais(P)
    ul = np.einsum("kij,knj->kni", R, d)                                 # translações nos eixos locais
    dx, _ = _dx(xy, 0.0, 0.0)
    ex = np.einsum("kn,kn->k", dx[:, 0], ul[:, :, 0])
    ey = np.einsum("kn,kn->k", dx[:, 1], ul[:, :, 1])
    gxy = np.einsum("kn,kn->k", dx[:, 1], ul[:, :, 0]) + np.einsum("kn,kn->k", dx[:, 0], ul[:, :, 1])
    E = np.array([float(cascas[i]["E"]) for i in idx])
    nu = np.array([float(cascas[i]["nu"]) for i in idx])
    t = np.array([float(cascas[i]["t"]) for i in idx])
    c = E * t / (1 - nu * nu)
    out[idx, 0] = c * (ex + nu * ey)
    out[idx, 1] = c * (nu * ex + ey)
    out[idx, 2] = c * (1 - nu) / 2 * gxy
    e0 = None if e0 is None else np.asarray(e0, float)[idx]
    if e0 is not None and e0.any():
        out[idx, :2] -= (c * (1 + nu) * e0)[:, None]
    esp = [k for k, i in enumerate(idx.tolist()) if cascas[i].get("mod")]
    if esp:
        from .casca_formulacao import mods_locais
        from .casca_giro import d_modificada
        k = np.asarray(esp)
        for j, i in enumerate(idx[k].tolist()):
            mo = mods_locais([cascas[i]["mod"]], R[k[j]][None])
            D = d_modificada(float(E[k[j]]), float(nu[k[j]]), float(t[k[j]]), mo)[0][0]
            eps = np.array([ex[k[j]], ey[k[j]], gxy[k[j]]])
            if e0 is not None:
                eps[:2] -= e0[k[j]]
            out[i] = D @ eps
    return out


def kg_escalar(xy: np.ndarray, Nm: np.ndarray) -> np.ndarray:
    """(m, 4, 4) ∫ ∇Nᵀ S ∇N dA de cada elemento (S = [[Nx, Nxy], [Nxy, Ny]])."""
    from . import areas_elemento as AE
    S = np.empty((len(xy), 2, 2))
    S[:, 0, 0], S[:, 1, 1] = Nm[:, 0], Nm[:, 1]
    S[:, 0, 1] = S[:, 1, 0] = Nm[:, 2]
    k = np.zeros((len(xy), 4, 4))
    for r, s in AE._GAUSS:
        dx, det = _dx(xy, r, s)
        k += dx.transpose(0, 2, 1) @ S @ dx * det[:, None, None]
    return k


def kg_cascas(mod, desloc, ndof: int | None = None):
    """KG (CSR ndof × ndof) das cascas de mod com os deslocamentos da 1ª ordem (n_nós, 6); None sem casca."""
    from scipy.sparse import coo_matrix
    cascas = getattr(mod, "cascas", None) or []
    if not cascas or desloc is None:
        return None
    ndof = 6 * len(mod.nos) if ndof is None else ndof
    X = np.array([[n.x, n.y, n.z] for n in mod.nos], float)
    Nm = forcas_membrana(X, cascas, desloc, getattr(mod, "casca_e0", None))
    ativos = np.flatnonzero(np.abs(Nm).max(axis=1) > 0)
    if not ativos.size:
        return coo_matrix((ndof, ndof)).tocsr()
    nos = np.array([cascas[i]["nos"] for i in ativos]) - 1
    xy, _ = _locais(np.ascontiguousarray(X[nos]))
    k = kg_escalar(xy, Nm[ativos])                                       # (m, 4, 4)
    a = np.repeat(nos, 4, axis=1)                                        # nó da linha (m, 16)
    b = np.tile(nos, (1, 4))
    v = k.reshape(len(ativos), 16)
    I = (6 * a[:, :, None] + np.arange(3)).ravel()                       # ⊗ I₃: mesma componente de translação
    J = (6 * b[:, :, None] + np.arange(3)).ravel()
    V = np.repeat(v[:, :, None], 3, axis=2).ravel()
    return coo_matrix((V, (I, J)), shape=(ndof, ndof)).tocsr()


def tem(mod) -> bool:
    """O modelo tem casca com membrana (KG possível)?"""
    return any(c["tipo"] in ("membrana", "casca") for c in getattr(mod, "cascas", None) or [])
