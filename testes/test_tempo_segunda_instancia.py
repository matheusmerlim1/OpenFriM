"""Rodada 8 de tempo (18/dez): 2º clique duplo num .$2k com o programa aberto.

O 2º processo carregava a interface inteira (PyVista/VTK, ~1,5–2 s) só para mandar o caminho à janela aberta; agora
o ponto de entrada encaminha antes (instancia.encaminhar_cedo): ~2,0 → ~0,35 s. Sem QApplication o flush() já
escreve tudo e waitForBytesWritten devolvia False — o envio contava como falho e o arquivo ia 2× (abria 2× na
janela): o envio vale quando não sobra nada para escrever.
"""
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

from interface import instancia  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]


def _antigo(argv):
    """O que main() fazia com a linha de comando (cópia do código de antes)."""
    args = argv[1:]
    saida = None
    if "--print" in args:
        k = args.index("--print")
        saida = args[k + 1]
        del args[k:k + 2]
    opc = {}
    for chave in ("--vista", "--combo", "--motor"):
        if chave in args:
            k = args.index(chave)
            opc[chave] = args[k + 1]
            del args[k:k + 2]
    aisc = "--aisc" in args
    args = [a for a in args if a != "--aisc"]
    return args, opc, aisc, saida


@pytest.mark.parametrize("argv", [["p"], ["p", "m.$2k"], ["p", "m.$2k", "--aisc", "--vista", "Razão AISC", "--print",
                                                         "o.png"], ["p", "--combo", "C 1", "--motor", "interno", "a"],
                                  ["p", "a.$2k", "b.$2k"]])
def test_argumentos_iguais_ao_main_antigo(argv):
    assert instancia.argumentos(list(argv)) == _antigo(list(argv))


@pytest.fixture()
def nome(monkeypatch):
    n = f"OpenFriM-teste-{uuid.uuid4().hex[:8]}"
    monkeypatch.setenv("OPENFRIM_INSTANCIA", n)
    monkeypatch.setattr(instancia, "_TRAVA", None)
    yield n
    if instancia._TRAVA is not None:
        instancia._TRAVA.unlock()


def test_print_nem_pega_a_trava(nome):
    assert not instancia.encaminhar_cedo(["p", "m.$2k", "--print", "o.png"])
    assert instancia._TRAVA is None
    assert not instancia.encaminhar_cedo(["p", "m.$2k", "--print"])          # incompleta: main() decide
    assert instancia._TRAVA is None


def test_primeira_pega_a_trava_e_main_nao_encaminha_de_novo(nome):
    assert not instancia.encaminhar_cedo(["p", "m.$2k"]) and instancia._TRAVA is not None
    assert not instancia.encaminhar(["m.$2k"])                                # a de main(): já é a principal


def test_ponto_de_entrada_encaminha_antes_da_interface():
    txt = (RAIZ / "opensees_interface.py").read_text(encoding="utf-8")
    assert txt.index("copia_local.lancar") < txt.index("encaminhar_cedo") < txt.index("from interface.app import")


def test_segundo_processo_manda_uma_vez_e_sai_sem_carregar_a_janela(nome, tmp_path):
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    assert instancia.primeira()
    recebidos = []
    srv = instancia.Servidor(recebidos.append)
    cod = ("import sys, time; t = time.perf_counter(); sys.path.insert(0, r'%s'); from interface import instancia; "
           "r = instancia.encaminhar_cedo(sys.argv); "
           "print(r, 'interface.app' in sys.modules, 'pyvista' in sys.modules, round(time.perf_counter() - t, 2))"
           % RAIZ)
    arq = tmp_path / "modelo ção.$2k"
    env = dict(os.environ, OPENFRIM_INSTANCIA=nome)
    p = subprocess.Popen([sys.executable, "-P", "-c", cod, str(arq)], env=env, stdout=subprocess.PIPE, text=True)
    fim = time.monotonic() + 30
    while p.poll() is None and time.monotonic() < fim:
        app.processEvents()
        time.sleep(0.02)
    for _ in range(20):                                   # o que ainda estiver chegando
        app.processEvents()
        time.sleep(0.02)
    out, _ = p.communicate(timeout=30)
    srv.fechar()
    r, com_janela, com_pyvista, seg = out.split()
    assert r == "True" and com_janela == com_pyvista == "False"
    assert recebidos == [str(arq)]                        # uma vez só (antes ia 2×)
    assert float(seg) < 10.0                              # medido: ~0,3 s (limite folgado)
