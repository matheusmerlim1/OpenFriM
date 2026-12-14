"""Unidades dos resultados nas tabelas (painel Resultados, barra selecionada, Tabelas de resultados do SAP2000).

As tabelas são montadas nas unidades internas da vista (kN, kN·m, mm, MPa; rotação em rad) com a unidade no nome
da coluna, ex. "F1 (kN)". Aqui a coluna é trocada para a unidade escolhida (nucleo.grafico.OpcoesGrafico — caixa de
unidades no canto da janela): o nome ganha a unidade nova e os números são multiplicados pelo fator. "mm" é
deslocamento nas colunas de deslocamento/flecha e comprimento nas demais (L, estação, coordenadas)."""
from __future__ import annotations

import re

import numpy as np

from nucleo.grafico import UNIDADES

GRANDEZA_DA_UNIDADE = {"kN": "forca", "kN·m": "momento", "MPa": "tensao"}
_COL = re.compile(r"^(?P<nome>.*?)\s*\((?P<un>kN·m|kN|MPa|mm)\)\s*$")
_DESLOC = re.compile(r"^(U[123]|\|U\||Deflection|Limit|δ|Flecha|Desloc)", re.I)


def grandeza_coluna(nome: str) -> tuple[str, str] | None:
    """("F1", "forca") para "F1 (kN)"; None se a coluna não tem unidade conversível."""
    m = _COL.match(nome)
    if not m:
        return None
    un = m["un"]
    if un == "mm":
        return m["nome"], ("desloc" if _DESLOC.match(m["nome"]) else "comprimento")
    return m["nome"], GRANDEZA_DA_UNIDADE[un]


def coluna(nome: str, opc) -> tuple[str, float]:
    """(nome com a unidade escolhida, fator) — fator 1 e o mesmo nome se não há unidade."""
    g = grandeza_coluna(nome)
    if g is None or opc is None:
        return nome, 1.0
    base, gr = g
    un = opc.unidade(gr)
    return f"{base} ({un})", float(UNIDADES[gr][un])


def _vezes(v, f: float):
    if f == 1.0 or isinstance(v, bool) or not isinstance(v, (int, float, np.integer, np.floating)):
        return v
    return float(v) * f


def converter_tabela(tab: tuple, opc) -> tuple:
    """(nome, colunas, linhas) nas unidades internas → nas escolhidas."""
    nome, cols, lin = tab
    pares = [coluna(c, opc) for c in cols]
    fs = [f for _, f in pares]
    if all(f == 1.0 for f in fs):
        return nome, [c for c, _ in pares], lin
    return nome, [c for c, _ in pares], [[_vezes(v, f) for v, f in zip(ln, fs)] for ln in lin]


def texto_unidades(opc) -> str:
    """'kN, kN·m, mm, MPa' para as legendas das tabelas."""
    return ", ".join(dict.fromkeys(opc.unidade(g) for g in ("forca", "momento", "comprimento", "desloc", "tensao")))
