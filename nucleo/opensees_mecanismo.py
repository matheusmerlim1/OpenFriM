"""Mecanismo sem carga no OpenSees (24/dez): o pilar com a torção livre nas duas pontas (ou o pilar birrotulado do
modelo plano — o OpenSees roda sempre em 3D) deixava a análise linear do OpenSees em "sistema singular", enquanto o
SAP2000 e o solver interno (nucleo/mecanismos) resolvem quando nenhuma carga empurra o mecanismo.

Só quando o OpenSees falha: os GDL de mecanismo da K livre (todos os GDL, como no OpenSees) são localizados como no
solver interno (pivô ~0 da LU), presos num apoio, e o OpenSees roda de novo. A reação nesses apoios é conferida: sem
carga no mecanismo ela é ~0 (resultado igual ao do SAP2000, com o aviso de mecanismo travado); com carga, o erro de
antes sobe. Modelos que já rodavam não passam por aqui."""
from __future__ import annotations

import copy
import dataclasses

import numpy as np

TOL_REACAO = 1e-6            # reação nos GDL presos / maior carga nodal: acima disto a carga empurra o mecanismo


def gdl(mod) -> list[int]:
    """GDL globais (6·(nó − 1) + g) de mecanismo da K com todos os GDL livres que não têm apoio."""
    from .flambagem_esparsa import matrizes
    from .mecanismos import gdl_mecanismo
    K, _, livre = matrizes(mod, np.zeros(len(mod.barras)))
    idx = np.flatnonzero(livre)
    if not len(idx):
        return []
    A = K.tocsr()[idx][:, idx].tocsc() if hasattr(K, "tocsr") else np.asarray(K)[np.ix_(idx, idx)]
    return [int(i) for i in idx[gdl_mecanismo(A)]]


def preso(mod, travados: list[int]):
    """Cópia rasa de mod com os GDL travados presos (o resto, os mesmos objetos)."""
    novo = copy.copy(mod)
    novo.nos = list(mod.nos)
    por_no: dict[int, list[int]] = {}
    for i in travados:
        por_no.setdefault(i // 6, []).append(i % 6)
    for k, gs in por_no.items():
        r = list(novo.nos[k].restricao)
        for g in gs:
            r[g] = True
        novo.nos[k] = dataclasses.replace(novo.nos[k], restricao=tuple(r))
    return novo


def reacao_ok(mod, res: list, travados: list[int]) -> bool:
    """Reação nos GDL travados ~0 em todos os passos (nenhuma carga empurra o mecanismo)?"""
    ref = max(float(np.abs(np.asarray([n.carga for n in mod.nos], float)).max(initial=0.0)), 1e-300)
    for r in res:
        R = np.asarray(getattr(r, "reacoes", None) if getattr(r, "reacoes", None) is not None else [], float)
        if R.size and float(np.abs(R.reshape(-1)[travados]).max(initial=0.0)) > TOL_REACAO * ref:
            return False
    return True
