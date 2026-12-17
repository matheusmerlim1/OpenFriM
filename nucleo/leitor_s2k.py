"""Leitura de arquivo de texto do SAP2000 (.$2k / .s2k): tabelas → listas de dicionários.

Formato: linhas 'TABLE:  "NOME"' seguidas de registros 'Campo=valor   Campo="valor com espaço"'.
Linhas longas continuam com ' _' no fim. Números podem vir com vírgula decimal (Windows pt-BR).
"""
from __future__ import annotations

import re
from pathlib import Path

_PAR = re.compile(r'(\w+)=("([^"]*)"|\S+)')


def _valor(txt: str):
    t = txt.strip()
    if t.startswith('"') and t.endswith('"'):
        return t[1:-1]
    try:
        return float(t.replace(",", "."))
    except ValueError:
        return t


def _valor_rapido(t: str):
    """_valor de um campo já separado pela expressão (sem espaços): número sem vírgula vai direto ao float; o resto
    (texto entre aspas, vírgula decimal, palavra) cai no _valor — resultado igual, ~3× mais rápido (17/dez)."""
    if t[0] == '"':
        return _valor(t)
    try:
        return float(t)
    except ValueError:
        return _valor(t)


def ler_tabelas(caminho: str | Path, progresso=None) -> dict[str, list[dict]]:
    """Tabelas do arquivo. progresso(k, n, etapa): chamado a cada 20 000 linhas (barra da janela, 17/dez)."""
    texto = Path(caminho).read_text(encoding="utf-8", errors="replace")
    tabelas: dict[str, list[dict]] = {}
    atual = None
    pendente = ""
    linhas = texto.splitlines()
    n = len(linhas)
    for k, linha in enumerate(linhas):
        if progresso is not None and not k % 20000:
            progresso(k, n, "Lendo as tabelas")
        if linha.startswith("TABLE:"):
            atual = linha.split('"')[1]
            tabelas.setdefault(atual, [])
            continue
        if atual is None:
            continue
        s = linha.rstrip()
        if s.endswith(" _"):
            pendente += s[:-2] + " "
            continue
        s = pendente + s
        pendente = ""
        if not s.strip():
            continue
        reg = {k: _valor_rapido(v) for k, v, _ in _PAR.findall(s)}
        if reg:
            tabelas[atual].append(reg)
    return tabelas
