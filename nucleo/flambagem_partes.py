"""Flambagem global por parte independente do modelo (23/dez).

Um modelo com estruturas sem nó em comum (ex.: treliças e uma passarela de tubos ao lado, cada uma com os seus
apoios) tem K e KG em blocos: os autovalores do modelo inteiro são os de cada parte juntos, e o 1º modo é o da parte
mais "fraca". O KL pela flambagem global (nucleo.normas.kl_global) usava esse λ em TODAS as barras — o da outra
parte inflava o KL. Aqui cada parte (componente conexa da malha: barras, links, vínculos e restrições entre nós
ligam; apoio e mola ao chão não ligam) tem o seu λ, o mesmo problema K φ = −λ KG φ restrito aos GDL dela — igual
ao do modelo só com aquela parte. Modelo de uma parte só: nada muda (partes = None)."""
from __future__ import annotations

import numpy as np


def rotulos_nos(mod, K) -> np.ndarray:
    """Parte de cada nó da malha (0, 1, …, na ordem dos elementos; −1 = nó sem elemento): componentes conexas do
    grafo dos nós ligados por termos de K fora da diagonal de nó, pelos vínculos e pelas restrições lineares."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    n = len(mod.nos)
    C = coo_matrix(K)
    a, b = C.row[C.data != 0] // 6, C.col[C.data != 0] // 6
    pares = [(int(r) - 1, int(v) - 1) for r, v, *_ in (getattr(mod, "vinculos", None) or [])]
    for nos, *_ in getattr(mod, "restricoes_lin", None) or []:
        nos = [int(x) - 1 for x in nos]
        pares += [(nos[0], x) for x in nos[1:]]
    pares += [(int(c["nos"][0]) - 1, int(x) - 1) for c in getattr(mod, "cascas", None) or [] for x in c["nos"][1:]]
    if pares:
        p = np.asarray(pares, np.int64)
        a, b = np.concatenate([a, p[:, 0]]), np.concatenate([b, p[:, 1]])
    G = coo_matrix((np.ones(len(a)), (a, b)), shape=(n, n))
    nc, lab = connected_components(G, directed=False)
    # numeração pela ordem dos elementos (nós I, J de cada barra, depois os das cascas): a ordem da 1ª aparição de
    # cada componente — em numpy (r27: era um laço por nó e por ponta de barra, ~25 ms por combinação no galpão)
    seq = [np.fromiter((no for br in mod.barras for no in (br.ni, br.nj)), np.int64, 2 * len(mod.barras))]
    seq += [np.asarray([int(no) for c in getattr(mod, "cascas", None) or [] for no in c["nos"]], np.int64)]
    comp = lab[np.concatenate(seq) - 1] if n else np.zeros(0, np.int64)
    uni, pri = np.unique(comp, return_index=True)
    num = np.full(max(int(nc), 1), -1, np.int64)
    num[uni[np.argsort(pri, kind="stable")]] = np.arange(len(uni))
    return num[lab].astype(np.int64) if n else np.full(0, -1, np.int64)


def lambdas(mod, K, KG, livre: np.ndarray, n_modos: int = 5, dono=None) -> dict | None:
    """{"no": parte de cada nó, "lambdas": [λ do 1º modo positivo de cada parte ou None]} — None com uma parte.
    dono = nó de cada GDL interno das molas de ponta, depois dos 6 por nó (flambagem_esparsa.matrizes internos)."""
    from . import solver as S
    from .flambagem_esparsa import autovalores
    n6 = 6 * len(mod.nos)
    lab = rotulos_nos(mod, K[:n6, :n6] if K.shape[0] > n6 else K)
    n = int(lab.max()) + 1 if len(lab) else 0
    if n <= 1:
        return None
    lams = []
    gdl = np.concatenate([np.repeat(lab, 6), lab[np.asarray(dono if dono is not None else [], np.int64)]])
    for p in range(n):
        lam, _ = autovalores(K, KG, livre & (gdl == p), n_modos, S.GDL_ESPARSO)
        lams.append(float(lam[0]) if len(lam) else None)
    return {"no": lab, "lambdas": lams}


def flambagem(mod, n_modos: int = 5, lote: bool = True) -> tuple[np.ndarray, np.ndarray, dict | None]:
    """solver.flambagem_elastica (os mesmos λ e modos) + as partes (lambdas)."""
    return flambagem_e_1a(mod, n_modos, lote)[:3]


def flambagem_e_1a(mod, n_modos: int = 5, lote: bool = True, est=None) -> tuple:
    """(λ, modos, partes, Resultados da 1ª ordem) — a 1ª ordem que deu os esforços normais da KG volta junto
    (projeto_rodadas.flambagem_interna a resolvia de novo: 24/dez). A Estrutura do solver_lote (est, ou a do cache)
    é buscada uma vez e vale para a 1ª ordem e para K/KG: o hash do modelo era refeito em cada uma (rodada 27)."""
    from . import solver_lote as SL
    from .flambagem_esparsa import autovalores, expandir, matrizes, normais
    from .solver import GDL_ESPARSO, resolver_1a_ordem
    if est is None and lote and SL.pode(mod):
        est = SL.estrutura(mod)
    r1 = resolver_1a_ordem(mod, lote=lote, est=est)
    saida: dict = {}
    K, KG, livre, dono = matrizes(mod, normais(r1.esforcos), lote, est, getattr(r1, "travados", None), True,
                                  r1.desloc, saida)
    achados: list = []                          # mecanismo só da flambagem (ex.: torção no modelo plano): aviso
    lam, vec = autovalores(K, KG, livre, n_modos, GDL_ESPARSO, achados=achados, resolve=saida.get("resolve"))
    n = 6 * len(mod.nos)                        # além: GDL internos das molas de ponta (flambagem_molas, erros-24)
    if achados:
        livre = livre.copy()
        livre[achados] = False
        r1.travados = sorted({*(getattr(r1, "travados", None) or []), *(a for a in achados if a < n)})
    return lam, expandir(saida, vec[:n]), lambdas(mod, K, KG, livre, n_modos, dono), r1


def parte_das_barras(mod, mapa: dict, partes: dict) -> dict:
    """{barra SAP: parte} pelo 1º elemento de cada barra."""
    out = {}
    for f, info in mapa["barras"].items():
        els = info.get("elementos") or []
        if els:
            out[f] = int(partes["no"][mod.barras[els[0] - 1].ni - 1])
    return out
