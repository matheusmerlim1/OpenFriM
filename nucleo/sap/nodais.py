"""Cargas nodais de uma combinação (junta → vetor de 6), guardadas em arrays (17/dez, rodada 2 de tempo).

Um andaime real tem 100 mil cargas nodais: o dict {junta: np.array(6)} montado carga a carga levava ~0,08 s por
combinação. Aqui cada padrão vira um par de arrays (juntas, vetores) — guardado enquanto o modelo não muda — e a
combinação soma fc·vetores com numpy.add.at, que soma em sequência, na ordem das cargas: o mesmo 0 + fc·F₁ + fc·F₂…
de antes, bit a bit. A interface de dict (get, [], items, in, len) continua para quem soma cargas depois (áreas,
acessórios) e para a montagem completa (aplicar_nodais); a ordem de inserção é a mesma do dict de antes."""
from __future__ import annotations

import numpy as np


class Nodais:
    """j → vetor (6) na ordem de inserção, como um dict; os vetores ficam numa matriz (linhas)."""

    def __init__(self):
        self._pos: dict = {}                 # junta → linha
        self._J: list = []                   # juntas na ordem de inserção
        self._V = np.zeros((16, 6))
        self._mapa = np.full(0, -1, np.int64)    # junta inteira → linha (vetorizado); -1 = ainda não tem

    def _nova(self, j) -> int:
        k = len(self._J)
        if k == len(self._V):
            self._V = np.vstack([self._V, np.zeros((max(16, k), 6))])
        self._pos[j] = k
        self._J.append(j)
        if isinstance(j, (int, np.integer)) and 0 <= j < len(self._mapa):
            self._mapa[j] = k
        return k

    def somar(self, J, V: np.ndarray) -> None:
        """self[J[k]] = self.get(J[k], 0) + V[k], para k em ordem (numpy.add.at: soma em sequência)."""
        J = np.asarray(J)
        if not len(J):
            return
        if J.dtype.kind not in "iu" or J.min() < 0 or J.max() > 50 * len(J) + 10 ** 6:   # sem mapa denso
            for j, v in zip(J.tolist(), V):
                k = self._pos.get(j)
                k = self._nova(j) if k is None else k
                self._V[k] = self._V[k] + v
            return
        top = int(J.max()) + 1
        if top > len(self._mapa):
            novo = np.full(top, -1, np.int64)
            novo[:len(self._mapa)] = self._mapa
            for j, k in self._pos.items():       # juntas inteiras inseridas antes pelo caminho do dict
                if isinstance(j, (int, np.integer)) and len(self._mapa) <= j < top:
                    novo[j] = k
            self._mapa = novo
        u, prim = np.unique(J, return_index=True)
        cand = u[np.argsort(prim)]                   # juntas novas na ordem da 1ª aparição
        for j in cand[self._mapa[cand] < 0].tolist():
            self._nova(j)
        np.add.at(self._V, self._mapa[J], V)

    def arrays(self) -> tuple[list, np.ndarray]:
        """(juntas, vetores (k, 6)) na ordem de inserção."""
        return self._J, self._V[:len(self._J)]

    def get(self, j, padrao=None):
        k = self._pos.get(j)
        return padrao if k is None else self._V[k]

    def __getitem__(self, j):
        return self._V[self._pos[j]]

    def __setitem__(self, j, v) -> None:
        k = self._pos.get(j)
        k = self._nova(j) if k is None else k
        self._V[k] = v

    def __contains__(self, j) -> bool:
        return j in self._pos

    def __len__(self) -> int:
        return len(self._J)

    def __iter__(self):
        return iter(list(self._J))

    def keys(self):
        return list(self._J)

    def items(self):
        V = self._V
        return [(j, V[k]) for k, j in enumerate(self._J)]

    def values(self):
        return [self._V[k] for k in range(len(self._J))]


def do_padrao(p, cache: dict | None = None, nome: str | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(juntas, vetores (k, 6)) das cargas nodais do padrão, guardados em cache[("nos", nome)]."""
    ch = ("nos", nome)
    if cache is not None and ch in cache:
        return cache[ch]
    J = np.array([j for j, _ in p.nos])
    V = np.array([np.asarray(F, float) for _, F in p.nos], float).reshape(-1, 6)
    if cache is not None:
        cache[ch] = (J, V)
    return J, V
