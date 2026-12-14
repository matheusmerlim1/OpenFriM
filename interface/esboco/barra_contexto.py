"""Barra de contexto do esboço (como a do SOLIDWORKS): ao selecionar UMA linha aparece, junto dela na vista, uma
barrinha com Horizontal / Vertical (no esboço 3D: Ao longo de X / Y / Z) — um clique e a relação é aplicada."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QToolButton

from nucleo import esboco as S
from nucleo import esboco_rel as R

# ordem dos botões; só aparecem os que cabem na seleção (relacoes_possiveis)
TIPOS = ("horizontal", "vertical", "ao_longo_x", "ao_longo_y", "ao_longo_z")


class BarraContexto(QFrame):
    relacao = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("barra_contexto")
        self.setStyleSheet("#barra_contexto { background: #f4f6f8; border: 1px solid #8a96a3; border-radius: 4px; }"
                           "QToolButton { color: #1b2631; padding: 2px 6px; border: none; font-weight: 600; }"
                           "QToolButton:hover { background: rgba(77,166,255,0.30); }")
        h = QHBoxLayout(self)
        h.setContentsMargins(3, 2, 3, 2)
        h.setSpacing(1)
        self.bt = {}
        for t in TIPOS:
            b = QToolButton(self)
            b.setText(f"{R.GLIFO.get(t, '')}  {R.RELACOES[t]}")
            b.setToolTip(f"Adicionar relação: {R.RELACOES[t]}")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda *_, tt=t: self.relacao.emit(tt))
            h.addWidget(b)
            self.bt[t] = b
        self.hide()

    def mostrar(self, tipos: list[str], x: float, y: float):
        """Mostra os botões de `tipos` com o canto inferior esquerdo perto de (x, y) — pixels Qt do widget pai."""
        if tipos and tipos[0] in ("horizontal", "vertical"):
            tipos = [t for t in tipos if t in ("horizontal", "vertical")]   # no plano bastam H/V (como o SW)
        for t, b in self.bt.items():
            b.setVisible(t in tipos)
        self.adjustSize()
        pai = self.parentWidget()
        w, h = self.width(), self.height()
        px = int(min(max(4, x + 14), max(4, pai.width() - w - 4)))
        py = int(min(max(4, y - h - 14), max(4, pai.height() - h - 4)))
        self.move(px, py)
        self.show()
        self.raise_()


class BarraContextoMixin:
    """Liga a barra à seleção do esboço. (parte de ControleEsboco)."""

    def _barra(self) -> BarraContexto:
        b = getattr(self, "_barra_ctx", None)
        if b is None:
            b = self._barra_ctx = BarraContexto(self.j.vista)
            b.relacao.connect(self.adicionar_relacao)
            rw = getattr(self.j.vista, "ren_win", None)
            if rw is not None:                                    # girou/aproximou a vista → a barra acompanha a linha
                rw.AddObserver("EndEvent", lambda *_: self._reposicionar_barra())
        return b

    def _reposicionar_barra(self):
        b = getattr(self, "_barra_ctx", None)
        if b is not None and not b.isHidden() and getattr(self, "_barra_sel", None):
            self._posicionar_barra(*self._barra_sel)

    def esconder_barra_contexto(self):
        b = getattr(self, "_barra_ctx", None)
        if b is not None:
            b.hide()

    def atualizar_barra_contexto(self, refs: list[str], tipos: list[str]):
        """Uma linha selecionada (e nada mais) → barra junto do meio da linha; senão some."""
        e = S.esboco_do_modelo(self.m)
        ja = {r["tipo"] for r in e.get("relacoes", []) if list(r.get("refs", [])) == list(refs)}
        # linha já horizontal/vertical/ao longo de um eixo: a direção está definida, a barra não aparece
        tipos = [] if ja & set(TIPOS) else [t for t in TIPOS if t in tipos]
        if not self.ativo or len(refs) != 1 or refs[0][0] != "L" or "." in refs[0] or not tipos:
            return self.esconder_barra_contexto()
        self._barra_sel = (refs[0], tipos)
        self._posicionar_barra(refs[0], tipos)

    def _posicionar_barra(self, ref: str, tipos: list[str]):
        ln = R.entidade(S.esboco_do_modelo(self.m), ref)
        if not ln:
            return self.esconder_barra_contexto()
        meio = (np.asarray(ln["a"], float) + np.asarray(ln["b"], float)) / 2
        x, y = self._tela([meio])[0]                              # pixels VTK (físicos, origem embaixo)
        v = self.j.vista
        dpr = v.devicePixelRatioF() or 1.0
        self._barra().mostrar(tipos, x / dpr, v.height() - y / dpr)
