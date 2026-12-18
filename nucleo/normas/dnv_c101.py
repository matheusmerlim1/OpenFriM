"""DNV-OS-C101 (projeto de estruturas offshore de aço, LRFD) — verificação de barras.

Sec.4 1.3 permite fazer a verificação de membros por outras normas reconhecidas, entre elas o AISC Steel Construction
Manual: usam-se as resistências NOMINAIS da AISC 360 (capítulos E, F e H) divididas pelo fator de material γm da
Sec.2 1.3.3.3 Tabela 2 (ULS 1,15; ALS 1,00), com as cargas majoradas pela Tabela 1 (ver combinacoes.dnv_c101)."""
from __future__ import annotations

from . import aisc360_16

GAMA_M = {"ULS (γm = 1,15)": 1.15, "ALS (γm = 1,00)": 1.00}


def verificar_barra(sec, E, nu, Fy, L, estacoes, metodo: str = "ULS (γm = 1,15)", **_):
    return aisc360_16.verificar_barra(sec, E, nu, Fy, L, estacoes, "LRFD", gama_m=GAMA_M.get(metodo, 1.15))


def preparar_lote(sec, E, nu, Fy, L, metodo: str = "ULS (γm = 1,15)", **_):
    """O preparar_lote da AISC 360 com γm (nucleo.normas.lote)."""
    return aisc360_16.preparar_lote(sec, E, nu, Fy, L, "LRFD", gama_m=GAMA_M.get(metodo, 1.15))
