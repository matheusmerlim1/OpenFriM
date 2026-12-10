"""Ícone do programa (OpenFriM): pórtico de aço branco com contraventamento, apoios e a deformada em laranja, sobre um
quadrado azul de cantos arredondados. Desenhado com QPainter (sem arquivo de imagem obrigatório); o .ico do
executável sai de ferramentas/gerar_icone.py com este mesmo desenho.

No Windows, o programa rodando por "python opensees_interface.py" aparecia com o ícone do Python na barra de tarefas:
definir_id_windows() dá ao processo um AppUserModelID próprio, e a barra passa a usar o ícone da janela."""
from __future__ import annotations

import sys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

ID_WINDOWS = "Friplan.OpenFriM"
TAMANHOS = (16, 24, 32, 48, 64, 128, 256)
AZUL_1, AZUL_2 = "#1e88e5", "#0d3b66"
LARANJA = "#ff9800"
VERDE = "#43a047"


def desenhar(tam: int = 256) -> QPixmap:
    """Pixmap quadrado tam × tam com o ícone (coordenadas pensadas em 100 × 100 e escaladas)."""
    pm = QPixmap(tam, tam)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(tam / 100.0, tam / 100.0)
    fino = tam < 40                                     # 16–32 px: traços mais grossos e menos detalhe
    # fundo
    g = QLinearGradient(0, 0, 100, 100)
    g.setColorAt(0, QColor(AZUL_1))
    g.setColorAt(1, QColor(AZUL_2))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawRoundedRect(QRectF(3, 3, 94, 94), 20, 20)
    # pórtico (pilares + viga) e contraventamento
    branco = QPen(QColor("white"), 9 if fino else 7, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin)
    p.setPen(branco)
    p.setBrush(Qt.NoBrush)
    quadro = QPolygonF([QPointF(24, 78), QPointF(24, 26), QPointF(76, 26), QPointF(76, 78)])
    p.drawPolyline(quadro)
    if not fino:
        p.setPen(QPen(QColor(255, 255, 255, 200), 3.5, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(27, 75), QPointF(73, 29))
    # deformada (laranja): o pórtico deslocado pela carga lateral
    path = QPainterPath(QPointF(24, 78))
    path.cubicTo(QPointF(26, 55), QPointF(34, 36), QPointF(38, 22))
    path.cubicTo(QPointF(55, 17), QPointF(72, 24), QPointF(90, 21))
    path.cubicTo(QPointF(86, 40), QPointF(79, 62), QPointF(76, 78))
    p.setPen(QPen(QColor(LARANJA), 7 if fino else 5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(path)
    # apoios (triângulos verdes) na base
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(VERDE))
    for x in (24, 76):
        p.drawPolygon(QPolygonF([QPointF(x, 80), QPointF(x - 9, 93), QPointF(x + 9, 93)]))
    p.end()
    return pm


def icone_app() -> QIcon:
    ic = QIcon()
    for t in TAMANHOS:
        ic.addPixmap(desenhar(t))
    return ic


def definir_id_windows() -> bool:
    """Barra de tarefas do Windows: sem isto, o processo python.exe mostra o ícone do Python (chamar antes da janela)."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ID_WINDOWS)
        return True
    except (AttributeError, OSError):
        return False


def aplicar(app) -> QIcon:
    """Ícone em todas as janelas do programa (QApplication) e id próprio na barra de tarefas."""
    definir_id_windows()
    ic = icone_app()
    app.setWindowIcon(ic)
    return ic
