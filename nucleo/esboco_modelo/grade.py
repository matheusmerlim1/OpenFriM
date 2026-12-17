"""Grade espacial de segmentos: quais segmentos podem passar perto de um ponto (candidatos para o teste exato).

Usada por ``linhas_das_barras`` (17/dez): para cada barra, o teste "alguma linha com perfil já cobre esta barra?"
rodava contra todas as linhas — 17 000 barras × 17 000 linhas levavam ~7 s ao abrir um andaime grande. A grade
devolve só os segmentos marcados na célula do ponto; o teste exato (``membros._cobre``) continua o mesmo, então o
resultado não muda: a marcação é conservadora (toda célula que encosta na cápsula de raio ``r`` em volta do segmento
recebe o segmento).
"""
from __future__ import annotations

import itertools

import numpy as np


def tamanho_celula(A, B, tol: float) -> float:
    """Lado da célula: mediana dos comprimentos (no mínimo 10 tolerâncias)."""
    L = np.linalg.norm(np.asarray(B, float) - np.asarray(A, float), axis=1) if len(A) else np.zeros(0)
    return float(max(np.median(L) if len(L) else 0.0, 10.0 * tol, 1e-9))


class GradeSegmentos:
    """Células cúbicas de lado ``h``; cada segmento entra nas células a menos de ``r`` dele (superconjunto)."""

    def __init__(self, h: float, r: float):
        self.h, self.r = float(h), float(r)
        self.celulas: dict[tuple, list[int]] = {}
        self._meia_diag = 0.5 * np.sqrt(3.0) * self.h

    def por(self, k: int, a, b) -> None:
        """Marca o segmento de índice ``k`` (pontas a, b) nas células que podem conter pontos a ≤ r dele."""
        a = np.asarray(a, float)
        b = np.asarray(b, float)
        lo = np.floor((np.minimum(a, b) - self.r) / self.h).astype(np.int64)
        hi = np.floor((np.maximum(a, b) + self.r) / self.h).astype(np.int64)
        faixas = [range(int(lo[i]), int(hi[i]) + 1) for i in range(3)]
        n = len(faixas[0]) * len(faixas[1]) * len(faixas[2])
        if n <= 8:
            chaves = list(itertools.product(*faixas))
        else:                                      # segmento inclinado: só as células perto da linha
            C = np.array(list(itertools.product(*faixas)), np.int64)
            P = (C + 0.5) * self.h
            v = b - a
            vv = float(v @ v)
            t = np.zeros(len(P)) if vv == 0.0 else np.clip((P - a) @ v / vv, 0.0, 1.0)
            d = np.linalg.norm(P - (a + t[:, None] * v), axis=1)
            chaves = [tuple(c) for c in C[d <= self._meia_diag + self.r].tolist()]
        for c in chaves:
            self.celulas.setdefault(c, []).append(k)

    def candidatos(self, p) -> list[int]:
        """Índices dos segmentos marcados na célula do ponto p (em ordem de inserção)."""
        c = np.floor(np.asarray(p, float) / self.h).astype(np.int64)
        return self.celulas.get((int(c[0]), int(c[1]), int(c[2])), [])
