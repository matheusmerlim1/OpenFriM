"""Queda silenciosa (código 127 / 0xC0000409, sem traceback) de testes/test_animacao.py na passagem do 2º para o 3º
teste (25/dez): a verificação automática ("Razão (norma)") roda num QThread filho da janela; o conftest apaga cada
janela no fim do teste e o Qt aborta ao destruir um QThread ainda rodando ("QThread: Destroyed while thread is still
running"). No programa, o mesmo acontecia ao fechar a janela logo depois de rodar. Agora closeEvent espera os trabalhos
em segundo plano (AnaliseMixin.esperar_trabalhos) e descarta o resultado que chegar depois."""
import os
import subprocess
import sys
import threading

import pytest

QtWidgets = pytest.importorskip("PySide6.QtWidgets")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_fechar_com_trabalho_rodando_espera_e_descarta(app, tmp_path):
    from PySide6.QtCore import QCoreApplication, QEvent
    from interface.app import Janela
    from nucleo.projeto import Projeto
    w = Janela(fora_da_tela=True)
    w._carregar(Projeto.novo(tmp_path))
    liberar, chamou, fim = threading.Event(), [], []
    w._em_segundo_plano(lambda: liberar.wait(5) or "ok", chamou.append)
    th = w._threads[-1][0]
    th.finished.connect(lambda: fim.append(1))
    threading.Timer(0.3, liberar.set).start()      # o trabalho só termina depois do close() começar
    w.modificado = False
    w.close()
    assert not th.isRunning()                       # close() esperou o trabalho
    w.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)   # apagar a janela não derruba o processo
    app.processEvents()
    assert chamou == []                             # janela fechada não recebe o resultado


def test_test_animacao_inteiro_num_processo():
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, "-P", "-X", "faulthandler", "-m", "pytest", "-q", "--no-header",
                        "-p", "no:cacheprovider", os.path.join("testes", "test_animacao.py")],
                       cwd=RAIZ, env=env, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, (r.returncode, r.stdout[-2000:], r.stderr[-2000:])
