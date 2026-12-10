"""Caixas (QGroupBox) recolhíveis, como as do PropertyManager do SOLIDWORKS: clicar no título (▾/▸) esconde o
conteúdo e a caixa fica só com o título; clicar de novo mostra. O estado fica guardado por título na sessão."""
from __future__ import annotations

from PySide6.QtWidgets import QGroupBox, QWidget

_RECOLHIDAS: set[str] = set()
_ESTILO = "QGroupBox::indicator { width: 0px; height: 0px; } QGroupBox::title { padding-left: 2px; }"


def _nome(g: QGroupBox) -> str:
    return g.property("titulo_base") or g.title()


def recolher(g: QGroupBox, recolhida: bool):
    """Esconde (ou mostra) o conteúdo da caixa; só o título fica."""
    for w in g.children():
        if isinstance(w, QWidget):
            w.setVisible(not recolhida)
    g.setTitle(("▸ " if recolhida else "▾ ") + _nome(g))
    g.setFlat(recolhida)
    (_RECOLHIDAS.add if recolhida else _RECOLHIDAS.discard)(_nome(g))


def tornar_recolhivel(g: QGroupBox) -> QGroupBox:
    if g.isCheckable() or g.property("titulo_base"):           # caixa com significado próprio (liga/desliga)
        return g
    g.setProperty("titulo_base", g.title())
    g.setCheckable(True)                                       # clicar no título alterna
    g.setChecked(True)
    g.setStyleSheet(_ESTILO)
    g.setToolTip(g.toolTip() or "Clique no título para recolher/mostrar esta caixa")
    g.toggled.connect(lambda on, g=g: recolher(g, not on))
    if _nome(g) in _RECOLHIDAS:
        g.setChecked(False)
    else:
        recolher(g, False)
    return g


def todas(pai: QWidget) -> list[QGroupBox]:
    """Torna recolhíveis todas as caixas (não marcáveis) dentro de pai."""
    return [tornar_recolhivel(g) for g in pai.findChildren(QGroupBox)]
