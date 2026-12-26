"""Carga distribuída LINEAR (triangular/trapezoidal) em cada elemento da malha (20/dez).

Antes a carga de cada elemento era a média uniforme dos trechos: a resultante saía certa, mas não o ponto de
aplicação — momentos de engaste, reações e redistribuição ficavam errados (viga biengastada de 3 m com carga
triangular: 30,41/44,59 kN·m contra 30,0/45,0 do SAP2000; tubo 4" do galpão 2 % abaixo em M3).

Agora cada elemento leva a carga como w(ξ) = w̄ + Δw·(ξ − ½), ξ = s/L: w̄ = carga_unif (média, a conta de sempre) e
Δw = carga_var (valor na ponta j − valor na ponta i, eixos locais). A parte Δw tem resultante nula; as forças de
engastamento perfeito dela (fef_var) somam-se às da parte uniforme, nos esforços de ponta e nas cargas nodais
equivalentes. Carga uniforme: Δw = 0 exatamente — nada muda.

Motores: o interno soma fef_var no vetor de cargas (solver/solver_lote); OpenSees e Code_Aster recebem a parte Δw
como forças nodais equivalentes (nodais_equivalentes) e os esforços de ponta deles são acrescidos de fef_var
(corrigir_esforcos) — o mesmo resultado do interno; o PyNite tem a carga linear nativa (w1, w2)."""
from __future__ import annotations

import numpy as np


def fef_var(dw: np.ndarray, L: np.ndarray, phy=0.0, phz=0.0) -> np.ndarray:
    """(m, 12) forças de engastamento perfeito da parte Δw·(ξ − ½) — mesma convenção de solver._fef_uniforme (forças
    sobre o elemento, soma-se a k·u). Engaste exato da viga de Timoshenko (φ = 12EI/(G·As·L²)): momento
    Δw·L²/(120·(1+φ)), cortante Δw·L·(1/10 + φ/12)/(1+φ); axial ±Δwx·L/12. φ = 0: Euler (q·L²/30 e q·L²/20 com a
    triangular 0 → q, somada à média q/2)."""
    dw = np.asarray(dw, float).reshape(-1, 3)
    L = np.asarray(L, float).reshape(-1)
    phy = np.broadcast_to(np.asarray(phy, float), L.shape)
    phz = np.broadcast_to(np.asarray(phz, float), L.shape)
    f = np.zeros((len(L), 12))
    ax = dw[:, 0] * L / 12
    f[:, 0], f[:, 6] = ax, -ax
    vy = dw[:, 1] * L * (0.1 + phy / 12) / (1 + phy)
    my = dw[:, 1] * L ** 2 / (120 * (1 + phy))
    f[:, 1], f[:, 7], f[:, 5], f[:, 11] = vy, -vy, my, my
    vz = dw[:, 2] * L * (0.1 + phz / 12) / (1 + phz)
    mz = dw[:, 2] * L ** 2 / (120 * (1 + phz))
    f[:, 2], f[:, 8], f[:, 4], f[:, 10] = vz, -vz, -mz, -mz
    return f


def phi(E, G, I, Ac, L):
    """φ = 12·E·I/(G·As·L²) (0 sem área de cortante) — o mesmo de solver._k_local."""
    E, G, I, Ac, L = (np.asarray(v, float) for v in (E, G, I, Ac, L))
    ok = np.isfinite(Ac) & (Ac > 0)
    return np.where(ok, 12 * E * I / (G * np.where(ok, Ac, 1.0) * L ** 2), 0.0)


def variacao_trapezios(trechos, a: float, c: float) -> float:
    """Δ = q(c) − q(a) da reta que tem o mesmo 1º momento, em [a, c], da soma de trechos lineares (t0, t1, q0, q1):
    Δ = 12·∫ q·(ξ − ½) dξ. Trecho linear que cobre o elemento todo: Δ = q(c) − q(a) exato; constante: 0,0 exato."""
    h = c - a
    tot = 0.0
    for t0, t1, q0, q1 in trechos:
        lo, hi = max(a, t0), min(c, t1)
        if hi <= lo:
            continue
        qq = (lambda s: q0 + (q1 - q0) * (s - t0) / (t1 - t0)) if t1 > t0 else (lambda s: q0)
        qa, qb = qq(lo), qq(hi)
        wa, wb = (lo - a) / h - 0.5, (hi - a) / h - 0.5
        tot += (hi - lo) / 6 * (2 * qa * wa + qa * wb + qb * wa + 2 * qb * wb)
    return 12 * tot / h


