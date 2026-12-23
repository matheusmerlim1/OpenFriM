"""Trabalho em segundo plano da janela (saiu de interface/janela/analise.py, que chegava a 400 linhas; continua
importável de lá)."""
from __future__ import annotations

import traceback

from PySide6.QtCore import QObject, Signal


class Trabalho(QObject):
    """Roda uma função fora da tela (a janela não trava durante o OpenSees)."""
    terminou = Signal(object)
    falhou = Signal(str)

    def __init__(self, func, *args, **kw):
        super().__init__()
        self.func, self.args, self.kw = func, args, kw

    def executar(self):
        try:
            self.terminou.emit(self.func(*self.args, **self.kw))
        except Exception:  # noqa: BLE001 — qualquer erro vai para o log da janela
            self.falhou.emit(traceback.format_exc())
