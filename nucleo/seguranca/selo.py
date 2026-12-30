"""Selo HMAC-SHA256 dos caches em disco (cache_disco, pacote_cache): pickle só é lido se foi gravado AQUI.

Por quê: o cache da memória fica na pasta de saída do relatório (às vezes na rede). pickle.load executa código do
arquivo — quem pudesse gravar um .pkl nessa pasta rodaria o que quisesse na máquina de quem gera a memória. Cada
arquivo gravado leva na frente MAGICA + HMAC(chave local, conteúdo); na leitura, selo ausente ou diferente =
arquivo ignorado (como se não houvesse cache: recalcula), sem chegar ao pickle.

Chave local: 32 bytes aleatórios em ~/.openfrim/chave_cache (criada na 1ª vez, só para o usuário; OPENFRIM_CHAVE_LOCAL
troca o arquivo — testes). Sem como gravar a chave: uma do processo (o cache vale só nesta sessão)."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
from pathlib import Path

MAGICA = b"OFSELO1\0"
TAM = len(MAGICA) + 32
VAR = "OPENFRIM_CHAVE_LOCAL"
_chave: dict = {}
_trava = threading.Lock()


def arquivo_chave() -> Path:
    p = os.environ.get(VAR)
    return Path(p) if p else Path.home() / ".openfrim" / "chave_cache"


def _ler_ou_criar(arq: Path) -> bytes:
    try:
        k = arq.read_bytes()
        if len(k) == 32:
            return k
    except OSError:
        pass
    k = secrets.token_bytes(32)
    try:
        arq.parent.mkdir(parents=True, exist_ok=True)
        tmp = arq.with_name(f"{arq.name}.{os.getpid()}.tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(k)
        try:
            os.link(tmp, arq)                     # não troca a chave que outro processo acabou de criar
        except FileExistsError:
            pass
        except OSError:
            os.replace(tmp, arq)
        tmp.unlink(missing_ok=True)
        k2 = arq.read_bytes()
        return k2 if len(k2) == 32 else k
    except OSError:
        return k                                  # sem pasta gravável: chave só deste processo


def chave() -> bytes:
    arq = str(arquivo_chave())
    with _trava:
        k = _chave.get(arq)
        if k is None:
            k = _chave[arq] = _ler_ou_criar(Path(arq))
        return k


def esquecer() -> None:
    """Relê a chave na próxima vez (testes)."""
    with _trava:
        _chave.clear()


def _mac(dados) -> bytes:
    return hmac.new(chave(), dados, hashlib.sha256).digest()


class Escrita:
    """Arquivo aberto para gravar com selo sem montar os bytes na memória (pickle.dump(obj, Escrita(f))): o selo
    vai no lugar reservado no início ao fechar()."""

    def __init__(self, f):
        self.f, self.h = f, hmac.new(chave(), digestmod=hashlib.sha256)
        self.ini = f.tell()
        f.write(b"\0" * TAM)

    def write(self, b):
        self.h.update(b)
        return self.f.write(b)

    def fechar(self) -> None:
        fim = self.f.tell()
        self.f.seek(self.ini)
        self.f.write(MAGICA + self.h.digest())
        self.f.seek(fim)


def selar(dados: bytes) -> bytes:
    return MAGICA + _mac(dados) + dados


def cabecalho(dados) -> bytes:
    """Só o selo (para gravar na frente dos dados sem copiá-los)."""
    return MAGICA + _mac(dados)


def abrir(blob) -> bytes | None:
    """Os dados, se o selo confere; None = sem selo, de outra máquina/usuário ou adulterado."""
    mv = memoryview(blob)
    if len(mv) < TAM or bytes(mv[:len(MAGICA)]) != MAGICA:
        return None
    dados = mv[TAM:]
    if not hmac.compare_digest(bytes(mv[len(MAGICA):TAM]), _mac(dados)):
        return None
    return bytes(dados)
