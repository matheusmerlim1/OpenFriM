"""Carga distribuída em barra rotulada com deformação por cortante no OpenSees (24/dez).

O elasticBeamColumn -release (a barra rotulada do script, com I/(1 + φ/4): opensees._ebc_rotula_cortante) condensa
as forças de engastamento da carga uniforme (eleLoad -beamUniform) pela barra SEM cortante; o solver interno e o
SAP2000 condensam pela barra de Timoshenko (ex.: reação na rótula do elemento engastado–rotulado 3/8·q·L sem
cortante, q·L·(3 + φ)/(8 + 2φ) com). A diferença Δf = f(Timoshenko) − f(sem cortante), em eixos locais, vai como
forças nodais −Tᵀ·Δf e é somada aos esforços de ponta lidos (o mesmo arranjo da carga linear, nucleo/carga_linear).
Barra com centro de cisalhamento fora do centroide (U; nucleo/opensees_cisalhamento): desde 24/dez a rótula vai num
zeroLength de rigidez nula (o -release no elemento com -jntOffset ficava 0,2–0,3 % fora do interno) e a carga no
elemento axial, sem rótula, chega certa ao nó auxiliar — nada a corrigir.
Barra com mola (zeroLength) e rótula noutro plano: a correção vale no plano rotulado se ele não tem mola (o momento
vai ao nó da estrutura pelo zeroLength rígido nesse giro). Sem rótula ou sem carga uniforme: nada muda."""
from __future__ import annotations

import numpy as np

# r38: as contas por chave (Δf) e por geometria (Tᵀ em blocos) guardadas ENTRE chamadas — as combinações de um lote
# (andaime: 40 de 2ª ordem em threads, o Python segura o GIL) repetem as mesmas barras com as mesmas cargas; a conta é
# a mesma, feita uma vez. Limitado (MAX_GUARDADOS): passou, esvazia.
MAX_GUARDADOS = 50000
_DF: dict = {}
_T: dict = {}


def _guardar(tab: dict, chave, valor):
    if len(tab) >= MAX_GUARDADOS:
        tab.clear()
    tab[chave] = valor
    return valor


def correcao(mod, w: np.ndarray | None = None, analise: str = "1a") -> tuple[np.ndarray, np.ndarray] | None:
    """(F (n, 6) global a somar às cargas nodais, Δf (m, 12) local a somar aos esforços) ou None se não há o que
    corrigir. w = (m, 3) cargas uniformes locais (wx, wy, wz) de cada elemento (padrão: b.carga_unif)."""
    from .opensees_cisalhamento import acoplados
    cc = bool(acoplados(mod, analise))
    from .solver import _condensa, _fef_uniforme, _k_local, _liberados, eixos_locais
    if w is None:
        w = np.array([b.carga_unif for b in mod.barras], float).reshape(-1, 3)
    F, df, idx, algum = None, None, None, False
    feitos = _DF                                    # mesmos dados → mesmo Δf (a mesma conta, feita uma vez)
    for e in np.flatnonzero(np.asarray(w)[:, 1:].any(axis=1)):
        b = mod.barras[e]
        if not any(k == 0 for k in (b.lig_i.kz, b.lig_i.ky, b.lig_j.kz, b.lig_j.ky)):
            continue
        s, m = mod.secoes[b.secao - 1], mod.materiais[b.material - 1]
        u = bool(s.ysc or s.zsc)
        if u and cc:                                # U: a rótula vai no zeroLength (opensees_molas, rotulas=True) e a
            continue                                # carga no elemento axial sem -release — nada a corrigir
        if u or not (np.isfinite(s.Ayy) and np.isfinite(s.Azz)):   # inelástica: o U vai como barra comum
            continue
        try:
            rel = _liberados(b)
        except NotImplementedError:                 # mola: a barra vai entre os nós do zeroLength
            rel = _rotulas_sem_mola(b)
            if rel is None:
                continue
        ni, nj = mod.no(b.ni), mod.no(b.nj)
        kg = (ni.x, ni.y, ni.z, nj.x, nj.y, nj.z, b.beta)
        geo = _T.get(kg)
        if geo is None:                             # L e Tᵀ (4 blocos) da barra: as mesmas contas de antes
            xi, xj = np.array([ni.x, ni.y, ni.z]), np.array([nj.x, nj.y, nj.z])
            geo = _guardar(_T, kg, (float(np.linalg.norm(xj - xi)),
                                    np.kron(np.eye(4), eixos_locais(xi, xj, b.beta)).T))
        L, T = geo
        chave = (m.E, m.G, s.A, s.Izz, s.Iyy, s.J, L, s.Ayy, s.Azz, s.ysc, s.zsc, s.acop, u, tuple(rel),
                 *(float(v) for v in w[e]))
        d = feitos.get(chave)
        if d is None:                               # r34: barras iguais (andaime: mesmo tubo, vão e vento) 1× só
            fe = _fef_uniforme(*w[e], L)
            _, ft = _condensa(_k_local(m.E, m.G, s.A, s.Izz, s.Iyy, s.J, L, s.Ayy, s.Azz, s.ysc, s.zsc, s.acop),
                              fe, rel)
            f0 = fe if u else _condensa(_k_local(m.E, m.G, s.A, s.Izz, s.Iyy, s.J, L), fe, rel)[1]
            d = _guardar(feitos, chave, ft - f0)
        if not d.any():
            continue
        if not algum:
            F, df = np.zeros((len(mod.nos), 6)), np.zeros((len(mod.barras), 12))
            idx = {no.id: k for k, no in enumerate(mod.nos)}
            algum = True
        df[e] = d
        g = T @ d
        F[idx[b.ni]] -= g[:6]
        F[idx[b.nj]] -= g[6:]
    return (F, df) if algum else None


def _rotulas_sem_mola(b) -> list[int] | None:
    """GDL rotulados (k = 0) da barra com mola, se nenhum plano rotulado tem mola (senão None: sem correção)."""
    import math
    rel = []
    for gdl, (ki, kj) in ((5, (b.lig_i.kz, b.lig_j.kz)), (4, (b.lig_i.ky, b.lig_j.ky))):
        if 0 not in (ki, kj):
            continue
        if any(0 < k < math.inf for k in (ki, kj)):
            return None
        rel += [o + gdl for o, k in ((0, ki), (6, kj)) if k == 0]
    return sorted(rel) or None
