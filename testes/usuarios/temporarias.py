"""Pastas temporárias dos usuários simulados (projeto, arquivos salvos, cópia para o SAP2000, configuração).

Cada roteiro cria as suas com prefixo usim_ em %TEMP%; antes ficavam lá para sempre (~130 por rodada da bateria).
Agora toda pasta criada por `nova` é registrada e `limpar` apaga as do processo (rodar() no fim do roteiro, os testes
no finally e um atexit para o que sobrar). `antigas` acha as que ficaram de rodadas anteriores (só nomes usim_*)."""
from __future__ import annotations

import atexit
import os
import shutil
import tempfile
import time
from pathlib import Path

PREFIXOS = ("usim_proj_", "usim_arq_", "usim_sap_", "usim_")
_CRIADAS: list[Path] = []


def nova(prefixo: str) -> Path:
    """Cria uma pasta temporária com o prefixo (um de PREFIXOS) e a registra para `limpar`."""
    if not prefixo.startswith(PREFIXOS):
        raise ValueError(f"prefixo fora dos usuários simulados: {prefixo}")
    p = Path(tempfile.mkdtemp(prefix=prefixo))
    _CRIADAS.append(p)
    return p


def criadas() -> list[Path]:
    """As pastas registradas e ainda não apagadas (cópia)."""
    return list(_CRIADAS)


def limpar(manter=()) -> int:
    """Apaga as pastas criadas por este processo (menos as de `manter`); devolve quantas sumiram."""
    fica = {Path(m) for m in manter}
    n = 0
    for p in list(_CRIADAS):
        if p in fica:
            continue
        shutil.rmtree(p, ignore_errors=True)
        if not p.exists():
            _CRIADAS.remove(p)
            n += 1
    return n


def antigas(idade_s: float = 3600.0, raiz=None) -> list[Path]:
    """Pastas usim_* deixadas em %TEMP% por rodadas anteriores, sem mudança há mais de `idade_s` (uma rodada em
    curso noutro processo continua intocada). Só diretórios cujo nome começa por um dos PREFIXOS."""
    raiz = Path(raiz or tempfile.gettempdir())
    agora = time.time()
    out = []
    for p in raiz.iterdir():
        if not p.name.startswith(PREFIXOS) or not p.is_dir() or p in _CRIADAS:
            continue
        try:
            if agora - os.stat(p).st_mtime > idade_s:
                out.append(p)
        except OSError:
            pass
    return sorted(out)


atexit.register(limpar)
