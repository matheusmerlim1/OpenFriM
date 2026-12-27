"""Penalidades dos grupos de restrição na K esparsa por CAMADAS (r52) — saiu de nucleo/solver_montagem (383 linhas,
tempo r56); solver_montagem reexporta os nomes (testes e areas.py citam solver_montagem._penalidades)."""
from __future__ import annotations

import numpy as np


def _penalidades(K, grupos, fator: float, d0):
    """K + a penalidade de cada grupo (areas.penalidade_esparsa; d0 = a mesma diagonal para todos), na ordem dos
    grupos. r52: cada grupo vai à 1ª CAMADA depois das de todos os grupos anteriores com GDL em comum; numa camada
    os grupos não se tocam (as CSR juntas sem soma nenhuma) e as camadas vão a K em ordem — cada termo de K recebe
    as mesmas parcelas na mesma ordem (bit a bit a soma grupo a grupo). Eram ~90 cópias da K inteira no galpão em
    cascas (45 312 cascas: 3,3 → ~0,1 s). Constraint de terceiros (eqs.esparsa, erros-31): as camadas até ela vão
    a K e ela usa a sua."""
    from .areas import penalidade_csr
    camadas: list = []
    ultima: dict = {}                     # GDL → última camada que o tocou
    for nos, eqs in grupos:
        pen = getattr(eqs, "esparsa", None)
        if pen is not None:
            K, camadas, ultima = _somar_camadas(K, camadas), [], {}
            K = pen(K, nos, eqs, fator, d0)
            continue
        A = penalidade_csr(K.shape, d0, nos, eqs, fator)
        if A is None:
            continue
        g = {6 * (nos[i] - 1) + k for e in eqs for i, k, _ in e}
        c = 1 + max((ultima.get(d, -1) for d in g), default=-1)
        if c == len(camadas):
            camadas.append([])
        camadas[c].append(A.tocoo())
        for d in g:
            ultima[d] = c
    return _somar_camadas(K, camadas)


def _somar_camadas(K, camadas: list):
    from scipy.sparse import coo_matrix
    for cam in camadas:
        if len(cam) == 1:
            K = K + cam[0].tocsr()
            continue
        dados = (np.concatenate([a.data for a in cam]), (np.concatenate([a.row for a in cam]),
                                                         np.concatenate([a.col for a in cam])))
        K = K + coo_matrix(dados, shape=K.shape).tocsr()
    return K
