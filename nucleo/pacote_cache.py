"""Pacote do cache em disco: os itens novos de um relatório num arquivo só, com índice (tempo-59).

Por quê: cada arquivo recém-gravado passa pelo antivírus na 1ª leitura (~4,5 ms; medido: 300 PNG 1,3 s, o mesmo
conteúdo num arquivo só ~10 ms). O relatório do andaime do usuário simulado (224 análises) guarda 946 figuras = 1 892
arquivos (.pkl + .png) e a 2ª geração, noutro processo, levava ~12 s só para abri-los (a 3ª, 1,3 s). Agora as
figuras novas de um relatório vão para UM arquivo ``pacote-<pid>-<ns>.ofp`` na pasta do tipo.

Formato: ``OFPAC2\\0\\0`` | os bytes de cada parte, em sequência | índice (pickle {chave: ((início, tamanho), …)}) |
início do índice (8 bytes, little-endian) | ``OFPACFIM``. r64: o índice e cada parte levam o selo HMAC local
(seguranca/selo) — pacote de outra máquina ou adulterado não chega ao pickle (é ignorado: a figura é refeita).
Gravado como .tmp e renomeado no fim (quem lê nunca vê um pacote pela metade; um .tmp largado por queda do
programa não é lido e sai na poda do cache).

Leitura: o índice de todos os pacotes da pasta é lido 1× por processo (esquecer() faz reler — início de cada
relatório, para ver os de outros processos); o mais novo vence se a mesma chave estiver em dois."""
from __future__ import annotations

import os
import pickle
import struct
import threading
import time
from pathlib import Path

from .seguranca import selo

CABECA = b"OFPAC2\0\0"
FIM = b"OFPACFIM"
EXT = ".ofp"
MAX_PARTE = 1 << 30               # 1 GB: posição absurda num índice = pacote ruim

_trava = threading.Lock()
_indices: dict = {}               # pasta (str) → {chave: (arquivo, ((início, tamanho), …))}
_tocados: set = set()             # pacotes com a data de uso já marcada neste processo (até esquecer())


def _tocar(arq) -> bool:
    """Marca o último uso do pacote (poda do cache) 1× por processo; False = o pacote não existe mais."""
    if arq in _tocados:
        return True
    try:
        os.utime(arq)
    except OSError:
        return False
    _tocados.add(arq)
    return True


class Escritor:
    """Pacote novo na pasta. parte(chave, k, bytes): a parte k (0..n-1) de um item; o item vai ao arquivo quando
    as n partes chegaram (de threads diferentes: o PNG vem da thread da compressão, os metadados da tela)."""

    def __init__(self, pasta, n_partes: int = 1):
        self.pasta = Path(pasta)
        self.n = n_partes
        self.final = self.pasta / f"pacote-{os.getpid()}-{time.time_ns()}{EXT}"
        self.tmp = self.final.with_name(self.final.name + ".tmp")
        self._f = None
        self._pos = 0
        self._pend: dict = {}
        self.indice: dict = {}
        self._t = threading.Lock()
        self._fechado = False

    def tem(self, ch) -> bool:
        with self._t:
            return ch in self.indice or ch in self._pend

    def parte(self, ch, k: int, dados: bytes) -> None:
        with self._t:
            if self._fechado or ch in self.indice:     # depois de fechar (PNG atrasado): fica de fora
                return
            p = self._pend.setdefault(ch, [None] * self.n)
            p[k] = bytes(dados)
            if any(x is None for x in p):
                return
            del self._pend[ch]
            try:
                if self._f is None:
                    self.pasta.mkdir(parents=True, exist_ok=True)
                    self._f = open(self.tmp, "wb")
                    self._f.write(CABECA)
                    self._pos = len(CABECA)
                pos = []
                for x in p:
                    x = selo.selar(x)
                    self._f.write(x)
                    pos.append((self._pos, len(x)))
                    self._pos += len(x)
                self.indice[ch] = tuple(pos)
            except OSError:                       # falha de disco não para o relatório: só não guarda
                self._falhou()

    def _falhou(self):
        if self._f is not None:
            try:
                self._f.close()
            except OSError:
                pass
        self._f = None
        self.indice = {}
        self.tmp.unlink(missing_ok=True)

    def fechar(self) -> Path | None:
        """Índice no fim e o nome final; o índice entra no que este processo já leu da pasta. None = nada gravado."""
        with self._t:
            self._fechado = True
            self._pend.clear()
            if self._f is None or not self.indice:
                self._falhou()
                return None
            try:
                ind = selo.selar(pickle.dumps(self.indice, protocol=5))
                self._f.write(ind)
                self._f.write(struct.pack("<Q", self._pos))
                self._f.write(FIM)
                self._f.close()
                self._f = None
                os.replace(self.tmp, self.final)
            except OSError:
                self._falhou()
                return None
        with _trava:
            ja = _indices.get(str(self.pasta))
            if ja is not None:
                ja.update({ch: (self.final, pos) for ch, pos in self.indice.items()})
        return self.final


def ler_indice(arq) -> dict | None:
    """{chave: ((início, tamanho), …)} do pacote; None = não é um pacote inteiro."""
    try:
        with open(arq, "rb") as f:
            if f.read(len(CABECA)) != CABECA:
                return None
            f.seek(-16, os.SEEK_END)
            fim = f.read(16)
            if fim[8:] != FIM:
                return None
            ini = struct.unpack("<Q", fim[:8])[0]
            tam = f.seek(0, os.SEEK_END) - 16 - ini
            if ini < len(CABECA) or tam <= 0:
                return None
            f.seek(ini)
            dados = selo.abrir(f.read(tam))
            if dados is None:
                return None
            ind = pickle.loads(dados)
        return ind if isinstance(ind, dict) else None
    except (OSError, pickle.PickleError, EOFError, ValueError, struct.error, TypeError, AttributeError,
            ImportError, IndexError):
        return None


def indice(pasta) -> dict:
    """Chave → (arquivo, posições) de todos os pacotes da pasta (lido 1× por processo, até esquecer())."""
    k = str(pasta)
    with _trava:
        ja = _indices.get(k)
    if ja is not None:
        return ja
    tudo: dict = {}
    try:
        arqs = sorted((e.stat().st_mtime_ns, e.path) for e in os.scandir(pasta)
                      if e.name.endswith(EXT) and e.is_file())
    except OSError:
        arqs = []
    for _, a in arqs:                              # do mais velho ao mais novo: o mais novo vence
        ind = ler_indice(a)
        if ind:
            tudo.update({ch: (Path(a), pos) for ch, pos in ind.items()})
    with _trava:
        return _indices.setdefault(k, tudo)


def esquecer(pasta=None) -> None:
    with _trava:
        _tocados.clear()
        if pasta is None:
            _indices.clear()
        else:
            _indices.pop(str(pasta), None)


def tem(pasta, ch) -> bool:
    """O item está num pacote que ainda existe? Marca o último uso do pacote (poda do cache)."""
    e = indice(pasta).get(ch) if ch is not None else None
    return e is not None and _tocar(e[0])


def ler(pasta, ch) -> tuple | None:
    """As partes do item (bytes), ou None (não há, pacote apagado ou ilegível)."""
    e = indice(pasta).get(ch) if ch is not None else None
    if e is None:
        return None
    try:
        with open(e[0], "rb") as f:
            out = []
            for ini, n in e[1]:
                f.seek(ini)
                x = selo.abrir(f.read(n)) if n <= MAX_PARTE else None
                if x is None:
                    return None
                out.append(x)
        _tocar(e[0])
        return tuple(out)
    except OSError:
        return None
