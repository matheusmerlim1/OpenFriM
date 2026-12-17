"""Barra de progresso compacta na barra de estado (pedido de 16/dez: "ao abrir um arquivo do SOLIDWORKS coloque uma
barra de carregamento para mostrar o percentual"): etapa por extenso + percentual + ✗ para cancelar.

O núcleo só chama progresso(k, n, etapa) (sem Qt). `Progresso.trecho(ini, fim)` devolve esse callback, levando k/n
para a faixa [ini, fim] da abertura toda (leitura, montagem, ligar tubos, tabelas, desenho) — o percentual só sobe.
Chamado da thread de leitura, vai por sinal para a tela; chamado na tela, redesenha a barra na hora
(processEvents sem eventos do usuário: nada de clique no meio da montagem do modelo)."""
from __future__ import annotations

import threading

from PySide6.QtCore import QEventLoop, QObject, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QProgressBar, QToolButton, QWidget


class Cancelado(Exception):
    """O usuário cancelou (✗ ou Esc) durante a leitura."""


class _Ponte(QObject):
    mudou = Signal(float, str)


class BarraProgresso(QWidget):
    """Rótulo da etapa + QProgressBar (0–1000, texto "NN%") + botão ✗. Escondida fora de uso."""
    cancelar = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 0, 6, 0)
        lay.setSpacing(6)
        self.lb = QLabel()
        self.pb = QProgressBar()
        self.pb.setRange(0, 1000)
        self.pb.setTextVisible(True)
        self.pb.setFormat("0%")
        self.pb.setFixedWidth(max(140, self.pb.fontMetrics().horizontalAdvance("100%") + 40))
        self.pb.setMaximumHeight(self.fontMetrics().height() + 4)
        self.bt = QToolButton()
        self.bt.setText("✗")
        self.bt.setToolTip("Cancelar a leitura (Esc)")
        self.bt.setAutoRaise(True)
        self.bt.clicked.connect(self.cancelar.emit)
        for w in (self.lb, self.pb, self.bt):
            lay.addWidget(w)
        self.valor = 0
        self.hide()

    def iniciar(self, etapa: str):
        self.valor = 0
        self.pb.setValue(0)
        self.pb.setFormat("0%")
        self._texto(etapa)
        self.show()

    def _texto(self, etapa: str):
        self.lb.setText(etapa)                       # sem corte: largura mínima = a do texto (QFontMetrics)
        self.lb.setMinimumWidth(self.lb.fontMetrics().horizontalAdvance(etapa) + 4)

    def atualizar(self, frac: float, etapa: str):
        v = max(self.valor, min(1000, int(round(1000 * float(frac)))))      # só sobe
        self.valor = v
        self.pb.setValue(v)
        self.pb.setFormat(f"{v // 10}%")
        if etapa:
            self._texto(etapa)
        if not self.isVisible():
            self.show()

    def fim(self):
        self.hide()


class Progresso:
    """Barra da janela + callbacks por trecho + cancelamento (só na leitura, que roda em outra thread)."""

    def __init__(self, janela):
        self.j = janela
        self.barra = BarraProgresso(janela)
        janela.statusBar().insertPermanentWidget(0, self.barra)
        self.ponte = _Ponte()
        self.ponte.mudou.connect(self.barra.atualizar, Qt.QueuedConnection)
        self.barra.cancelar.connect(self.pedir_cancelar)
        self.esc = QShortcut(QKeySequence(Qt.Key_Escape), janela)
        self.esc.setEnabled(False)
        self.esc.activated.connect(self.pedir_cancelar)
        self.cancelado = False
        self.chamadas: list[tuple[float, str]] = []          # (fração, etapa) — conferência nos testes

    def iniciar(self, etapa: str):
        self.cancelado = False
        self.chamadas.clear()
        self.barra.bt.setEnabled(True)
        self.esc.setEnabled(True)
        self.barra.iniciar(etapa)

    def pedir_cancelar(self):
        self.cancelado = True
        self.barra._texto("Cancelando…")

    def sem_cancelar(self):
        """Fase na tela (montagem, desenho): não dá para parar no meio — o ✗ some."""
        self.barra.bt.setEnabled(False)
        self.esc.setEnabled(False)

    def trecho(self, ini: float, fim: float, so_barra: bool = False):
        """callback progresso(k, n, etapa) do núcleo, levado para a faixa [ini, fim] da abertura. so_barra: só
        redesenha a barra (repaint), sem processar eventos — para etapas em que a janela está pela metade."""
        def cb(k, n, etapa=""):
            if self.cancelado:
                raise Cancelado("abertura cancelada pelo usuário")
            frac = ini + (fim - ini) * (min(max(float(k) / max(float(n), 1e-9), 0.0), 1.0))
            self.chamadas.append((frac, etapa))
            if threading.current_thread() is threading.main_thread() and so_barra:
                self.barra.atualizar(frac, etapa)
                self.barra.repaint()
            elif threading.current_thread() is threading.main_thread():
                self.barra.atualizar(frac, etapa)
                QApplication.processEvents(QEventLoop.ExcludeUserInputEvents)
            else:
                self.ponte.mudou.emit(frac, etapa)
        return cb

    def fim(self):
        self.esc.setEnabled(False)
        self.barra.fim()


class SemBarra:
    """Mesma interface de Progresso, sem mostrar nada (mixins usados fora de uma QMainWindow, nos testes)."""
    cancelado = False

    def __init__(self):
        self.barra = type("B", (), {"isVisible": lambda self: True})()

    def iniciar(self, etapa: str):
        pass

    def sem_cancelar(self):
        pass

    def fim(self):
        pass

    def trecho(self, ini: float, fim: float, so_barra: bool = False):
        return lambda k, n, etapa="": None
