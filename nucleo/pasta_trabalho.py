"""Pasta de trabalho do projeto (figuras, relatórios, memórias sugeridas pelo programa).

Antes era sempre "<projeto> - opensees" ao lado do arquivo do usuário, criada sem pedir (17/dez: pastas de projeto de
cliente não podem ganhar pastas novas). Agora, por padrão, fica na pasta local do programa
(%LOCALAPPDATA%\\OpenFriM\\trabalho\\<nome> - <código do caminho>: o mesmo arquivo cai sempre na mesma pasta, então
figuras e relatórios de uma sessão continuam lá na seguinte). Fica ao lado do arquivo quando:
- a pasta "<projeto> - opensees" JÁ existe (projetos antigos continuam como estavam);
- o usuário escolheu isso (Configurações › "Pasta de trabalho ao lado do arquivo"; AO_LADO = True).
Os temporários da análise nunca vão para ela (nucleo.projeto.Projeto.pasta_calculo, pasta temporária do sistema)."""
from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path

AO_LADO = False                    # escolha do usuário (a interface liga conforme as configurações)
SUFIXO = " - opensees"


def ao_lado(arquivo: str | Path) -> Path:
    """A pasta antiga, ao lado do arquivo: "<nome> - opensees"."""
    arquivo = Path(arquivo)
    return arquivo.parent / f"{arquivo.stem}{SUFIXO}"


def raiz_local() -> Path:
    """Onde ficam as pastas de trabalho locais (OPENFRIM_TRABALHO muda; os testes usam uma temporária)."""
    if os.environ.get("OPENFRIM_TRABALHO"):
        return Path(os.environ["OPENFRIM_TRABALHO"])
    base = os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()
    return Path(base) / "OpenFriM" / "trabalho"


def local(arquivo: str | Path) -> Path:
    """Pasta local do arquivo: nome + código curto do caminho completo (dois "modelo.$2k" não se misturam)."""
    arquivo = Path(arquivo)
    chave = os.path.normcase(os.path.abspath(str(arquivo)))
    cod = hashlib.sha1(chave.encode("utf-8")).hexdigest()[:8]
    return raiz_local() / f"{arquivo.stem} - {cod}"


def padrao(arquivo: str | Path) -> Path:
    """Pasta de trabalho de um arquivo (ver o docstring do módulo). Não cria nada."""
    junto = ao_lado(arquivo)
    if AO_LADO or junto.is_dir():
        return junto
    return local(arquivo)
