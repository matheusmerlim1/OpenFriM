"""Feixe de tubos (seção com "Tubos" > 1 ou "FeixeOffsets") na vista em LINHAS: a barra é um feixe, não um tubo só
(pedido de 19/dez). Marca discreta: um contorno claro e largo por baixo da linha da barra (sem texto sobre o modelo)
e, com os números das barras ligados, "×N" ao lado do número. Nos perfis 3D o feixe já aparece com os N tubos
(nucleo.perfil_3d.aneis_3d)."""
from __future__ import annotations

import numpy as np

COR_CONTORNO = "#b0bec5"           # cinza-azulado claro: aparece em fundo claro e escuro sem competir com as cores
LARGURA = 13                       # a linha da barra tem 4 a 6 px


def n_tubos(s: dict | None) -> int:
    """Quantos tubos a seção tem (1 = não é feixe)."""
    if not s:
        return 1
    if s.get("FeixeOffsets"):
        from nucleo.feixe_conjunto import offsets
        return max(1, len(offsets(s)))
    try:
        return max(1, int(float(s.get("Tubos", 1) or 1)))
    except (TypeError, ValueError):
        return 1


def tubos_por_barra(m) -> dict[int, int]:
    """{barra: nº de tubos} só das barras que são feixe (seção com 2 ou mais tubos)."""
    por_secao = {nome: n_tubos(s) for nome, s in m.secoes.items()}
    if not any(n > 1 for n in por_secao.values()):    # r55: sem seção-feixe, sem passar por todas as barras
        return {}
    return {f: por_secao[b.get("secao")] for f, b in m.barras.items() if por_secao.get(b.get("secao"), 1) > 1}


def sufixo(feixes: dict, f) -> str:
    """" ×N" para o número da barra que é feixe; "" senão."""
    n = feixes.get(int(f), 1) if feixes else 1
    return f" ×{n}" if n > 1 else ""


def marcar_feixes(j, pl, pts, elem, barra_de) -> int:
    """Contorno das barras-feixe por baixo das linhas. barra_de[k] = barra do elemento k. Devolve quantos elementos
    foram marcados (0 = nenhum feixe; nada é desenhado)."""
    from interface.janela.plotter_lote import memo        # figuras de um lote: 1× por modelo
    feixes = memo(j, "tubos_por_barra", j.proj.sap, lambda: tubos_por_barra(j.proj.sap))
    if not feixes or not len(elem):
        return 0
    sel = np.array([int(f) in feixes for f in np.asarray(barra_de).tolist()], bool)
    if not sel.any():
        return 0
    contorno = j._linhas(pts, np.asarray(elem)[sel])
    ator = pl.add_mesh(contorno, color=COR_CONTORNO, line_width=LARGURA, pickable=False, name="feixe_contorno",
                       lighting=False)
    mp = ator.GetMapper()                       # por trás da linha da barra, no mesmo lugar (sem briga de profundidade)
    mp.SetResolveCoincidentTopologyToPolygonOffset()
    mp.SetRelativeCoincidentTopologyLineOffsetParameters(0.0, 8.0)
    return int(sel.sum())
