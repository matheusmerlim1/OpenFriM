"""Regressão de QA (22/dez): animação cujo alvo é destruído no meio (diálogo fechado enquanto os avisos deslizam)
quebrava o 'terminar já' (RuntimeError: QVariantAnimation already deleted) e ficava presa na lista de vivas."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


def test_alvo_destruido_no_meio_da_animacao(monkeypatch):
    from interface import animacao_cfg as A
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    monkeypatch.setattr(A, "ligadas", lambda: True)
    w = QtWidgets.QWidget()
    a = A.animar(w, 5000, lambda t: None)
    assert a is not None and a in A._vivas
    import shiboken6
    shiboken6.delete(w)                                            # o pai some e leva a animação
    A.terminar_todas()                                             # antes: RuntimeError
    assert a not in A._vivas
