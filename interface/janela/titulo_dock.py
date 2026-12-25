"""Título da doca da esquerda = painel aberto (UX A05, 25/dez): com o Membro estrutural, a Fixação, as Cargas, a
Norma… abertos, o título continuava "Árvore do modelo" e não se sabia se era a árvore ou um painel. O título vem do
cabeçalho do painel (o rótulo em 12 pt/negrito do topo) e acompanha quando ele muda (ex. "Membro estrutural — editar
W150"); na árvore volta a "Árvore do modelo"."""
from __future__ import annotations

import html
import re

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QLabel

ARVORE = "Árvore do modelo"
_TAG = re.compile(r"<[^>]+>")


def _cabecalho(pagina):
    """Rótulo de título do painel: o mais alto entre os rótulos em destaque (12 pt / negrito) visíveis."""
    alvo = pagina.widget() if hasattr(pagina, "widget") and callable(pagina.widget) and pagina.widget() else pagina
    cands = []
    for lb in alvo.findChildren(QLabel):
        est = lb.styleSheet().replace(" ", "")
        if lb.text().strip() and ("font-size:12pt" in est or "font-size:11pt" in est or "font-weight:700" in est):
            cands.append((lb.mapTo(alvo, lb.rect().topLeft()).y(), lb))
    return min(cands, key=lambda c: c[0])[1] if cands else None


class _Titulo(QObject):
    """Refaz o título ao trocar de página e quando o cabeçalho é repintado com outro texto."""

    def __init__(self, pilha, doca):
        super().__init__(doca)
        self.pilha, self.doca, self.lb, self.ultimo = pilha, doca, None, None
        pilha.currentChanged.connect(lambda _: self.atualizar(True))

    def atualizar(self, trocou: bool = False):
        pag = self.pilha.currentWidget()
        if trocou:
            if self.lb is not None:
                try:
                    self.lb.removeEventFilter(self)
                except RuntimeError:
                    pass
            self.lb = None if self.pilha.currentIndex() == 0 or pag is None else _cabecalho(pag)
            if self.lb is not None:
                self.lb.installEventFilter(self)
        t = ARVORE
        if self.lb is not None:
            t = html.unescape(_TAG.sub("", self.lb.text())).strip() or ARVORE
        if t != self.ultimo:
            self.ultimo = t
            self.doca.setWindowTitle(t)

    def eventFilter(self, obj, ev):  # noqa: N802 — nome do Qt
        if ev.type() == QEvent.Type.Paint and obj is self.lb:
            self.atualizar()
        return False


def ligar(pilha, doca):
    doca._titulo_painel = _Titulo(pilha, doca)
    doca._titulo_painel.atualizar(True)
    return doca._titulo_painel
