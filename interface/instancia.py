"""Uma instância só do OpenFriM (17/dez): dois cliques num .$2k com o programa aberto mandam o arquivo para a janela
que já existe, em vez de abrir outro processo (o usuário clicou 4 vezes num modelo grande e ganhou 4 janelas).

- A 1ª instância pega uma trava (QLockFile na pasta temporária) e escuta num QLocalServer.
- As seguintes, com arquivo na linha de comando, não pegam a trava: esperam o servidor aparecer (a 1ª pode estar
  ainda carregando o Python) e mandam os caminhos em JSON; depois saem sem abrir janela.
- Sem arquivo na linha de comando, a instância seguinte abre normalmente (janela nova, vazia).
Trava de processo que morreu é recuperada pelo próprio QLockFile (confere o PID)."""
from __future__ import annotations

import getpass
import json
import os
import re
import tempfile
import time

from PySide6.QtCore import QLockFile
from PySide6.QtNetwork import QLocalServer, QLocalSocket

_TRAVA: QLockFile | None = None


def nome_servidor() -> str:
    """Nome do servidor local (um por usuário do Windows; OPENFRIM_INSTANCIA troca, para os testes)."""
    base = os.environ.get("OPENFRIM_INSTANCIA") or f"OpenFriM-{getpass.getuser()}"
    return re.sub(r"[^\w\-]", "_", base)


def _arquivo_trava() -> str:
    return os.path.join(tempfile.gettempdir(), nome_servidor() + ".lock")


def primeira() -> bool:
    """Tenta ser a instância principal (pega a trava e a mantém até o processo sair)."""
    global _TRAVA
    if _TRAVA is not None:
        return True
    t = QLockFile(_arquivo_trava())
    t.setStaleLockTime(0)                       # só o PID decide se a trava ficou velha
    if t.tryLock(0):
        _TRAVA = t
        return True
    return False


def enviar(arquivos: list[str], espera: float = 30.0) -> bool:
    """Manda os arquivos para a instância principal. False = nenhuma respondeu no prazo (abrir aqui mesmo)."""
    dados = (json.dumps([os.path.abspath(a) for a in arquivos]) + "\n").encode("utf-8")
    fim = time.monotonic() + espera
    while True:
        s = QLocalSocket()
        s.connectToServer(nome_servidor())
        if s.waitForConnected(500):
            s.write(dados)
            s.flush()
            ok = s.waitForBytesWritten(3000)
            s.disconnectFromServer()
            if s.state() != QLocalSocket.UnconnectedState:
                s.waitForDisconnected(1000)
            return ok
        if time.monotonic() > fim:
            return False
        time.sleep(0.25)


def encaminhar(arquivos: list[str]) -> bool:
    """No início do programa: True = o arquivo foi para a janela já aberta (este processo deve sair)."""
    if primeira():
        return False
    return bool(arquivos) and enviar(arquivos)


class Servidor:
    """Escuta na instância principal; cada caminho recebido vai para ao_receber(caminho) (na thread da tela)."""

    def __init__(self, ao_receber):
        self.ao_receber = ao_receber
        self.srv = QLocalServer()
        QLocalServer.removeServer(nome_servidor())              # servidor de processo morto (só o nome ficou)
        self.ok = self.srv.listen(nome_servidor())
        self.srv.newConnection.connect(self._conexao)
        self._buf: dict[int, bytes] = {}
        self._socks: list = []

    def _conexao(self):
        while self.srv.hasPendingConnections():
            s = self.srv.nextPendingConnection()
            self._buf[id(s)] = b""
            self._socks.append(s)
            s.readyRead.connect(lambda s=s: self._ler(s))
            s.disconnected.connect(lambda s=s: self._fechou(s))

    def _ler(self, s):
        self._buf[id(s)] = self._buf.get(id(s), b"") + bytes(s.readAll())
        b = self._buf[id(s)]
        if b.endswith(b"\n"):
            self._buf[id(s)] = b""
            try:
                caminhos = json.loads(b.decode("utf-8"))
            except ValueError:
                return
            for c in caminhos:
                self.ao_receber(str(c))

    def _fechou(self, s):
        if s not in self._socks:
            return
        if s.bytesAvailable():
            self._ler(s)
        self._buf.pop(id(s), None)
        self._socks.remove(s)
        s.deleteLater()

    def fechar(self):
        """Para de escutar e solta as conexões (sem sinais de objeto já destruído)."""
        for s in self._socks:
            s.blockSignals(True)
            s.abort()
        self._socks.clear()
        self.srv.blockSignals(True)
        self.srv.close()
