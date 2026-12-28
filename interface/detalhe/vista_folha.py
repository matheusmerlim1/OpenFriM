"""QGraphicsView da folha do detalhamento: zoom pela roda (em volta do cursor), pan com o botão do meio (como no
SOLIDWORKS), seleção por clique e por janela, fundo cinza em volta do papel; F = ajustar a folha à tela."""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QGraphicsView


class VistaFolha(QGraphicsView):
    clicou = Signal(QPointF)            # clique com ferramenta ativa (posição na cena)
    tecla = Signal(int)
    menu = Signal(object, QPointF)      # clique direito: (posição global QPoint, posição na cena)

    def __init__(self, cena, parent=None):
        super().__init__(cena, parent)
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.setBackgroundBrush(QColor("#9aa3ab"))
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.SmartViewportUpdate)
        self.ferramenta = None
        self._pan = None

    def ajustar(self):
        r = self.scene().sceneRect() if self.scene() else None
        if r is not None and not r.isEmpty():
            self.fitInView(r, Qt.KeepAspectRatio)

    def wheelEvent(self, ev):
        f = 1.2 if ev.angleDelta().y() > 0 else 1 / 1.2
        z = self.transform().m11() * f
        if 0.05 < z < 200:
            self.scale(f, f)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MiddleButton:
            self._pan = ev.position()
            self.setCursor(Qt.ClosedHandCursor)
            return
        if ev.button() == Qt.RightButton:
            it = self.itemAt(ev.position().toPoint())
            while it is not None and not hasattr(it, "g"):
                it = it.parentItem()
            if it is not None and getattr(it, "g", None) is not None and it.g.id != "raiz" and not it.isSelected():
                self.scene().clearSelection()
                it.setSelected(True)
            self.menu.emit(ev.globalPosition().toPoint(), self.mapToScene(ev.position().toPoint()))
            return
        if ev.button() == Qt.LeftButton and self.ferramenta:
            self.clicou.emit(self.mapToScene(ev.position().toPoint()))
            return
        super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev):
        if self._pan is not None:
            d = ev.position() - self._pan
            self._pan = ev.position()
            self.horizontalScrollBar().setValue(int(self.horizontalScrollBar().value() - d.x()))
            self.verticalScrollBar().setValue(int(self.verticalScrollBar().value() - d.y()))
            return
        super().mouseMoveEvent(ev)

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MiddleButton and self._pan is not None:
            self._pan = None
            self.unsetCursor()
            return
        super().mouseReleaseEvent(ev)

    def event(self, ev):
        """Ctrl+Z / Ctrl+Y / Delete com o foco na folha são da folha (não os atalhos da janela, do modelo)."""
        from PySide6.QtCore import QEvent
        if ev.type() == QEvent.ShortcutOverride and (ev.key() in (Qt.Key_Delete, Qt.Key_Escape) or (
                ev.modifiers() & Qt.ControlModifier and ev.key() in (Qt.Key_Z, Qt.Key_Y))):
            ev.accept()
            return True
        return super().event(ev)

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_F:
            self.ajustar()
            return
        k = ev.key()
        if ev.modifiers() & Qt.ControlModifier and k in (Qt.Key_Z, Qt.Key_Y):
            k = -1 if k == Qt.Key_Z else -2                  # desfazer / refazer
        self.tecla.emit(k)
        super().keyPressEvent(ev)
