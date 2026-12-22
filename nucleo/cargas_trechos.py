"""Carga distribuída com vários trechos (a, b, qa, qb) numa barra: separar um trecho como carga própria (mesmo
efeito na análise) para editá-lo sozinho no painel de cargas, que edita a carga pelo 1º trecho (22/dez)."""
from __future__ import annotations

import numpy as np

from nucleo.sap.modelo_sap import CargaBarra


def separar_trecho(m, padrao: str, k: int, t: int) -> tuple:
    """Tira o trecho t da carga k do padrão e o põe como carga nova no fim da lista; devolve a chave da árvore
    ("dist", padrão, índice novo). t = 0 com um trecho só: nada muda."""
    cargas = m.padroes[padrao].barras
    c = cargas[k]
    if not 0 <= t < len(c.trechos):
        raise IndexError(f"carga distribuída {k} de {padrao} não tem o trecho {t}")
    if len(c.trechos) == 1:
        return ("dist", padrao, k)
    tr = c.trechos.pop(t)
    cargas.append(CargaBarra(c.barra, np.array(c.direcao, float), [tr]))
    return ("dist", padrao, len(cargas) - 1)
