"""Cargas dos trechos das barras na montagem completa da malha (nucleo.sap.mastan) em lote (rodada 5 de tempo,
23/dez): a média e a variação de cada trecho (mastan_cargas.carga_trecho / variacao_trecho, ~37 mil trechos × 2 no
andaime de 8 272 barras, uma chamada Python por trecho) saem de uma vez pelas versões em lote da malha leve
(_medias, carga_linear.variacoes_lote — as mesmas contas); a soma das entradas da barra fica na mesma ordem e os
eixos (R·(S·q)) por trecho, como antes. Mesmo resultado bit a bit (testes/test_tempo_cargas_barras.py).

As forças pontuais e a deformação imposta seguem por mastan_cargas.aplicar_barra (mesma ordem, barra a barra)."""
from __future__ import annotations

import numpy as np

from nucleo.sap.constantes import SAP_PARA_MASTAN


def aplicar_barras(mod, pend: list, cg: dict) -> None:
    """mastan_cargas.aplicar_barra de cada (f, ids, R, cortes, nos_b) de pend, na ordem."""
    from nucleo.carga_linear import variacoes_lote
    from nucleo.sap import mastan_cargas as MC
    from nucleo.sap.curvatura_linear import rigidos, temperaturas
    from nucleo.sap.malha_leve import _medias
    A, C, TR, NT, onde = [], [], [], [], []
    for p, (f, ids, R, cortes, nos_b) in enumerate(pend):
        lst = cg["barra"].get(f, [])
        a, c = cortes[:-1], cortes[1:]
        for e, (_, tr) in enumerate(lst):
            onde.append((p, e, len(A)))
            A += a
            C += c
            TR += [tr] * len(a)
            NT += [len(tr)] * len(a)
    med = var = None
    if A:
        T = max(max(NT), 1)
        tra = np.zeros((len(A), T, 4))
        for k, tr in enumerate(TR):
            if tr:
                tra[k, :len(tr)] = tr
        A, C, NT = np.array(A, float), np.array(C, float), np.array(NT, int)
        med, var = _medias(A, C, tra, NT), variacoes_lote(A, C, tra, NT)
    Um, Uv, linha = _nos_eixos(pend, cg, onde, med, var)
    zero = np.zeros(3)
    for p, (f, ids, R, cortes, nos_b) in enumerate(pend):
        tps = temperaturas(cg, f, R, cortes, len(ids), MC.temperatura(cg, f, R), rigidos(mod, ids))   # erros-47
        r0 = linha.get(p)
        if r0 is None:
            u0 = tuple((R @ (SAP_PARA_MASTAN @ zero)).tolist())   # carga_trecho sem entrada: R·(S·0)
        for k, e in enumerate(ids):
            b = mod.barras[e - 1]
            if r0 is not None:
                b.carga_unif, b.carga_var = tuple(Um[r0 + k]), tuple(Uv[r0 + k])
            else:
                b.carga_unif, b.carga_var = u0, (0.0, 0.0, 0.0)
            b.temperatura = tps[k]
        if cg["pontuais"].get(f):
            MC.aplicar_pontuais(mod, f, cortes, nos_b, cg)


def _nos_eixos(pend: list, cg: dict, onde: list, med, var) -> tuple[list, list, dict]:
    """R·(S·q) de todos os trechos com carga (q = Σ dvec·média, entrada a entrada, na ordem da barra) — o que era
    feito barra a barra, agora com a entrada e de todas as barras numa conta (as mesmas somas, na mesma ordem, linha
    a linha) e um produto 3×3 empilhado só (o mesmo kernel do empilhado por barra; rodada 6 de tempo, 23/dez:
    ~0,25 s por montar_mastan no andaime de 17 mil barras). Devolve (Um, Uv, {barra de pend: 1ª linha})."""
    ini = {(p, e): i0 for p, e, i0 in onde}
    linha, Rs, ns, entradas, n_lin = {}, [], [], [], 0
    for p, (f, ids, R, _c, _n) in enumerate(pend):
        lst = cg["barra"].get(f, [])
        if lst:
            linha[p] = n_lin
            Rs.append(R)
            ns.append(len(ids))
            entradas.append([(dvec, ini[(p, e)]) for e, (dvec, _) in enumerate(lst)])
            n_lin += len(ids)
    if not n_lin:
        return [], [], linha
    ns_a = np.array(ns, int)
    base = np.array(list(linha.values()), int)
    Qm, Qv = np.zeros((n_lin, 3)), np.zeros((n_lin, 3))
    for e in range(max(len(x) for x in entradas)):            # q += dvec·média, entrada e de todas as barras
        sel = [k for k, x in enumerate(entradas) if len(x) > e]
        n_s = ns_a[sel]
        desl = np.arange(int(n_s.sum())) - np.repeat(np.cumsum(n_s) - n_s, n_s)
        lin = np.repeat(base[sel], n_s) + desl
        mi = np.repeat(np.array([entradas[k][e][1] for k in sel], int), n_s) + desl
        D = np.repeat(np.array([entradas[k][e][0] for k in sel], float).reshape(-1, 3), n_s, axis=0)
        Qm[lin] += D * med[mi, None]
        Qv[lin] += D * var[mi, None]
    RR = np.repeat(np.array(Rs, float).reshape(-1, 3, 3), ns_a, axis=0)
    Um, Uv = (np.matmul(RR, np.matmul(SAP_PARA_MASTAN, Q[:, :, None]))[:, :, 0].tolist() for Q in (Qm, Qv))
    return Um, Uv, linha
