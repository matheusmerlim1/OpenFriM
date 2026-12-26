"""KL pela flambagem global em lote (rodada 29 de tempo, 24/dez): a escolha da combinação que governa cada barra
pelas razões numpy de nucleo.normas.lote, em vez de chamar a verificar_barra da norma para cada barra × combinação.

Como em nucleo.normas.lote, o lote só ESCOLHE a combinação (a 1ª com a maior razão > 0, como o `if r.razao >
melhor.razao` do laço de kl_global.verificar); o Resultado sai da própria verificar_barra chamada só com as estações
dessa combinação e a Secao com os k dela — a mesma conta de antes. A Secao com os k da flambagem global muda a cada
barra × combinação comprimida, então a linha do lote (preparar da norma) é feita para cada uma delas; barra tracionada
ou sem λ usa a linha da seção sem k (uma por seção, material e comprimento). Barra sem lote na norma (preparar dá None
ou levanta erro) segue pelo laço de antes, inteira."""
from __future__ import annotations

import math

import numpy as np


def _com_k(sec, k: dict):
    """dataclasses.replace(sec, kx=…, ky=…, kz=…) sem o __init__ (a Secao não tem __post_init__): ~10× mais rápido."""
    s = object.__new__(type(sec))
    s.__dict__.update(sec.__dict__)
    s.kx, s.ky, s.kz = k["kx"], k["ky"], k["kz"]
    return s


def _preparar(preparar, sec, E, nu, Fy, L, metodo, opc):
    try:
        return preparar(sec, E, nu, Fy, L, metodo, **opc)
    except Exception:  # noqa: BLE001 — a barra vai pela norma inteira, que levanta o mesmo erro
        return None


def _linha(p, cd, s):
    """Linha do lote da barra (segmento s) na combinação cd; None = sem lote (barra pela norma inteira)."""
    if p is None:
        return None
    lin, f = p
    if f is None:
        return lin
    if isinstance(lin, dict):                        # linha por chave da combinação (acréscimo de 1/3)
        return lin.get(f(cd.nome))
    k, j = int(cd.ini[s]), int(cd.fim[s])
    if getattr(f, "m2", False):                      # ASD 89: Cm por eixo (precisa do M2 das pontas)
        return f(cd.nome, cd.xs[k:j], cd.M3[k:j], cd.M2[k:j], seg=(cd, s))
    return f(cd.nome, cd.xs[k:j], cd.M3[k:j])


def escolher(preparar, razoes, itens: list, dados: list, metodo, opc: dict, lams: dict, lz, fatores, lam_de):
    """(combinação vencedora de cada item (−1 = nenhuma razão > 0), k dela (None), barras pela norma inteira)."""
    n = len(itens)
    pos = {f: i for i, (*_, f) in enumerate(itens)}
    base, feitos = [], {}
    for sec, E, nu, Fy, L, f in itens:
        chave = (id(sec), E, nu, Fy, L)
        if chave not in feitos:
            feitos[chave] = _preparar(preparar, sec, E, nu, Fy, L, metodo, opc)
        base.append(feitos[chave])
    inteira = np.array([p is None for p in base], bool)
    melhor, venc, kv = np.zeros(n), np.full(n, -1), [None] * n
    ncol = None
    for ci, cd in enumerate(dados):
        if not len(cd.frames):
            continue
        N = np.maximum.reduceat(-cd.P, cd.ini).tolist()      # maior compressão de cada barra (o max do laço)
        lam_c = lams.get(cd.nome)
        linhas, ks, its = [], [], []
        for s, f in enumerate(cd.frames):
            i = pos.get(f)
            if i is None or inteira[i] or cd.pos[f] != s:     # (barra repetida: o segmento de cd.pos)
                linhas.append(None)
                ks.append(None)
                its.append(-1)
                continue
            sec, E, nu, Fy, L, _ = itens[i]
            lam, extra = lam_de(lam_c, f)
            k = fatores(sec, E, L, lam, N[s], lz)
            if k is None:
                p = base[i]
            else:
                if extra:
                    k.update(extra)
                p = _preparar(preparar, _com_k(sec, k), E, nu, Fy, L, metodo, opc)
            lin = _linha(p, cd, s)
            if lin is None:
                inteira[i] = True
            linhas.append(lin)
            ks.append(k)
            its.append(i)
        tam = {len(x) for x in linhas if x is not None}
        if not tam:
            continue
        if len(tam) > 1 or (ncol is not None and tam != {ncol}):
            return None                              # linhas de tamanhos diferentes: o laço de antes, inteiro
        ncol = next(iter(tam))
        nan = (math.nan,) * ncol
        tab = np.array([nan if x is None else x for x in linhas], float)
        from .lote import razoes_estacoes
        smax = np.maximum.reduceat(razoes_estacoes(cd, tab[cd.seg].T, razoes), cd.ini)
        for s in np.flatnonzero(smax > -np.inf).tolist():
            i = its[s]
            if i >= 0 and not inteira[i] and smax[s] > melhor[i]:
                melhor[i], venc[i], kv[i] = smax[s], ci, ks[s]
    return venc, kv, inteira
