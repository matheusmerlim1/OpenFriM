"""Nenhum arquivo versionado pode ficar com marcas de conflito de merge (<<<<<<< / >>>>>>>).

Regressão de 23/dez/2026: docs/app/index.html foi publicado com 6 blocos de marcas, de merges resolvidos
com "--ours" sobre um arquivo que já tinha marcas.
"""
import re
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EXTS = {".py", ".html", ".js", ".css", ".json", ".md", ".txt", ".toml", ".yml", ".yaml"}
MARCA = re.compile(r"^(<{7} |>{7} )", re.M)


def test_nenhum_arquivo_com_marcas_de_conflito():
    nomes = subprocess.run(["git", "ls-files"], cwd=RAIZ, capture_output=True, text=True, check=True).stdout.split("\n")
    ruins = []
    for nome in nomes:
        p = RAIZ / nome
        if p.suffix.lower() not in EXTS or not p.is_file():
            continue
        if MARCA.search(p.read_text(encoding="utf-8", errors="ignore")):
            ruins.append(nome)
    assert not ruins, ruins
