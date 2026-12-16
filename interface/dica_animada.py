"""Balão com mini animação (pedido de 16/dez): parando o mouse num ícone do CommandManager, aparece um balão com o
nome, uma animação do cursor usando a ferramenta (ex.: Linha — clica em dois pontos e a linha aparece) e a dica.
Ícones sem roteiro próprio (interface.dica_roteiro) têm a animação genérica (interface.dica_generica)."""
from __future__ import annotations

import time

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QVBoxLayout, QWidget

from interface import dica_desenho as D
from interface import dica_generica as G
from interface.dica_roteiro import ROTEIROS, cliques, estado, tem_demo

ESPERA_MS = 650           # mouse parado no ícone antes do balão
QUADRO_MS = 33
LARG, ALT = 260, 140      # área da animação


class _Tela(QWidget):
    """Área da animação."""

    def __init__(self, chave: str, parent=None, icone=None, titulo: str = ""):
        super().__init__(parent)
        self.chave, self.icone, self.titulo = chave, icone, titulo
        self.t = 0.0
        self.setFixedSize(LARG, ALT)

    def _px(self, x, y) -> QPointF:
        return QPointF(10 + x * (LARG - 20), 8 + y * (ALT - 16))

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.chave not in ROTEIROS:                         # sem roteiro próprio: clica no ícone, painel, ✓
            p.fillRect(self.rect(), QColor("#fbfcfe"))
            f = QFont(p.font())
            f.setPointSizeF(8)
            p.setFont(f)
            G.desenhar(p, LARG, ALT, self.t, self.chave, self.icone, self.titulo)
            p.end()
            return
        r = ROTEIROS[self.chave]
        p.fillRect(self.rect(), QColor("#fbfcfe"))
        p.setPen(QPen(QColor("#e3e8ef"), 1))
        for k in range(1, 8):                                  # grade do esboço
            x = k * LARG / 8
            p.drawLine(QPointF(x, 0), QPointF(x, ALT))
        for k in range(1, 5):
            y = k * ALT / 5
            p.drawLine(QPointF(0, y), QPointF(LARG, y))
        cur, n, clicando, fim = estado(r, self.t)
        P = [self._px(*a) for a in cliques(r)]
        fundo = [(*_xy(self._px(a, b)), *_xy(self._px(c, d))) for a, b, c, d in r.fundo]
        f = QFont(p.font())
        f.setPointSizeF(8)
        p.setFont(f)
        D.desenhar(p, self.chave, P, self._px(*cur), n, fim, fundo)
        D.cursor(p, self._px(*cur), clicando)
        p.setPen(QPen(QColor("#b0bec5"), 1))
        p.drawRect(QRectF(0, 0, LARG - 1, ALT - 1))
        p.end()


def _xy(q: QPointF):
    return q.x(), q.y()


class BalaoDemo(QFrame):
    """Janela flutuante (como a dica) com título, animação e texto."""

    def __init__(self, chave: str, titulo: str, texto: str, icone=None):
        super().__init__(None, Qt.ToolTip | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setObjectName("balao_demo")
        self.setStyleSheet("#balao_demo { background: #ffffff; border: 1px solid #90a4ae; border-radius: 6px; }"
                           "QLabel { color: #263238; background: transparent; }")
        v = QVBoxLayout(self)
        v.setContentsMargins(8, 6, 8, 8)
        v.setSpacing(4)
        lb = QLabel(f"<b>{titulo}</b>")
        v.addWidget(lb)
        self.tela = _Tela(chave, self, icone, titulo)
        v.addWidget(self.tela)
        if texto:
            t = QLabel(texto)
            t.setWordWrap(True)
            t.setFixedWidth(LARG)
            v.addWidget(t)
        self.t0 = time.monotonic()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._quadro)
        self.timer.start(QUADRO_MS)

    def _quadro(self):
        self.tela.t = time.monotonic() - self.t0
        self.tela.update()

    def mostrar_perto(self, w: QWidget):
        """Abaixo do botão (ou acima, se não couber na tela)."""
        self.adjustSize()
        g = w.mapToGlobal(QPoint(0, w.height() + 4))
        tela = (w.screen() or QApplication.primaryScreen()).availableGeometry()
        x = min(max(g.x(), tela.left()), tela.right() - self.width())
        y = g.y() if g.y() + self.height() <= tela.bottom() else w.mapToGlobal(QPoint(0, 0)).y() - self.height() - 4
        self.move(x, y)
        self.show()

    def fechar(self):
        self.timer.stop()
        self.hide()
        self.deleteLater()


class FiltroDica(QObject):
    """Event filter dos botões: espera o mouse parar, abre o balão; sai/clica, fecha. Troca a dica comum do Qt."""

    def __init__(self):
        super().__init__()
        self.balao: BalaoDemo | None = None
        self.alvo = None
        self.espera = QTimer(self)
        self.espera.setSingleShot(True)
        self.espera.timeout.connect(self._abrir)

    def eventFilter(self, w, ev):
        t = ev.type()
        if t == QEvent.Enter:
            self.alvo = w
            self.espera.start(ESPERA_MS)
        elif t in (QEvent.Leave, QEvent.MouseButtonPress, QEvent.Hide):
            self.fechar()
        elif t == QEvent.ToolTip and chave_de(w):
            return True                                        # o balão já mostra a dica
        return False

    def _abrir(self):
        w = self.alvo
        ch = chave_de(w)
        if w is None or not ch or not w.isVisible() or not w.underMouse():
            return
        a = w.defaultAction()
        self.fechar(manter_alvo=True)
        titulo = " ".join(a.text().replace("&", "").split())
        self.balao = BalaoDemo(ch, titulo, a.toolTip(), a.icon())
        self.balao.mostrar_perto(w)

    def fechar(self, manter_alvo: bool = False):
        if not manter_alvo:
            self.espera.stop()
        if self.balao is not None:
            self.balao.fechar()
            self.balao = None


def chave_de(w) -> str | None:
    a = w.defaultAction() if hasattr(w, "defaultAction") else None
    if a is None or not a.text().strip():
        return None
    ch = a.property("demo")
    return ch if tem_demo(ch) else "generico:" + str(ch or "")


_FILTRO: FiltroDica | None = None


def instalar(botao) -> bool:
    """Liga o balão animado no botão (só se a ação tem roteiro). Devolve se ligou."""
    global _FILTRO
    if not chave_de(botao):
        return False
    if _FILTRO is None:
        _FILTRO = FiltroDica()
    botao.installEventFilter(_FILTRO)
    return True


def filtro() -> FiltroDica | None:
    return _FILTRO
