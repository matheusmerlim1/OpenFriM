"""Uma instância só (17/dez): o 2º clique duplo manda o arquivo para a janela aberta em vez de abrir outro processo."""
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("PySide6.QtNetwork")

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture()
def nome(monkeypatch):
    n = f"OpenFriM-teste-{uuid.uuid4().hex[:8]}"
    monkeypatch.setenv("OPENFRIM_INSTANCIA", n)
    from interface import instancia
    monkeypatch.setattr(instancia, "_TRAVA", None)
    yield n
    if instancia._TRAVA is not None:
        instancia._TRAVA.unlock()


def _outro_processo(nome, *args, espera="20"):
    """python -P -c 'instancia.encaminhar(args)' noutro processo; devolve (código de saída, saída)."""
    cod = ("import sys; sys.path.insert(0, r'%s'); from interface import instancia; "
           "instancia.enviar.__defaults__ = (%s,); print(instancia.encaminhar(sys.argv[1:]))" % (RAIZ, espera))
    env = dict(os.environ, OPENFRIM_INSTANCIA=nome)
    return subprocess.Popen([sys.executable, "-P", "-c", cod, *args], env=env, stdout=subprocess.PIPE, text=True)


def test_segunda_instancia_manda_o_arquivo(nome, tmp_path):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface import instancia
    assert instancia.primeira()                       # esta é a principal (pegou a trava)
    recebidos = []
    srv = instancia.Servidor(recebidos.append)
    assert srv.ok
    arq = tmp_path / "modelo grande ção.$2k"
    p = _outro_processo(nome, str(arq))
    fim = time.monotonic() + 30
    while not recebidos and time.monotonic() < fim:
        QtWidgets.QApplication.processEvents()
        time.sleep(0.02)
    out, _ = p.communicate(timeout=30)
    srv.fechar()
    assert recebidos == [str(arq)]
    assert out.strip() == "True"                     # o 2º processo sai (não abre janela)


def test_sem_principal_abre_normalmente(nome):
    """Ninguém com a trava: o processo vira o principal e abre a própria janela."""
    p = _outro_processo(nome, "x.$2k", espera="1")
    out, _ = p.communicate(timeout=30)
    assert out.strip() == "False"


def test_segunda_sem_arquivo_abre_janela_nova(nome):
    from interface import instancia
    assert instancia.primeira()
    p = _outro_processo(nome, espera="1")
    out, _ = p.communicate(timeout=30)
    assert out.strip() == "False"


def test_janela_recebe_arquivo(tmp_path, monkeypatch):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.modelador import escrever_s2k
    from testes.modelos_grandes import portico
    j = Janela(fora_da_tela=True)
    arq = escrever_s2k(portico(), tmp_path / "p.$2k")
    j._abrindo = True                                # chegou no meio de outra abertura: espera
    j.receber_arquivo(str(arq))
    assert len(j.proj.sap.barras) == 0
    j._abrindo = False
    fim = time.monotonic() + 10
    while len(j.proj.sap.barras) != 3 and time.monotonic() < fim:
        QtWidgets.QApplication.processEvents()
        time.sleep(0.02)
    assert len(j.proj.sap.barras) == 3
    j.modificado = False
    j.close()
