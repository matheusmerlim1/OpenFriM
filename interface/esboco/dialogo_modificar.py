"""Caixa "Modificar" do SOLIDWORKS para editar uma cota do esboço (interface/esboco/previa): aparece junto da cota
com o valor selecionado; ✓ aplica, ✗ cancela, ↺ volta — separada de interface/esboco_dialogos (r22)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QToolButton, QVBoxLayout

from interface.esboco.dialogos_relacoes import _sp


ESTILO_MODIFICAR = """
#modificar { background: #f2f2f2; border: 1px solid #8c8c8c; }
#modificar QLabel#titulo { color: #1a1a1a; font-weight: 600; background: transparent; }
#modificar QToolButton { background: transparent; border: 1px solid transparent; border-radius: 3px;
                         min-width: 22px; min-height: 20px; font-weight: 700; font-size: 12pt; }
#modificar QToolButton:hover { background: #dcebf8; border-color: #9cc3e6; }
#modificar QToolButton#ok { color: #2e7d32; }
#modificar QToolButton#x { color: #c62828; }
#modificar QToolButton#volta { color: #37474f; }
#modificar QDoubleSpinBox { background: #ffffff; color: #000000; border: 1px solid #8c8c8c; padding: 2px 4px;
                            selection-background-color: #3399ff; selection-color: #ffffff; }
"""


class DialogoModificar(QDialog):
    """Caixa "Modificar" do SOLIDWORKS: aparece junto da cota, com o valor já selecionado; ✓ (Enter) aplica,
    ✗ (Esc) cancela, ↺ volta ao valor de antes."""

    def __init__(self, pai, titulo: str, valor: float, sufixo: str = " mm"):
        from PySide6.QtCore import QPoint
        from PySide6.QtGui import QCursor
        super().__init__(pai, Qt.Tool | Qt.FramelessWindowHint)
        self.setObjectName("modificar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(ESTILO_MODIFICAR)            # caixa clara do SW, texto escuro (não herda o tema escuro)
        self.v0 = float(valor)
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 4, 6, 6)
        v.setSpacing(3)
        lb = QLabel(f"Modificar — {titulo}")
        lb.setObjectName("titulo")
        v.addWidget(lb)
        h = QHBoxLayout()
        h.setSpacing(2)
        self.bt_ok, self.bt_x, self.bt_volta = QToolButton(), QToolButton(), QToolButton()
        for b, t, dica in ((self.bt_ok, "✓", "OK (Enter)"), (self.bt_x, "✗", "Cancelar (Esc)"),
                           (self.bt_volta, "↺", "Voltar ao valor anterior")):
            b.setText(t)
            b.setToolTip(dica)
            b.setAutoRaise(True)
            h.addWidget(b)
        self.bt_ok.setObjectName("ok")
        self.bt_x.setObjectName("x")
        self.bt_volta.setObjectName("volta")
        h.addStretch(1)
        v.addLayout(h)
        self.sp = _sp(-1e7, 1e7, self.v0, sufixo, 3)
        self.sp.setMinimumWidth(150)
        v.addWidget(self.sp)
        self.bt_ok.clicked.connect(self.accept)
        self.bt_x.clicked.connect(self.reject)
        self.bt_volta.clicked.connect(lambda *_: self.sp.setValue(self.v0))
        self.sp.lineEdit().returnPressed.connect(self.accept)
        self.sp.selectAll()
        self.sp.setFocus()
        self.adjustSize()
        self.move(QCursor.pos() + QPoint(16, 10))

    def showEvent(self, ev):
        """Ao aparecer, a caixa pega o teclado: o valor já vem selecionado e os números digitados entram direto
        (a caixa abre no meio do clique na vista 3D, que segurava o foco — antes era preciso clicar no campo).
        Repete depois do clique terminar, que devolvia a ativação à vista."""
        from interface.temporizador import depois
        super().showEvent(ev)
        self._focar()
        for ms in (0, 60, 200):                      # filho da caixa (r34): fechada antes, nada dispara nem fica preso
            depois(ms, self, self._focar)

    def _focar(self):
        if not self.isVisible() or (self.sp.hasFocus() and self.isActiveWindow() and getattr(self, "_focado", False)):
            return
        self.raise_()
        self.activateWindow()
        self.sp.setFocus(Qt.OtherFocusReason)
        if not getattr(self, "_focado", False):          # seleciona só na abertura (não apaga o que já foi digitado)
            self.sp.selectAll()
        self._focado = self.sp.hasFocus()

    def valor(self) -> float:
        return float(self.sp.value())
