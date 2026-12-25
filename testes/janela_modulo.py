"""Janela de fixture de módulo nos testes (24/dez): o conftest apaga, no fim de cada teste, as janelas que ele deixou
(senão as fechadas eram destruídas todas de uma vez no fim da sessão e o Python caía — código 139); a fixture de
módulo marca a dela para durar entre os testes e a apaga no próprio fim."""


def marcar(w):
    """Janela que vive entre os testes do módulo: o conftest só a fecha."""
    w._ofm_fixture_modulo = True
    return w


def apagar(w) -> None:
    """Fim da fixture: fecha e apaga já, na thread principal, com o objeto Python vivo."""
    from PySide6.QtCore import QCoreApplication, QEvent
    w.modificado = False
    w.close()
    w.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
