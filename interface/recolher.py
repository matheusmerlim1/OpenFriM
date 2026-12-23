"""Caixas (QGroupBox) recolhíveis, como as do PropertyManager do SOLIDWORKS: uma setinha no canto DIREITO do título
(▾ aberta / ▸ recolhida) esconde o conteúdo e a caixa fica só com o título; clicar de novo mostra. Vale também para as
caixas que se ligam/desligam pelo título (ex.: Carga segundo a norma) — a marca continua sendo a do título e a seta
só recolhe (pedido de 16/dez). O estado fica guardado por título na sessão."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QGroupBox, QToolButton, QWidget

_RECOLHIDAS: set[str] = set()
TAM = 16


def _nome(g: QGroupBox) -> str:
    return g.property("titulo_base") or g.title()


def seta(g: QGroupBox) -> QToolButton | None:
    return getattr(g, "_seta_recolher", None)


def recolhida(g: QGroupBox) -> bool:
    return bool(g.property("recolhida"))


def recolher(g: QGroupBox, sim: bool):
    """Esconde (ou mostra) o conteúdo da caixa; só o título (e a seta) ficam."""
    s = seta(g)
    for w in g.children():
        if isinstance(w, QWidget) and w is not s:
            w.setVisible(not sim)
    g.setProperty("recolhida", sim)
    g.setFlat(sim)
    if s is not None:
        s.setArrowType(Qt.RightArrow if sim else Qt.DownArrow)
        s.setToolTip("Mostrar esta caixa" if sim else "Recolher esta caixa")
        s.raise_()
    (_RECOLHIDAS.add if sim else _RECOLHIDAS.discard)(_nome(g))


class _Posicionar(QObject):
    """Mantém a seta no canto direito do título quando a caixa muda de tamanho."""

    def eventFilter(self, g, ev):
        if ev.type() == QEvent.EnabledChange and isinstance(g, QToolButton):
            if not g.isEnabled() and g.parentWidget() is not None and g.parentWidget().isEnabled():
                g.setEnabled(True)            # caixa desmarcada desabilita os filhos; a seta continua clicável
            return False
        if ev.type() in (QEvent.Resize, QEvent.Show):
            s = seta(g)
            if s is not None:
                s.move(max(g.width() - TAM - 10, 0), 0)
                s.raise_()
        return False


_FILTRO = _Posicionar()


def tornar_recolhivel(g: QGroupBox) -> QGroupBox:
    if seta(g) is not None:
        return g
    g.setProperty("titulo_base", g.title())
    s = QToolButton(g)
    s.setObjectName("seta_recolher")
    s.setAutoRaise(True)
    s.setFixedSize(TAM + 6, TAM)
    s.setFocusPolicy(Qt.NoFocus)
    s.setStyleSheet("QToolButton#seta_recolher { background: palette(window); border: none; "   # 23/dez: a borda
                    "padding: 0 3px; }")                                                   # não cruza a seta
    g._seta_recolher = s
    s.clicked.connect(lambda *_, g=g: recolher(g, not recolhida(g)))
    g.installEventFilter(_FILTRO)
    s.installEventFilter(_FILTRO)             # desmarcada, o Qt desabilita os filhos — a seta continua ativa
    s.setEnabled(True)
    recolher(g, _nome(g) in _RECOLHIDAS)
    s.move(max(g.width() - TAM - 10, 0), 0)
    return g


def todas(pai: QWidget) -> list[QGroupBox]:
    """Torna recolhíveis todas as caixas dentro de pai (também as que se ligam pelo título)."""
    return [tornar_recolhivel(g) for g in pai.findChildren(QGroupBox)]
