"""Queda (código 139) ao fim de uma animação cujo alvo não tem pai (24/dez): o passo da animação guarda o próprio
widget; sem outra referência, o widget era apagado dentro da destruição da animação (filha dele) e o Python caía
com access violation — a suíte caía ao começar test_renomear_cargas_ui depois de test_qa_concreto (a BarraRazao
solta do teste da laje). Cada caso roda num subprocesso: a queda derrubaria o pytest inteiro."""
import os
import subprocess
import sys
import textwrap

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SCRIPT = textwrap.dedent("""
    import os, time
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6 import QtWidgets
    app = QtWidgets.QApplication([])
    from interface import animacao_cfg as A
    from interface.concreto_avisos import BarraRazao

    def solta():
        b = BarraRazao()                      # sem pai e sem referência fora do passo da animação
        b.definir(0.7, "0,700")
        w = QtWidgets.QWidget()
        A.animar(w, 50, lambda t: w.objectName())
    solta()
    fim = time.time() + 1.5
    while time.time() < fim:
        app.processEvents()
        time.sleep(0.01)
    assert not A._vivas and not A._presos, (A._vivas, A._presos)
    print("ok")
""")


def _ambiente():
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONIOENCODING="utf-8")
    env.pop("OPENFRIM_SEM_ANIMACAO", None)
    return env


def test_animacao_de_widget_sem_pai_termina_sem_cair():
    r = subprocess.run([sys.executable, "-P", "-c", SCRIPT], cwd=RAIZ, env=dict(_ambiente(), PYTHONPATH=RAIZ),
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "ok" in r.stdout, (r.returncode, r.stdout[-500:], r.stderr[-2000:])


def test_qa_concreto_seguido_de_renomear_cargas_nao_cai():
    r = subprocess.run([sys.executable, "-P", "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider",
                        "testes/test_qa_concreto.py", "testes/test_renomear_cargas_ui.py"],
                       cwd=RAIZ, env=_ambiente(), capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, (r.returncode, r.stdout[-1500:], r.stderr[-1500:])
