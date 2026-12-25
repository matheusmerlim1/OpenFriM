"""Disparo adiado preso a um objeto Qt (rodada 33 de tempo, 25/dez).

``QTimer.singleShot(ms, contexto, função)`` descarta o disparo se o contexto for apagado antes — mas o PySide 6.12
nunca solta a função nesse caso: o lambda (ou método) fica preso no C++ e, com ele, tudo o que ele alcança. Com a
janela como contexto, cada janela fechada antes do disparo ficava viva até o fim do processo (modelo, rodadas,
objetos do VTK; a suíte de testes, que não roda o laço de eventos, chegava a ~2,8 GB). Aqui o temporizador é FILHO
do contexto: apagado o contexto, o temporizador e a ligação vão junto e a função é solta."""
from __future__ import annotations

from PySide6.QtCore import QObject, QTimer


def depois(ms: int, contexto: QObject, funcao) -> QTimer:
    """Chama funcao() uma vez daqui a ms milissegundos, só se o contexto ainda existir (igual ao singleShot com
    contexto, sem prender a função)."""
    t = QTimer(contexto)
    t.setSingleShot(True)
    t.timeout.connect(funcao)
    t.timeout.connect(t.deleteLater)
    t.start(max(0, int(ms)))
    return t
