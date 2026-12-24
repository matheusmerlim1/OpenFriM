"""Carga distribuída em barra rotulada com deformação por cortante no OpenSees (24/dez).

O elasticBeamColumn -release (a barra rotulada do script, com I/(1 + φ/4): opensees._ebc_rotula_cortante) condensa
as forças de engastamento da carga uniforme (eleLoad -beamUniform) pela barra SEM cortante; o solver interno e o
SAP2000 condensam pela barra de Timoshenko (ex.: reação na rótula do elemento engastado–rotulado 3/8·q·L sem
cortante, q·L·(3 + φ)/(8 + 2φ) com). A diferença Δf = f(Timoshenko) − f(sem cortante), em eixos locais, vai como
forças nodais −Tᵀ·Δf e é somada aos esforços de ponta lidos (o mesmo arranjo da carga linear, nucleo/carga_linear).
Sem rótula, sem área de cortante ou sem carga uniforme no elemento: nada muda."""
from __future__ import annotations

import numpy as np


def correcao(mod, w: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray] | None:
    """(F (n, 6) global a somar às cargas nodais, Δf (m, 12) local a somar aos esforços) ou None se não há o que
    corrigir. w = (m, 3) cargas uniformes locais (wx, wy, wz) de cada elemento (padrão: b.carga_unif)."""
    from .solver import _condensa, _fef_uniforme, _k_local, _liberados, eixos_locais
    if w is None:
        w = np.array([b.carga_unif for b in mod.barras], float).reshape(-1, 3)
    F, df, idx, algum = None, None, None, False
    for e in np.flatnonzero(np.asarray(w)[:, 1:].any(axis=1)):
        b = mod.barras[e]
        if not any(k == 0 for k in (b.lig_i.kz, b.lig_i.ky, b.lig_j.kz, b.lig_j.ky)):
            continue
        s, m = mod.secoes[b.secao - 1], mod.materiais[b.material - 1]
        if not (np.isfinite(s.Ayy) and np.isfinite(s.Azz)) or s.ysc or s.zsc:   # centro de cisalhamento: outro
            continue                                                              # elemento (opensees_cisalhamento)
        try:
            rel = _liberados(b)
        except NotImplementedError:                 # mola: a barra vai no zeroLength (sem -release)
            continue
        ni, nj = mod.no(b.ni), mod.no(b.nj)
        xi, xj = np.array([ni.x, ni.y, ni.z]), np.array([nj.x, nj.y, nj.z])
        L = float(np.linalg.norm(xj - xi))
        fe = _fef_uniforme(*w[e], L)
        _, ft = _condensa(_k_local(m.E, m.G, s.A, s.Izz, s.Iyy, s.J, L, s.Ayy, s.Azz), fe, rel)
        _, f0 = _condensa(_k_local(m.E, m.G, s.A, s.Izz, s.Iyy, s.J, L), fe, rel)
        d = ft - f0
        if not d.any():
            continue
        if not algum:
            F, df = np.zeros((len(mod.nos), 6)), np.zeros((len(mod.barras), 12))
            idx = {no.id: k for k, no in enumerate(mod.nos)}
            algum = True
        df[e] = d
        g = np.kron(np.eye(4), eixos_locais(xi, xj, b.beta)).T @ d
        F[idx[b.ni]] -= g[:6]
        F[idx[b.nj]] -= g[6:]
    return (F, df) if algum else None
