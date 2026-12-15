"""Ferramentas de esboço do SOLIDWORKS sobre o esboço do modelo (m.esboco):

Desenhar: linha de centro / de construção, linha a partir do ponto médio, retângulo de canto / pelo centro / por 3
pontos, ponto, círculo, arco pelo centro, arco por 3 pontos, arco tangente.
Editar: aparar (aparo inteligente: clica no trecho que sai), estender (até a próxima entidade), deslocar entidades
(offset, com cantos unidos), espelhar (com relação simétrica), padrão linear e circular, converter entidades
(barras do modelo / linhas de outro plano projetadas no plano), alternar construção.

As relações que o SOLIDWORKS cria sozinho também são criadas (retângulo: horizontais/verticais; 3 pontos:
perpendicular/paralelas; ponto médio; tangente; simétrica no espelho).
Coordenadas 2D (u, v) no plano do esboço; tudo é gravado em 3D.
"""

from __future__ import annotations
import numpy as np
from nucleo.esboco import Plano, esboco_do_modelo, intersecao_2d, nova_linha  # noqa: F401 (reexportado)
from nucleo.esboco_rel import novo_id  # noqa: F401 (reexportado)
from nucleo.geo_esboco.entidades import (  # noqa: F401
    TOL,
    _ang,
    _base,
    _linha,
    _quadrilatero,
    _rel,
    arco_3pontos,
    arco_centro,
    arco_tangente,
    cantos_retangulo_3p,
    cantos_retangulo_centro,
    circulo,
    circuncentro,
    linha,
    linha_ponto_medio,
    novo_arco,
    novo_ponto,
    ponto,
    retangulo_3pontos,
    retangulo_canto,
    retangulo_centro)
from nucleo.geo_esboco.arcos import (  # noqa: F401
    _entidades_plano,
    _inter_circ_circ,
    _inter_reta_circ,
    _no_arco2,
    _no_plano,
    angulo_no_arco,
    eixos_arco,
    ponto_no_arco,
    pontos_arco,
    varredura)
from nucleo.geo_esboco.aparar import aparar, cortes_arco, cortes_linha, estender, trecho_aparar  # noqa: F401
from nucleo.geo_esboco.transformar import (  # noqa: F401
    _copiar,
    _fechada,
    _inter_retas,
    _ordenar_cadeia,
    alternar_construcao,
    converter_entidades,
    deslocar,
    espelhar,
    padrao_circular,
    padrao_linear)


# ---------------------------------------------------------------- deslocar / espelhar / padrões


def segmentos_arco_membro(o, passo_graus: float = 10.0) -> list[tuple[np.ndarray, np.ndarray]]:
    """Arco → segmentos retos para virar barras (membro curvo discretizado)."""
    P = pontos_arco(o, passo_graus)
    return [(P[k], P[k + 1]) for k in range(len(P) - 1)]


def membro_arcos(m, indices: list[int], perfil: str, passo_graus: float = 10.0, cardinal: int | None = None,
                 ang: float | None = None, material: str | None = None) -> list[int]:
    """Arcos/círculos do esboço → barras retas (segmentos de no máximo passo_graus) com o perfil."""
    from .modelador import secao_para
    e = esboco_do_modelo(m)
    perfil = secao_para(m, perfil, material)
    segs = []
    for k in indices:
        o = e["arcos"][k]
        if o.get("construcao"):
            raise ValueError(f"A{o['id']} é de construção — não vira membro")
        segs += segmentos_arco_membro(o, passo_graus)
        o["perfil"] = perfil
    from nucleo.esboco_modelo.membros import aplicar_perfil_trechos
    novas, trocadas = aplicar_perfil_trechos(m, segs, perfil, tol=1.0) if segs else ([], [])
    from .esboco import alinhar_barras
    alinhar_barras(m, novas + trocadas, cardinal, ang)          # arco que já era membro: troca o perfil das barras
    return novas
