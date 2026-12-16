"""Tubos soltos do andaime (seção Pipe fora das features — ex.: importados do SOLIDWORKS): barras colineares
encadeadas viram um tubo. Saiu de nucleo.abracadeiras (16/dez, andaime grande): a busca rodava a cada combinação
(montar_mastan → abracadeira_giro.preparar) e custava ~1 s em 17 mil barras, sem depender da combinação. Agora o
teste de colinearidade é vetorizado e o último resultado fica guardado, com a chave na geometria do modelo (nós,
barras, seções e barras das features): qualquer edição muda a chave e a busca é refeita."""
from __future__ import annotations

from itertools import combinations

import numpy as np

_ULTIMO: dict = {}               # {"ultimo": (chave, resultado)} — uma leitura só (análises em threads)


def _chave(m, usadas: set) -> tuple:
    """Tudo de que a busca depende: nós (ids e coordenadas), barras (pontas, seção, cabo, cinta), forma das seções
    e as barras das features."""
    ids = np.fromiter(m.juntas, dtype=np.int64, count=len(m.juntas))
    xyz = np.array([m.juntas[j] for j in m.juntas], float) if m.juntas else np.empty((0, 3))
    barras = tuple((f, b["i"], b["j"], b["secao"], bool(b.get("cabo")), bool(b.get("cinta")))
                   for f, b in m.barras.items())
    formas = tuple((k, str(s.get("Shape", ""))) for k, s in m.secoes.items())
    return id(m), ids.tobytes(), xyz.tobytes(), barras, formas, tuple(sorted(usadas))


def _copia(out: list) -> list:
    """Quem chama pode mexer nos tubos (nucleo.ligar_feixes muda a lista no lugar): devolve sempre uma cópia."""
    return [((a.copy(), b.copy(), p), list(g)) for (a, b, p), g in out]


def limpar() -> None:
    """Esquece o resultado guardado (testes)."""
    _ULTIMO.clear()


def tubos_soltos(m, usadas: set) -> list[tuple]:
    """[((a, b, papel), [barras])] — papel pela direção (vertical = montante, horizontal = travessa, inclinado =
    diagonal). Mesmo resultado da busca barra a barra de antes (nó a ±0,5 mm: colineares se |u1 × u2| < 1e-3)."""
    chave = _chave(m, usadas)
    ultimo = _ULTIMO.get("ultimo")
    if ultimo is not None and ultimo[0] == chave:
        return _copia(ultimo[1])
    out = _buscar(m, usadas)
    _ULTIMO["ultimo"] = (chave, out)
    return _copia(out)


def _buscar(m, usadas: set) -> list[tuple]:
    from nucleo.abracadeiras import eh_tubo
    fs = [f for f, b in m.barras.items() if f not in usadas and eh_tubo(m, f)
          and str(m.secoes.get(b["secao"], {}).get("Shape", "")) == "Pipe"]
    pai = list(range(len(fs)))

    def raiz(k):
        while pai[k] != k:
            pai[k] = pai[pai[k]]
            k = pai[k]
        return k

    def direcao(f):
        a, b = (np.asarray(m.juntas[m.barras[f][k]], float) for k in ("i", "j"))
        return a, (b - a) / np.linalg.norm(b - a)
    if fs:
        A = np.array([m.juntas[m.barras[f]["i"]] for f in fs], float)
        D = np.array([m.juntas[m.barras[f]["j"]] for f in fs], float) - A
        with np.errstate(invalid="ignore", divide="ignore"):
            U = D / np.linalg.norm(D, axis=1)[:, None]
        por_no: dict = {}
        for k, f in enumerate(fs):
            for q in ("i", "j"):
                por_no.setdefault(m.barras[f][q], []).append(k)
        pares = np.array([p for lst in por_no.values() if len(lst) > 1 for p in combinations(lst, 2)],
                         np.int64).reshape(-1, 2)
        if len(pares):
            with np.errstate(invalid="ignore"):
                cr = np.linalg.norm(np.cross(U[pares[:, 0]], U[pares[:, 1]]), axis=1)
            for x, y in pares[cr < 1e-3]:
                pai[raiz(int(x))] = raiz(int(y))
    grupos: dict = {}
    for k, f in enumerate(fs):
        grupos.setdefault(raiz(k), []).append(f)
    out = []
    for g in grupos.values():
        a0, u = direcao(g[0])
        pts = [np.asarray(m.juntas[m.barras[f][k]], float) for f in g for k in ("i", "j")]
        s_ = [float((p - a0) @ u) for p in pts]
        a, b = a0 + min(s_) * u, a0 + max(s_) * u
        uz = abs(float(u[2]))
        papel = "montante" if uz > 0.99 else "travessa" if uz < 0.01 else "diagonal"
        out.append(((a, b, papel), g))
    return out
