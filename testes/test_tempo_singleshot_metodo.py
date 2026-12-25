"""Rodada 34 de tempo: nenhum QTimer.singleShot(ms, self.método) — o disparo adiado vai por interface.temporizador.depois
(temporizador filho do objeto). O singleShot de 2 argumentos segura o método (e o objeto) até disparar e, se o objeto
for apagado antes, chama o método num objeto já destruído; os dois que restavam (caixa Modificar do esboço, 3
disparos de foco; Conferir entradas, ajuste das linhas) passaram para depois()."""
from __future__ import annotations

import ast
import gc
import os
import weakref

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QCoreApplication, QEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_nenhum_singleshot_de_metodo_do_proprio_objeto():
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    achados = []
    for pasta in ("interface", "nucleo"):
        for dp, _, arqs in os.walk(os.path.join(raiz, pasta)):
            for a in (x for x in arqs if x.endswith(".py")):
                p = os.path.join(dp, a)
                for n in ast.walk(ast.parse(open(p, encoding="utf-8").read())):
                    if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "singleShot"
                            and len(n.args) == 2 and isinstance(n.args[1], ast.Attribute)
                            and isinstance(n.args[1].value, ast.Name) and n.args[1].value.id == "self"):
                        achados.append(f"{os.path.relpath(p, raiz)}:{n.lineno}")
    assert achados == [], "use interface.temporizador.depois(ms, self, self.metodo)"


def _apagar(app, obj) -> None:
    obj.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    for _ in range(3):
        app.processEvents()
    gc.collect()


def test_caixa_modificar_fechada_antes_do_foco_e_solta(app):
    from interface.esboco.dialogo_modificar import DialogoModificar
    d = DialogoModificar(None, "Comprimento", 1000.0)
    chamadas = []
    d._focar = lambda: chamadas.append(1)                  # os 3 disparos de foco (0, 60, 200 ms) pendentes
    d.show()
    n0 = len(chamadas)
    ref = weakref.ref(d)
    d.close()
    _apagar(app, d)
    del d
    gc.collect()
    QCoreApplication.processEvents()
    assert ref() is None and len(chamadas) == n0           # apagada antes: nada dispara e nada fica preso


def test_caixa_modificar_ainda_pega_o_foco(app):
    from interface.esboco.dialogo_modificar import DialogoModificar
    from PySide6.QtTest import QTest
    d = DialogoModificar(None, "Comprimento", 1000.0)
    vezes = []
    orig = d._focar
    d._focar = lambda: (vezes.append(1), orig())
    d.show()
    QTest.qWait(260)
    assert len(vezes) == 4                                 # na hora + 0, 60 e 200 ms, como antes
    d.close()
    _apagar(app, d)
