"""Rótula / liberação da barra REPRESENTADA na análise em CASCAS (decisão de 27/dez).

Na barra convertida em cascas (nucleo/casca_conversao) a seção da ponta fica presa por corpo rígido a um nó
mestre. Sem liberação, o nó mestre é a própria junta (ligação rígida). Com liberação (P, V2, V3, T, M2, M3) ou mola
parcial na ponta, o mestre é um nó PRÓPRIO no mesmo lugar da junta, e a junta liga a ele só nos graus que a barra
transmite, nos eixos locais da barra (1 = eixo, 2, 3): os presos por penalidade (como o apoio nos eixos locais do
nó, nucleo/molas_par), os da mola parcial pela rigidez dela (N/mm ou N·mm/rad) e os liberados sem nada (mola zero)
— a lógica física da rótula da barra no modo Barras. Mecanismo (balanço rotulado no engaste, nó com tudo rotulado)
fica com a K singular nesse movimento: o solver interno o acusa como nas barras (nucleo/mecanismos, "Estrutura
instável" se a carga o empurra).

Na cópia convertida: mc.casca_rotulas = [(junta, mestre, eixos (3 × 3, linhas = 1, 2, 3 no SAP2000), liberados
(6 bool), molas (6 floats))]; nucleo/sap/mastan chama aplicar() depois de montar os nós da malha."""
from __future__ import annotations

import numpy as np

from .sap.constantes import SAP_PARA_MASTAN

GDL = ("P", "V2", "V3", "T", "M2", "M3")


def liberacoes(b: dict, ponta: str) -> tuple[tuple, tuple]:
    """(liberados, molas) da ponta "I" ou "J" da barra, na ordem P V2 V3 T M2 M3."""
    rel = {str(r) for r in (b.get(f"rel_{ponta.lower()}") or ())}
    mola = b.get("mola") or {}
    lib = tuple(f"{g}{ponta}" in rel for g in GDL)
    k = tuple(float(mola.get(f"{g}{ponta}", 0.0) or 0.0) if livre else 0.0 for g, livre in zip(GDL, lib))
    return lib, k


def mestre(mc, jt: int, b: dict, ponta: str, eixos, prox: list) -> int:
    """Nó mestre do corpo rígido da ponta: a junta (sem liberação) ou um nó próprio ligado a ela (registrado)."""
    lib, k = liberacoes(b, ponta)
    if not any(lib):
        return int(jt)
    n = prox[0]
    prox[0] += 1
    mc.juntas[n] = np.array(mc.juntas[jt], float).copy()
    if not hasattr(mc, "casca_rotulas"):
        mc.casca_rotulas = []
    mc.casca_rotulas.append((int(jt), n, np.asarray(eixos, float), lib, k))
    return n


def juntas(m) -> set:
    """Juntas e nós mestres das ligações rotuladas (entram na malha como nós ligados)."""
    return {x for r in getattr(m, "casca_rotulas", None) or () for x in r[:2]}


def aplicar(m, mod, mapa) -> None:
    """Molas entre a junta e o nó mestre (nucleo/molas_par): presos por penalidade, mola parcial pela rigidez."""
    from . import molas_par as MP
    for jt, n, E, lib, k in getattr(m, "casca_rotulas", None) or ():
        a, c = mapa["juntas"][jt], mapa["juntas"][n]
        Em = np.asarray(E, float) @ SAP_PARA_MASTAN.T                      # eixos 1, 2, 3 na malha
        presos = [0.0 if livre else 1.0 for livre in lib]
        MP.adicionar(mod, a, c, MP.matriz(Em, presos), penalidade=True)
        MP.adicionar(mod, a, c, MP.matriz(Em, k))
