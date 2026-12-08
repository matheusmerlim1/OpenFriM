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


def ler_tabelas(caminho: str | Path) -> dict[str, list[dict]]:
    texto = Path(caminho).read_text(encoding="utf-8", errors="replace")
    tabelas: dict[str, list[dict]] = {}
    atual = None
    pendente = ""
    for linha in texto.splitlines():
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
        reg = {m.group(1): _valor(m.group(2)) for m in _PAR.finditer(s)}
        if reg:
            tabelas[atual].append(reg)
    return tabelas
