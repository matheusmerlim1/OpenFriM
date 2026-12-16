"""Feixes de tubos do andaime (nucleo.ligar_tubos): tubos paralelos encostados que correm juntos viram UMA linha com
a seção de N tubos, no CENTRO dos tubos (centroide das seções — pedido de 16/dez: excentricidade real). Padrão:
ação conjunta (nucleo.feixe_conjunto — inércia do conjunto com Steiner); m.verificacao["FeixeConjunto"] = "Não"
volta à seção só somada."""
from __future__ import annotations

import numpy as np


def _no_fora(m, j: int, barras: list) -> bool:
    """O nó j é usado por alguma barra que não é do tubo (ex.: membro que cruza exatamente no eixo)."""
    meu = set(barras)
    return any(j in (b["i"], b["j"]) for f, b in m.barras.items() if f not in meu)


def _centrar(m, tubo: tuple, c: np.ndarray, tol: float) -> tuple:
    """Leva o tubo (a, b, papel, barras) para a linha a + c: os nós dele andam c (apoio e cargas nodais juntos).
    Nó que também é de outra barra fica onde está e ganha uma barra de abraçadeira até o nó novo."""
    from nucleo.ligar_tubos import _secao
    from nucleo.modelador import adicionar_barra, adicionar_no
    a, b, papel, barras = tubo
    for j in sorted({m.barras[f][q] for f in barras for q in ("i", "j")}):
        p = np.asarray(m.juntas[j], float) + c
        if not _no_fora(m, j, barras):
            m.juntas[j] = p
            continue
        n = adicionar_no(m, *p, tol=tol)
        for f in barras:
            for q in ("i", "j"):
                if m.barras[f][q] == j:
                    m.barras[f][q] = n
        adicionar_barra(m, n, j, _secao(m, m.barras[barras[0]]["secao"]))
    return (np.asarray(a, float) + c, np.asarray(b, float) + c, papel, barras)


def feixes(m, tubos: list, dist_max: float, tol: float = 1.0, cobre: float = 0.8, grupo: dict | None = None,
           paral: list | None = None) -> list[tuple]:
    """Tubos paralelos encostados (eixos a até dist_max) que correm juntos em quase todo o comprimento (trecho comum
    ≥ cobre × o maior) viram UMA linha com a seção de N tubos (pedido de 16/dez: o programa aumenta ou diminui a
    quantidade de tubos; lado a lado = uma linha só, calculada com a quantidade). A linha fica no CENTRO dos tubos
    (centroide das seções, pedido de 16/dez: excentricidade real) — o tubo mais comprido é levado para lá; os nós dos
    outros vão para ela (apoios e cargas nodais acompanham). Muda `tubos` no lugar; devolve [(barras, n)].
    grupo (saída): {índice original do tubo: índice da linha em `tubos` depois de juntar}. paral = paralelos() já
    feito com os mesmos tubos."""
    from nucleo import andaime as A
    from nucleo import feixe_conjunto as FC
    from nucleo.ligar_tubos import _no_no_tubo, _trocar_no, paralelos
    from nucleo.modelador import remover_barra, remover_no
    pai = list(range(len(tubos)))

    def raiz(k):
        while pai[k] != k:
            pai[k] = pai[pai[k]]
            k = pai[k]
        return k
    comp = [float(np.linalg.norm(np.asarray(b, float) - np.asarray(a, float))) for a, b, *_ in tubos]
    for k1, k2, s0, s1 in (paralelos(tubos, dist_max, tol) if paral is None else paral):
        if s1 - s0 >= cobre * max(comp[k1], comp[k2]):
            pai[raiz(k1)] = raiz(k2)
    grupos: dict = {}
    for k in range(len(tubos)):
        grupos.setdefault(raiz(k), []).append(k)
    out, fora, dono = [], set(), {k: k for k in range(len(tubos))}

    def n_tubos(k):
        return int(m.secoes[m.barras[tubos[k][3][0]]["secao"]].get("Tubos", 1) or 1)
    for g in (g for g in grupos.values() if len(g) > 1):
        fica = max(g, key=lambda k: comp[k])
        a, b = (np.asarray(x, float) for x in tubos[fica][:2])
        u = (b - a) / comp[fica]
        ns = [n_tubos(k) for k in g]
        desl = [(np.asarray(tubos[k][0], float) - a) - ((np.asarray(tubos[k][0], float) - a) @ u) * u for k in g]
        c = sum(n * d for n, d in zip(ns, desl)) / sum(ns)          # centroide das seções (mesmo Ø: média por tubo)
        if np.linalg.norm(c) > tol:
            tubos[fica] = _centrar(m, tubos[fica], c, tol)
        a, b, _, barras = tubos[fica]
        n = sum(ns)
        s0 = m.secoes[m.barras[barras[0]]["secao"]]
        D0, t0 = float(s0.get("t3", 48.3)), float(s0.get("tw", 3.2))
        if FC.ativo(m):                                  # ação conjunta (padrão): Steiner em torno do centroide
            desl_c = [d - c for d, k in zip(desl, g) for _ in range(n_tubos(k))]
            sec = FC.secao(m, D0, t0, FC.offsets_locais(m, barras[0], desl_c), s0.get("Material"))
        else:                                            # só somado (comparação)
            sec = A.secao_tubo(m, D0, t0, n, s0.get("Material"))
        for k in g:
            dono[k] = fica
            if k == fica:
                continue
            nos = {m.barras[f][q] for f in tubos[k][3] for q in ("i", "j")}
            for f in tubos[k][3]:
                remover_barra(m, f)
            for j in nos:
                if j not in m.juntas:
                    continue
                s = min(max(float((np.asarray(m.juntas[j], float) - a) @ u), 0.0), comp[fica])
                _trocar_no(m, j, _no_no_tubo(m, barras, a, u, s, tol))
                remover_no(m, j)
            fora.add(k)
        for f in barras:
            m.barras[f]["secao"] = sec
        out.append((list(barras), n))
    novo = {k: i for i, k in enumerate(k for k in range(len(tubos)) if k not in fora)}
    if grupo is not None:
        grupo.update({k: novo[dono[k]] for k in range(len(tubos))})
    tubos[:] = [t for k, t in enumerate(tubos) if k not in fora]
    return out
