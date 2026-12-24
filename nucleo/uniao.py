"""União de conjuntos (union-find) com compressão de caminho pela metade — a mesma raiz que seis módulos repetiam
numa função interna (rodada 20 de organização): pai = lista (índices 0…n−1) ou dicionário (nós criados ao serem
pedidos). Junta: pai[raiz(a)] = raiz(b)."""
from __future__ import annotations


def raiz(pai: list, k: int) -> int:
    """Raiz de k em pai (lista), encurtando o caminho."""
    while pai[k] != k:
        pai[k] = pai[pai[k]]
        k = pai[k]
    return k


def raiz_dict(pai: dict, n):
    """Raiz de n em pai (dicionário; n entra como raiz de si mesmo na 1ª vez), encurtando o caminho."""
    while pai.setdefault(n, n) != n:
        pai[n] = pai[pai[n]]
        n = pai[n]
    return n
