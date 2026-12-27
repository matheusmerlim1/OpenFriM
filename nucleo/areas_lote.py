"""Rigidez das cascas em lote (numpy, todos os elementos de uma vez): a mesma conta de areas._k_casca — plano local
(Newell), membrana Q4 com modos incompatíveis condensados, placa MITC4, giro normal (drilling) e a rotação para os
eixos globais — feita por ponto de Gauss para a pilha de elementos, em vez de um elemento por vez (rodada 5 de tempo,
23/dez: laje de 3 600 cascas, 1ª montagem 3,0 → ~0,2 s). Diferença para o laço: só arredondamento (~1e-15).

Só quadriláteros de 4 nós distintos entram no lote; triângulos (nó repetido) e elementos sem superfície seguem pela
conta de um por vez (areas.k_casca), que é a referência dos testes."""
from __future__ import annotations

import numpy as np

from . import areas as AR
from .casca_formulacao import especial as CF_especial

_DN = {rs: AR._dN(*rs) for rs in AR._GAUSS + [(0.0, 0.0), (0.0, 1.0), (0.0, -1.0), (-1.0, 0.0), (1.0, 0.0)]}
BLOCO = 4000                  # elementos por lote guardado (cabe com folga no cache de 12 000 rigidezes)
_NN = {rs: AR._N(*rs) for rs in ((0.0, 1.0), (0.0, -1.0), (-1.0, 0.0), (1.0, 0.0))}


def _local(P: np.ndarray):
    """(xy (m, 4, 2), R (m, 3, 3)) — areas._local_calc em lote (quadriláteros de nós distintos). None onde o plano
    não existe (normal nula): esses vão pela conta de um por vez."""
    c = P.mean(axis=1)
    n = np.zeros((len(P), 3))
    for k in range(4):
        n += np.cross(P[:, k] - c, P[:, (k + 1) % 4] - c)
    nn = np.linalg.norm(n, axis=1)
    ok = nn >= 1e-12
    e3 = n / np.where(ok, nn, 1.0)[:, None]
    e1 = P[:, 1] - P[:, 0]
    e1 = e1 - np.einsum("mi,mi->m", e1, e3)[:, None] * e3
    e1 = e1 / np.linalg.norm(e1, axis=1)[:, None]
    R = np.stack([e1, np.cross(e3, e1), e3], axis=1)
    xy = np.einsum("mki,mji->mkj", P - c[:, None, :], R[:, :2])
    return xy, R, ok


def _jac(xy, rs):
    dn = _DN[rs]
    J = np.einsum("ak,mkb->mab", dn, xy)
    det = J[:, 0, 0] * J[:, 1, 1] - J[:, 0, 1] * J[:, 1, 0]
    return J, det, np.linalg.solve(J, np.broadcast_to(dn, (len(xy), 2, 4)))


def _D(E, nu, f):
    return f * E / (1 - nu * nu) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])


def _membrana(xy, E, nu, t):
    m = len(xy)
    D = _D(E, nu, t)
    J0, det0, _ = _jac(xy, (0.0, 0.0))
    J0i = np.linalg.inv(J0)
    Kcc, Kci, Kii = np.zeros((m, 8, 8)), np.zeros((m, 8, 4)), np.zeros((m, 4, 4))
    for r, s in AR._GAUSS:
        _, det, dx = _jac(xy, (r, s))
        B = np.zeros((m, 3, 8))
        B[:, 0, 0::2], B[:, 1, 1::2] = dx[:, 0], dx[:, 1]
        B[:, 2, 0::2], B[:, 2, 1::2] = dx[:, 1], dx[:, 0]
        dP = J0i @ np.array([[-2 * r, 0.0], [0.0, -2 * s]]) * (det0 / det)[:, None, None]
        Bi = np.zeros((m, 3, 4))
        Bi[:, 0, 0::2], Bi[:, 1, 1::2] = dP[:, 0], dP[:, 1]
        Bi[:, 2, 0::2], Bi[:, 2, 1::2] = dP[:, 1], dP[:, 0]
        BtD = np.swapaxes(B, 1, 2) @ D
        Kcc += BtD @ B * det[:, None, None]
        Kci += BtD @ Bi * det[:, None, None]
        Kii += np.swapaxes(Bi, 1, 2) @ D @ Bi * det[:, None, None]
    return Kcc - Kci @ np.linalg.solve(Kii, np.swapaxes(Kci, 1, 2))


def _gamas(xy, rs, a):
    dn, n = _DN[rs], _NN[rs]
    J = np.einsum("ak,mkb->mab", dn, xy)
    out = np.zeros((len(xy), 12))
    out[:, 0::3] = dn[a]
    out[:, 2::3] = J[:, a, 0:1] * n
    out[:, 1::3] = -J[:, a, 1:2] * n
    return out


