"""Temporizadores e respostas em 2º plano que sobreviviam à janela (25/dez).

- ``QTimer.singleShot(ms, lambda: ...)`` sem objeto de contexto: o Qt não sabe a quem o lambda pertence e o chama
  mesmo com a janela (ou o editor) já apagada — ``RuntimeError: Internal C++ object already deleted`` (procurar
  atualização 2,5 s depois de abrir, reabrir arquivo 300 ms depois, caixa de erro, prévia da cota, ferramentas do
  esboço, renomear na árvore do estudo P-M, que ainda lia o texto do editor já destruído). Com o contexto o Qt
  descarta o disparo. Método ligado de QObject já leva o contexto (PySide6) — só o lambda precisa.
- ``Procurador`` (atualização) era filho da janela e a thread Python emitia nele depois que ela podia ter sido
  apagada; agora fica sem pai (a thread o segura) e quem recebe é um método da janela, desligado quando ela some;
  janela fechada não abre o diálogo.
"""
import ast
import os
import threading
import time

import pytest

QtWidgets = pytest.importorskip("PySide6.QtWidgets")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# lambdas sem objeto Qt nenhum (só estruturas Python): não há o que apagar
SEM_QT = {"interface/animacao_cfg.py"}


def _singleshots_sem_contexto():
    achados = []
    for pasta in ("interface", "nucleo"):
        for dp, _, arqs in os.walk(os.path.join(RAIZ, pasta)):
            for a in arqs:
                if not a.endswith(".py"):
                    continue
                p = os.path.join(dp, a)
                rel = os.path.relpath(p, RAIZ).replace("\\", "/")
                arv = ast.parse(open(p, encoding="utf-8").read())
                for n in ast.walk(arv):
                    if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                            and n.func.attr == "singleShot" and len(n.args) == 2
                            and isinstance(n.args[1], ast.Lambda) and rel not in SEM_QT):
                        achados.append(f"{rel}:{n.lineno}")
    return achados


def test_nenhum_singleshot_com_lambda_sem_contexto():
    assert _singleshots_sem_contexto() == []


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_lambda_sem_contexto_quebra_e_com_contexto_nao(app):
    """O comportamento do PySide6 que o teste acima trava (se mudar, o teste avisa)."""
    from PySide6.QtCore import QCoreApplication, QEvent, QTimer
    chamou = []
    w1, w2 = QtWidgets.QWidget(), QtWidgets.QWidget()
    QTimer.singleShot(0, w1, lambda: chamou.append(w1.isVisible()))
    QTimer.singleShot(0, w2.isVisible)               # método ligado: contexto implícito
    w1.deleteLater()
    w2.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    for _ in range(5):
        app.processEvents()
    assert chamou == []


def _esperar_resposta(app, procurar, fechar, apagar, monkeypatch):
    from PySide6.QtCore import QCoreApplication, QEvent
    from interface import atualizacao_ui as U
    from interface.app import Janela
    vistos, erros = [], []
    monkeypatch.setattr(U, "mostrar_resultado",
                        lambda *a, **k: vistos.append(threading.current_thread() is threading.main_thread()))
    monkeypatch.setattr(threading, "excepthook", lambda a: erros.append(repr(a.exc_value)))
    liberar = threading.Event()
    j = Janela(fora_da_tela=True)
    j.procurar_atualizacao(manual=True, procurar=lambda: liberar.wait(5) and procurar())
    assert j._procurador.parent() is None
    if fechar:
        j.modificado = False
        j.close()
    if apagar:
        j.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    liberar.set()
    for _ in range(60):
        app.processEvents()
        if vistos:
            break
        time.sleep(0.02)
    for _ in range(5):
        app.processEvents()
    if not fechar:
        j.modificado = False
        j.close()
    return vistos, erros


def _res():
    from nucleo import atualizacao as A
    return A.Resultado("a" * 40, "b" * 40, alteracoes=[])


def test_procurador_aberta_mostra_na_linha_da_tela(app, monkeypatch):
    assert _esperar_resposta(app, _res, False, False, monkeypatch) == ([True], [])


def test_procurador_janela_fechada_nao_mostra(app, monkeypatch):
    assert _esperar_resposta(app, _res, True, False, monkeypatch) == ([], [])


def test_procurador_janela_apagada_nao_mostra_nem_quebra(app, monkeypatch):
    assert _esperar_resposta(app, _res, True, True, monkeypatch) == ([], [])
