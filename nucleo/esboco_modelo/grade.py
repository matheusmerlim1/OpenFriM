"""Grade espacial de segmentos: quais segmentos podem passar perto de um ponto (candidatos para o teste exato).

Usada por ``linhas_das_barras`` (17/dez): para cada barra, o teste "alguma linha com perfil já cobre esta barra?"
rodava contra todas as linhas — 17 000 barras × 17 000 linhas levavam ~7 s ao abrir um andaime grande. A grade
devolve só os segmentos marcados na célula do ponto; o teste exato (``linhas_barras._cobre``) continua o mesmo, então o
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


def limites_celulas(A, B, h: float, r: float) -> tuple[np.ndarray, np.ndarray]:
    """(lo, hi) das células de celulas_perto para vários segmentos de uma vez (as mesmas contas, elemento a
    elemento): o laço de linhas_das_barras não refaz 4 contas numpy por barra (rodada 9 de tempo)."""
    A = np.asarray(A, float).reshape(-1, 3)
    B = np.asarray(B, float).reshape(-1, 3)
    return (np.floor((np.minimum(A, B) - r) / h).astype(np.int64),
            np.floor((np.maximum(A, B) + r) / h).astype(np.int64))


def chave_celulas(CP: np.ndarray, lo: np.ndarray, hi: np.ndarray):
    """Função célula (n × 3, int64) → chave int64 única, para ordenar e procurar células (searchsorted) — as das
    células dos pontos CP e das caixas lo..hi dos segmentos; None se a chave não cabe em int64. Era a mesma função
    interna em linhas_barras.pares_caixa e sap.nos_meio_lote.barras_suspeitas (rodada 21)."""
    mn = np.minimum(CP.min(0), lo.min(0))
    D = np.maximum(CP.max(0), hi.max(0)) - mn + 1
    if float(D[0]) * float(D[1]) * float(D[2]) > 2.0 ** 62:
        return None

    def chave(c):
        return ((c[:, 0] - mn[0]) * D[1] + (c[:, 1] - mn[1])) * D[2] + (c[:, 2] - mn[2])
    return chave


def celulas_perto(a, b, h: float, r: float, lohi=None) -> list[tuple]:
    """Células (lado h) que encostam na cápsula de raio r em volta do segmento a–b (superconjunto: o teste usa a
    distância do centro da célula ao segmento ≤ meia diagonal + r). lohi = (lo, hi) já calculados (limites_celulas)."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    if lohi is None:
        lo = np.floor((np.minimum(a, b) - r) / h).astype(np.int64)
        hi = np.floor((np.maximum(a, b) + r) / h).astype(np.int64)
    else:
        lo, hi = lohi
    faixas = [range(int(lo[i]), int(hi[i]) + 1) for i in range(3)]
    n = len(faixas[0]) * len(faixas[1]) * len(faixas[2])
    if n <= 8:
        return list(itertools.product(*faixas))
    if n > 512:                                # segmento longo e inclinado: amostras a cada h ao longo dele
        return _celulas_amostradas(a, b, h, r)
    C = np.array(list(itertools.product(*faixas)), np.int64)   # segmento inclinado: só as células perto da linha
    P = (C + 0.5) * h
    v = b - a
    vv = float(v @ v)
    t = np.zeros(len(P)) if vv == 0.0 else np.clip((P - a) @ v / vv, 0.0, 1.0)
    d = np.linalg.norm(P - (a + t[:, None] * v), axis=1)
    return [tuple(c) for c in C[d <= 0.5 * np.sqrt(3.0) * h + r].tolist()]


def _celulas_amostradas(a, b, h: float, r: float) -> list[tuple]:
    """Células perto do segmento pela união das bolas de raio r + h/2 em amostras espaçadas de h (cobre a cápsula:
    todo ponto do segmento fica a ≤ h/2 de uma amostra)."""
    L = float(np.linalg.norm(b - a))
    n = max(int(np.ceil(L / h)), 1)
    Q = a + (b - a) * (np.arange(n + 1) / n)[:, None]
    R = r + 0.5 * h
    lo = np.floor((Q - R) / h).astype(np.int64)
    hi = np.floor((Q + R) / h).astype(np.int64)
    out = set()
    for l0, h0 in zip(lo.tolist(), hi.tolist()):
        out.update(itertools.product(*[range(l0[i], h0[i] + 1) for i in range(3)]))
    return sorted(out)


class GradePontos:
    """Pontos em células cúbicas de lado h: candidatos a ficar a ≤ r de um segmento."""

    def __init__(self, P, h: float):
        self.h = float(h)
        self.celulas: dict[tuple, list[int]] = {}
        for k, c in enumerate(np.floor(np.asarray(P, float) / self.h).astype(np.int64).tolist()):
            self.celulas.setdefault(tuple(c), []).append(k)

    def perto(self, a, b, r: float) -> np.ndarray:
        """Índices (crescentes) dos pontos nas células perto do segmento a–b."""
        ks = []
        for c in celulas_perto(a, b, self.h, r):
            ks += self.celulas.get(c, ())
        return np.array(sorted(ks), np.int64)


class GradeSegmentos:
    """Células cúbicas de lado ``h``; cada segmento entra nas células a menos de ``r`` dele (superconjunto)."""

    def __init__(self, h: float, r: float):
        self.h, self.r = float(h), float(r)
        self.celulas: dict[tuple, list[int]] = {}

    def por(self, k: int, a, b, lohi=None) -> None:
        """Marca o segmento de índice ``k`` (pontas a, b) nas células que podem conter pontos a ≤ r dele."""
        for c in celulas_perto(a, b, self.h, self.r, lohi):
            self.celulas.setdefault(c, []).append(k)

    def candidatos(self, p) -> list[int]:
        """Índices dos segmentos marcados na célula do ponto p (em ordem de inserção)."""
        c = np.floor(np.asarray(p, float) / self.h).astype(np.int64)
        return self.celulas.get((int(c[0]), int(c[1]), int(c[2])), [])

def barras_curtas(J, tol) -> np.ndarray:
    """np.linalg.norm(c - a) <= tol de cada barra: comprimento em lote e, perto do limite (onde a conta em lote
    poderia diferir no último bit), a mesma np.linalg.norm de antes — o mesmo resultado (rodada 9 de tempo)."""
    D = J[:, 1] - J[:, 0]
    L = np.sqrt(np.einsum("ij,ij->i", D, D))
    out = L <= tol
    for k in np.flatnonzero(np.abs(L - tol) <= 1e-9 * max(abs(tol), 1.0) + 1e-300).tolist():
        out[k] = np.linalg.norm(D[k]) <= tol
    return out