def _placa(xy, E, nu, t):
    m = len(xy)
    Db = _D(E, nu, t ** 3 / 12)
    Ds = AR.KAPPA * E / (2 * (1 + nu)) * t * np.eye(2)
    gA, gC = _gamas(xy, (0.0, 1.0), 0), _gamas(xy, (0.0, -1.0), 0)
    gB, gD = _gamas(xy, (-1.0, 0.0), 1), _gamas(xy, (1.0, 0.0), 1)
    K = np.zeros((m, 12, 12))
    for r, s in AR._GAUSS:
        J, det, dx = _jac(xy, (r, s))
        Bb = np.zeros((m, 3, 12))
        Bb[:, 0, 2::3] = dx[:, 0]
        Bb[:, 1, 1::3] = -dx[:, 1]
        Bb[:, 2, 2::3] = dx[:, 1]
        Bb[:, 2, 1::3] = -dx[:, 0]
        gcov = np.stack([0.5 * (1 + s) * gA + 0.5 * (1 - s) * gC, 0.5 * (1 + r) * gD + 0.5 * (1 - r) * gB], axis=1)
        Bs = np.linalg.solve(J, gcov)
        K += (np.swapaxes(Bb, 1, 2) @ Db @ Bb + np.swapaxes(Bs, 1, 2) @ Ds @ Bs) * det[:, None, None]
    return K


_MEM = np.array([6 * k + d for k in range(4) for d in (0, 1)])
_PLA = np.array([6 * k + d for k in range(4) for d in (2, 3, 4)])


def _k_lote(xy, R, E, nu, t, tipo):
    m = len(xy)
    K = np.zeros((m, 24, 24))
    if tipo in ("membrana", "casca"):
        K[:, _MEM[:, None], _MEM[None, :]] += _membrana(xy, E, nu, t)
    if tipo in ("placa", "casca"):
        K[:, _PLA[:, None], _PLA[None, :]] += _placa(xy, E, nu, t)
    _, det0, _ = _jac(xy, (0.0, 0.0))
    A = np.abs(det0) * 4
    for k in range(4):
        K[:, 6 * k + 5, 6 * k + 5] += AR.DRILL * E * t * A
    if tipo == "membrana":
        for k in range(4):
            for d in (2, 3, 4):
                K[:, 6 * k + d, 6 * k + d] += AR._AE.FORA * E * t * A * (1 if d > 2 else 1 / A)
    if tipo == "placa":
        for k in range(4):
            for d in (0, 1):
                K[:, 6 * k + d, 6 * k + d] += AR.DRILL * E * t
    Kb = K.reshape(m, 8, 3, 8, 3)                       # blocos 3 × 3: Rᵀ·K·R em cada um (T = diag(R, …, R))
    return np.einsum("mji,mpjqk,mkl->mpiql", R, Kb, R, optimize=True).reshape(m, 24, 24)


def k_cascas(xyz: np.ndarray, E: float, nu: float, t: float, tipo: str = "casca") -> list:
    """[k 24 × 24 global] de cada elemento de xyz (m, 4, 3), com as mesmas propriedades — guardadas em areas
    (_RIGIDEZES, _LOCAIS) pela mesma chave de areas.k_casca; as já guardadas não são refeitas. Cópias."""
    P = np.ascontiguousarray(xyz, float)
    E, nu, t = float(E), float(nu), float(t)
    out = []
    for i0 in range(0, len(P), BLOCO):      # r52: em blocos — o cache (12 000) não perde as do começo antes da cópia
        _guardar(P[i0:i0 + BLOCO], E, nu, t, tipo)
        out += [AR.k_casca(P[i], E, nu, t, tipo) for i in range(i0, min(i0 + BLOCO, len(P)))]
    return out


def _guardar(P: np.ndarray, E: float, nu: float, t: float, tipo: str) -> None:
    """Calcula em lote e guarda (areas._RIGIDEZES/_LOCAIS) as rigidezes de P (m, 4, 3) que ainda não estão lá."""
    chaves = [(p.tobytes(), p.shape, E, nu, t, tipo) for p in P]
    out = [AR._RIGIDEZES.d.get(ch) for ch in chaves]
    novos = [i for i, k in enumerate(out) if k is None]
    quad = [i for i in novos if len({P[i, k].tobytes() for k in range(4)}) == 4]
    if quad:
        xy, R, ok = _local(P[quad])
        sel = np.flatnonzero(ok)
        if len(sel):
            Ks = _k_lote(xy[sel], R[sel], E, nu, t, tipo)
            for j, k in zip(sel, Ks):
                i = quad[j]
                AR._RIGIDEZES.obter(chaves[i], lambda k=k: k)
                AR._LOCAIS.obter(P[i].tobytes() + str(P[i].shape).encode(),
                                 lambda j=j: AR._so_leitura(xy[j].copy(), R[j].copy()))


