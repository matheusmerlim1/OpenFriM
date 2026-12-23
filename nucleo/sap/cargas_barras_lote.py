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
    ini = {(p, e): i0 for p, e, i0 in onde}
    zero = np.zeros(3)
    for p, (f, ids, R, cortes, nos_b) in enumerate(pend):
        lst = cg["barra"].get(f, [])
        tp = MC.temperatura(cg, f)
        n = len(ids)
        if lst:
            Qm, Qv = np.zeros((n, 3)), np.zeros((n, 3))
            for e, (dvec, _) in enumerate(lst):                # q += dvec·média, entrada a entrada, na ordem
                i0 = ini[(p, e)]
                Qm += dvec[None, :] * med[i0:i0 + n, None]
                Qv += dvec[None, :] * var[i0:i0 + n, None]
        else:
            u0 = tuple((R @ (SAP_PARA_MASTAN @ zero)).tolist())   # carga_trecho sem entrada: R·(S·0)
        if lst:                                            # R·(S·q) dos trechos da barra numa chamada (rodada 6)
            Um, Uv = (np.matmul(R, np.matmul(SAP_PARA_MASTAN, Q[:, :, None]))[:, :, 0].tolist() for Q in (Qm, Qv))
        for k, e in enumerate(ids):
            b = mod.barras[e - 1]
            if lst:
                b.carga_unif, b.carga_var = tuple(Um[k]), tuple(Uv[k])
            else:
                b.carga_unif, b.carga_var = u0, (0.0, 0.0, 0.0)
            b.temperatura = tp
        if cg["pontuais"].get(f):
            MC.aplicar_pontuais(mod, f, cortes, nos_b, cg)