def variacoes_lote(a: np.ndarray, c: np.ndarray, tr: np.ndarray, nt: np.ndarray) -> np.ndarray:
    """variacao_trapezios em lote: a, c (k); tr (k, T, 4) trechos (t0, t1, q0, q1) com nt (k) válidos cada."""
    tot = np.zeros(len(a))
    h = c - a
    with np.errstate(divide="ignore", invalid="ignore"):
        for u in range(tr.shape[1]):
            t0, t1, q0, q1 = tr[:, u, 0], tr[:, u, 1], tr[:, u, 2], tr[:, u, 3]
            lo, hi = np.maximum(a, t0), np.minimum(c, t1)
            inc = t1 > t0
            qa = np.where(inc, q0 + (q1 - q0) * (lo - t0) / (t1 - t0), q0)
            qb = np.where(inc, q0 + (q1 - q0) * (hi - t0) / (t1 - t0), q0)
            wa, wb = (lo - a) / h - 0.5, (hi - a) / h - 0.5
            ok = (hi > lo) & (u < nt)
            tot = tot + np.where(ok, (hi - lo) / 6 * (2 * qa * wa + qa * wb + qb * wa + 2 * qb * wb), 0.0)
        return 12 * tot / h


def tem(mod) -> bool:
    """Alguma barra da malha com carga linear?"""
    return any(any(getattr(b, "carga_var", (0.0, 0.0, 0.0))) for b in mod.barras)


def matriz(mod) -> np.ndarray:
    """(m, 3) Δw de cada elemento (carga_var)."""
    return np.array([getattr(b, "carga_var", (0.0, 0.0, 0.0)) for b in mod.barras], float).reshape(-1, 3)


def nodais_equivalentes(mod, dw: np.ndarray | None = None, aux: dict | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(F (n, 6) global, f (m, 12) local) da parte Δw de cada elemento: f = fef_var condensada pelas rótulas
    (solver._condensa, como na carga uniforme do interno) e F = −Tᵀ·f somada nos nós — as cargas nodais
    equivalentes para os motores externos (OpenSees, Code_Aster). Ligação semirrígida (mola): sem condensação (a
    mola fica entre o nó auxiliar e o nó da malha); com aux (dict) a parte da ponta com mola vai em
    aux[(id da barra, 0/1)], para o nó auxiliar (erros-17: no nó da malha o momento de engaste não passava pela
    mola); sem aux, no nó da malha (Code_Aster, sem molas de ponta). dw: (m, 3) ou carga_var."""
    from .solver import _condensa, _k_local, eixos_locais
    from .temperatura_barra import espalhar
    dw = matriz(mod) if dw is None else np.asarray(dw, float).reshape(-1, 3)
    F = np.zeros((len(mod.nos), 6))
    f = np.zeros((len(mod.barras), 12))
    idx = {no.id: k for k, no in enumerate(mod.nos)}
    for e in np.flatnonzero(dw.any(axis=1)):
        b = mod.barras[e]
        s, m = mod.secoes[b.secao - 1], mod.materiais[b.material - 1]
        ni, nj = mod.no(b.ni), mod.no(b.nj)
        xi, xj = np.array([ni.x, ni.y, ni.z]), np.array([nj.x, nj.y, nj.z])
        L = float(np.linalg.norm(xj - xi))
        fe = fef_var(dw[e], L, phi(m.E, m.G, s.Izz, s.Ayy, L), phi(m.E, m.G, s.Iyy, s.Azz, L))[0]
        rel = [base + g for base, lig in ((0, b.lig_i), (6, b.lig_j)) for g, k in ((5, lig.kz), (4, lig.ky))
               if k == 0]
        if rel:
            k = _k_local(m.E, m.G, s.A, s.Izz, s.Iyy, s.J, L, s.Ayy, s.Azz, s.ysc, s.zsc, s.acop)
            _, fe = _condensa(k, fe, rel)
        f[e] = fe
        R = eixos_locais(xi, xj, b.beta)
        g = np.kron(np.eye(4), R).T @ fe
        espalhar(F, idx, b, g, aux)
    return F, f


def corrigir_esforcos(passos: list, f: np.ndarray) -> None:
    """Esforços de ponta dos motores externos (carga Δw aplicada nos nós) + fef_var × fator de carga do passo."""
    if not f.any():
        return
    for r in passos:
        if getattr(r, "esforcos", None) is None or len(r.esforcos) != len(f):
            continue
        lam = r.fator_carga if r.fator_carga is not None else 1.0
        r.esforcos = np.asarray(r.esforcos, float) + lam * f