def k_cascas_modelo(mod, cascas: list) -> list:
    """k global de cada casca de mod (lista de dicts com nos, E, nu, t, tipo), em lote por propriedades."""
    X = np.array([[n.x, n.y, n.z] for n in mod.nos], float)
    out = [None] * len(cascas)
    grupos: dict = {}
    for i, c in enumerate(cascas):
        if len(c["nos"]) == 4 and not CF_especial(c):                   # casca_formulacao
            grupos.setdefault((float(c["E"]), float(c["nu"]), float(c["t"]), c["tipo"]), []).append(i)
    for (E, nu, t, tipo), idx in grupos.items():
        P = X[np.array([[n - 1 for n in cascas[i]["nos"]] for i in idx])]
        for i, k in zip(idx, k_cascas(P, E, nu, t, tipo)):
            out[i] = k
    resto = [i for i in range(len(cascas)) if out[i] is None]
    for i0 in range(0, len(resto), BLOCO):
        _guardar_especiais(X, cascas, resto[i0:i0 + BLOCO])
        _giros(X, cascas, resto[i0:i0 + BLOCO], out)
        for i in resto[i0:i0 + BLOCO]:
            if out[i] is not None:
                continue
            c = cascas[i]
            xyz = X[[n - 1 for n in c["nos"]]]
            if CF_especial(c):
                from .casca_formulacao import k_elemento
                out[i] = k_elemento(xyz, c)
            else:
                out[i] = AR.k_casca(xyz, c["E"], c["nu"], c["t"], c["tipo"])
    return out


def _guardar_especiais(X: np.ndarray, cascas: list, idx: list) -> None:
    """r52: giro relativo/deslocamento (casca_formulacao.k_elemento) partem de areas.k_casca — a desses elementos é
    feita em pilha (nucleo/areas_pilha: bit a bit a de um por vez; o giro relativo quase cancela a mola do giro e
    ampliava a diferença do einsum para ~1e-8) e guardada antes; a Fina troca a placa e não usa a guardada."""
    from . import areas_pilha as AP
    pre: dict = {}
    for i in idx:
        c = cascas[i]
        if len(c["nos"]) == 4 and not ((c.get("fina") or c.get("dkq")) and c["tipo"] in ("placa", "casca")):
            pre.setdefault((float(c["E"]), float(c["nu"]), float(c["t"]), c["tipo"]), []).append(i)
    for (E, nu, t, tipo), ids in pre.items():
        P = np.ascontiguousarray(X[np.array([cascas[i]["nos"] for i in ids]) - 1])
        chaves = [(p.tobytes(), p.shape, E, nu, t, tipo) for p in P]
        novos = [i for i, ch in enumerate(chaves) if ch not in AR._RIGIDEZES.d]
        if not novos:
            continue
        K, xy, R, ok = AP.k_pilha(P[novos], E, nu, t, tipo)
        for j, i in enumerate(np.asarray(novos)[ok]):
            AR._RIGIDEZES.obter(chaves[i], lambda j=j: K[j])
            AR._LOCAIS.obter(P[i].tobytes() + str(P[i].shape).encode(),
                             lambda j=j: AR._so_leitura(xy[j].copy(), R[j].copy()))


def _giros(X: np.ndarray, cascas: list, idx: list, out: list) -> None:
    """r52: k_elemento das cascas só com giro relativo (sem Fina nem deslocamento), em pilha
    (casca_formulacao.giro_pilha) sobre a k e o plano guardados — bit a bit a conta de um por vez."""
    from .casca_formulacao import giro_pilha
    grupos: dict = {}
    for i in idx:
        c = cascas[i]
        if (len(c["nos"]) == 4 and c.get("giro") and not (c.get("fina") or c.get("exc") or c.get("dkq"))
                and c["tipo"] in ("membrana", "casca")):
            grupos.setdefault((float(c["E"]), float(c["nu"]), float(c["t"]), c["tipo"], bool(c.get("mod"))),
                              []).append(i)
    from .casca_formulacao import mods_locais
    for (E, nu, t, tipo, com_mod), todos in grupos.items():
        for j0 in range(0, len(todos), 1000):           # pilhas de 1 000: ~5 MB por matriz da conta
            ids = todos[j0:j0 + 1000]
            P = np.ascontiguousarray(X[np.array([cascas[i]["nos"] for i in ids]) - 1])
            K = np.array([AR.k_casca(p, E, nu, t, tipo) for p in P])
            loc = [AR._local(p) for p in P]
            R = np.array([b for _, b in loc])
            mod = mods_locais([cascas[i].get("mod") for i in ids], R) if com_mod else None    # erros-35
            Kg = giro_pilha(K, np.array([a for a, _ in loc]), R, E, nu, t, mod)
            for j, i in enumerate(ids):
                out[i] = Kg[j]
