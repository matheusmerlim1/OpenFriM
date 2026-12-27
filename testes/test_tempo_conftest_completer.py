"""Rodada 45 de tempo (bateria de testes): o conftest (r44) apagava todo widget sem pai deixado pelo teste —
inclusive a lista suspensa de um QCompleter, que não tem pai mas é do completer (ele a apaga quando é destruído).
Apagada duas vezes, o Python caía ao sair (código 139) depois do test_busca_perfil e a metade final do lote 00 da
suíte não rodava. Agora conftest._popup_de_completer a deixa para o dono."""
import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication, QCompleter, QLineEdit, QPushButton

from testes.conftest import _popup_de_completer

RAIZ = Path(__file__).resolve().parent.parent


def test_popup_do_completer_reconhecido():
    _ = QApplication.instance() or QApplication([])
    e = QLineEdit()
    c = QCompleter(["a", "ab"], e)
    e.setCompleter(c)
    pop = c.popup()
    assert pop.parent() is None and _popup_de_completer(pop)
    assert not _popup_de_completer(e) and not _popup_de_completer(QPushButton())
    e.deleteLater()


def test_busca_perfil_sai_sem_cair():
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, "-P", "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider",
                        "testes/test_busca_perfil.py"], cwd=RAIZ, env=env, capture_output=True, text=True,
                       timeout=300)
    assert r.returncode == 0, (r.returncode, r.stdout[-2000:], r.stderr[-2000:])
