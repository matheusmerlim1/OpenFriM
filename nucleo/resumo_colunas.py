"""Esforços de uma rodada em COLUNAS para o resumo da memória (relatorio_analise.resumo_rodada, rodada 28 de tempo).

O resumo de cada combinação montava a tabela de esforços inteira como lista de dicionários (uma linha por estação:
100 mil no galpão) só para achar o maior |P|, |V2|… e as linhas da barra mais solicitada — e varria a lista 6 vezes
(numpy.fromiter) e mais uma para a barra. Aqui as mesmas colunas (saida_sap.esforcos_colunas, os mesmos np.float64)
ficam em arrays: o maior é o argmax (a 1ª linha com o maior |valor|, como o max do Python; com NaN, o max do Python) e
as linhas da barra saem pela busca binária (a tabela vem em ordem de barra). Mesmo resumo, número a número.
A tabela guardada na rodada (lista de dicionários) continua aceita: maior_abs e linhas_da_barra tratam as duas."""
from __future__ import annotations

from bisect import bisect_left, bisect_right

import numpy as np

from .saida_sap import COLS, esforcos_colunas


class Colunas:
    """Tabela de esforços em colunas: frame e x (listas, como na saida_sap) e P V2 V3 T M2 M3 (arrays)."""
    __slots__ = ("frame", "x", "cols", "caso")

    def __init__(self, msap, mapa, res, caso: str):
        est, self.cols = esforcos_colunas(msap, mapa, res)
        self.frame, self.x, self.caso = est["frame"], est["x"], caso

    def __len__(self) -> int:
        return len(self.frame)

    def linha(self, i: int) -> dict:
        """A linha i como a de saida_sap.tabela_esforcos."""
        return {"Frame": self.frame[i], "Station": self.x[i], "OutputCase": self.caso,
                **{k: self.cols[k][i] for k in COLS}}


def maior_abs(esf, k: str) -> dict:
    """Linha com o maior |k| (a 1ª, como o max; com NaN, o max do Python)."""
    if not isinstance(esf, Colunas):
        v = np.abs(np.fromiter((d[k] for d in esf), float, len(esf)))
        if np.isnan(v).any():
            return max(esf, key=lambda d: abs(d[k]))
        return esf[int(np.argmax(v))]
    col = esf.cols[k]
    v = np.abs(col)
    if np.isnan(v).any():
        return esf.linha(max(range(len(col)), key=lambda i: abs(col[i])))
    return esf.linha(int(np.argmax(v)))


def linhas_da_barra(esf, f) -> list[dict]:
    """As linhas da barra f, na ordem da tabela."""
    if not isinstance(esf, Colunas):
        return [r for r in esf if r["Frame"] == f]
    fr = esf.frame
    try:
        a, b = bisect_left(fr, f), bisect_right(fr, f)
    except TypeError:                                   # nomes de tipos misturados: sem a ordem, a varredura
        a = b = 0
    idx = range(a, b) if a < b and all(fr[i] == f for i in (a, b - 1)) else [i for i, x in enumerate(fr) if x == f]
    return [esf.linha(i) for i in idx]
