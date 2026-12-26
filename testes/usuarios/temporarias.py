"""Pastas temporárias dos usuários simulados (projeto, arquivos salvos, cópia para o SAP2000, configuração).

Cada roteiro cria as suas com prefixo usim_ em %TEMP%; antes ficavam lá para sempre (~130 por rodada da bateria).
Agora toda pasta criada por `nova` é registrada e `limpar` apaga as do processo (rodar() no fim do roteiro, os testes
no finally e um atexit para o que sobrar). `antigas` acha as que ficaram de rodadas anteriores (só nomes usim_*).
r43: o nome leva o PID (usim_proj_<pid>-…) e `antigas` só devolve as de processo morto (o faulthandler da bateria
sai com os._exit num travamento e quem roda mata de fora — sem atexit); `limpar_antigas` no início da bateria."""
from __future__ import annotations

import atexit
import os
import shutil
import tempfile
from pathlib import Path

PREFIXOS = ("usim_proj_", "usim_arq_", "usim_sap_", "usim_")
_CRIADAS: list[Path] = []


def nova(prefixo: str) -> Path:
    """Cria uma pasta temporária com o prefixo (um de PREFIXOS) e a registra para `limpar`."""
    if not prefixo.startswith(PREFIXOS):
        raise ValueError(f"prefixo fora dos usuários simulados: {prefixo}")
    p = Path(tempfile.mkdtemp(prefix=f"{prefixo}{os.getpid()}-"))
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


def antigas(idade_s: float = 3600.0, raiz=None, **kw) -> list[Path]:
    """Pastas usim_* deixadas em %TEMP% por rodadas anteriores, sem mudança há mais de `idade_s` e com o processo
    dono morto (nucleo/temporarios_calculo.orfas; uma rodada em curso noutro processo continua intocada). Só
    diretórios cujo nome começa por um dos PREFIXOS."""
    from nucleo.temporarios_calculo import orfas
    return [p for p in orfas(raiz, idade_s, prefixos=PREFIXOS, **kw) if p not in _CRIADAS]


def limpar_antigas(idade_s: float = 3600.0, raiz=None) -> int:
    """Apaga as `antigas`; devolve quantas sumiram."""
    n = 0
    for p in antigas(idade_s, raiz):
        shutil.rmtree(p, ignore_errors=True)
        n += not p.exists()
    return n


atexit.register(limpar)
