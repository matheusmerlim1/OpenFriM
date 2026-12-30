"""Assinatura dos arquivos publicados (pacote do release e manifesto do programa) — formato .sig.

Arquivo <nome>.sig, texto ASCII de 4 linhas:
    OpenFriM-assinatura-1
    <nome do arquivo assinado>
    <SHA-256 do arquivo, hexadecimal minúsculo>
    <assinatura Ed25519 (base64) das 3 linhas acima, cada uma terminada em "\\n">
Assina-se o resumo (não os 200 MB): quem confere lê a assinatura, confere com a chave pública embutida e só então
compara o SHA-256 do arquivo baixado. O nome entra na mensagem: a assinatura de um arquivo não vale para outro.
O instalador (ferramentas/instalador/Instalador.cs) confere o mesmo formato, com a mesma chave."""
from __future__ import annotations

import base64
import binascii
import hashlib
import re
from pathlib import Path

from . import ed25519

CABECALHO = "OpenFriM-assinatura-1"
MAX_SIG = 4096                     # bytes: um .sig maior que isso não é nosso
_SHA = re.compile(r"^[0-9a-f]{64}$")


class AssinaturaInvalida(Exception):
    """Assinatura ausente, malformada ou que não confere com a chave pública do OpenFriM."""


def mensagem(nome: str, sha256: str) -> bytes:
    return f"{CABECALHO}\n{nome}\n{sha256}\n".encode("ascii")


def chave_publica() -> bytes | None:
    """A chave pública embutida (None = ainda não criada: nada é aceito)."""
    from .chave_publica import CHAVE_PUBLICA
    try:
        k = base64.b64decode(CHAVE_PUBLICA.strip(), validate=True)
    except (binascii.Error, ValueError):
        return None
    return k if len(k) == 32 else None


def sha256_arquivo(arq) -> str:
    h = hashlib.sha256()
    with open(arq, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def montar(nome: str, sha256: str, assinatura: bytes) -> str:
    """Texto do .sig (usado por ferramentas/assinar_release.py)."""
    return f"{CABECALHO}\n{nome}\n{sha256}\n{base64.b64encode(assinatura).decode('ascii')}\n"


def conferir_sig(texto: str | bytes, nome: str, chave: bytes | None = None) -> str:
    """SHA-256 autenticado do arquivo `nome` (o .sig confere com a chave). Levanta AssinaturaInvalida."""
    chave = chave if chave is not None else chave_publica()
    if not chave:
        raise AssinaturaInvalida("chave pública do OpenFriM ainda não configurada")
    if isinstance(texto, bytes):
        if len(texto) > MAX_SIG:
            raise AssinaturaInvalida("assinatura grande demais")
        try:
            texto = texto.decode("ascii")
        except UnicodeDecodeError:
            raise AssinaturaInvalida("assinatura malformada") from None
    linhas = texto.replace("\r\n", "\n").split("\n")
    if len(texto) > MAX_SIG or len(linhas) < 4 or linhas[0] != CABECALHO:
        raise AssinaturaInvalida("assinatura malformada")
    if linhas[1] != nome:
        raise AssinaturaInvalida("a assinatura é de outro arquivo")
    if not _SHA.match(linhas[2]):
        raise AssinaturaInvalida("assinatura malformada")
    try:
        sig = base64.b64decode(linhas[3].strip(), validate=True)
    except (binascii.Error, ValueError):
        raise AssinaturaInvalida("assinatura malformada") from None
    if not ed25519.verificar(chave, mensagem(nome, linhas[2]), sig):
        raise AssinaturaInvalida("assinatura não confere com a chave do OpenFriM")
    return linhas[2]


def conferir_arquivo(arq, sig_texto: str | bytes, chave: bytes | None = None, nome: str | None = None) -> None:
    """O arquivo é exatamente o assinado (assinatura válida e SHA-256 igual). Levanta AssinaturaInvalida."""
    arq = Path(arq)
    sha = conferir_sig(sig_texto, nome or arq.name, chave)
    if sha256_arquivo(arq) != sha:
        raise AssinaturaInvalida("o arquivo não é o que foi assinado (SHA-256 diferente)")
