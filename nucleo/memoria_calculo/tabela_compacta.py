"""Tabela larga legível na memória (21/dez: a tabela "Chumbadores por apoio" saiu com 22 colunas espremidas, números
quebrados letra a letra). compactar() prepara a tabela de um módulo de verificação para o Word:
- tira as colunas sem valor em nenhuma linha ("–", vazio, None);
- coluna de texto longo (chumbador especificado, verificação que governa, observação) vira código curto (a), (b)…
  com a legenda abaixo da tabela — um texto repetido em várias linhas aparece uma vez só;
- com mais de MAX_COLUNAS colunas, parte em blocos que repetem a 1ª coluna (identificação da linha)."""
from __future__ import annotations

MAX_COLUNAS = 9                 # colunas por tabela em A4 retrato com fonte 7
TEXTO_LONGO = 28                # texto maior que isto (em alguma linha) vai para a legenda
VAZIOS = ("", "–", "-", "None")


def _vazia(v) -> bool:
    return v is None or (isinstance(v, str) and v.strip() in VAZIOS)


def _codigo(k: int) -> str:
    """0 → (a), 25 → (z), 26 → (aa)…"""
    s = ""
    k += 1
    while k:
        k, r = divmod(k - 1, 26)
        s = chr(97 + r) + s
    return f"({s})"


def compactar(cols: list, lin: list[list]) -> tuple[list[tuple[list, list[list]]], list[str]]:
    """(cols, linhas) → ([(colunas, linhas) de cada bloco], linhas da legenda "(a) col: texto")."""
    usar = [k for k in range(len(cols)) if k == 0 or not all(_vazia(x[k]) for x in lin)]
    cols = [cols[k] for k in usar]
    lin = [[x[k] for k in usar] for x in lin]
    legenda, codigos = [], {}
    for k in range(1, len(cols)):
        if not any(isinstance(x[k], str) and len(x[k]) > TEXTO_LONGO for x in lin):
            continue
        for x in lin:
            v = x[k]
            if _vazia(v):
                continue
            chave = (cols[k], v)
            if chave not in codigos:
                codigos[chave] = _codigo(len(codigos))
                legenda.append(f"{codigos[chave]} {cols[k]}: {v}")
            x[k] = codigos[chave]
    if len(cols) <= MAX_COLUNAS:
        return [(cols, lin)], legenda
    blocos, passo = [], MAX_COLUNAS - 1
    for i in range(1, len(cols), passo):
        ks = [0, *range(i, min(i + passo, len(cols)))]
        blocos.append(([cols[k] for k in ks], [[x[k] for k in ks] for x in lin]))
    return blocos, legenda
