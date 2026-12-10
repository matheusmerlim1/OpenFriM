"""Ícones da barra de arquivo no estilo do SOLIDWORKS (desenho próprio com QPainter): novo, abrir, salvar, imprimir,
desfazer, refazer, selecionar, rodar (semáforo) e início."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

CINZA, ESCURO, AZUL, AZUL_CLARO = QColor("#9e9e9e"), QColor("#424242"), QColor("#1565c0"), QColor("#64b5f6")
VERDE, AMARELO, VERMELHO, PAPEL = QColor("#2e7d32"), QColor("#f9a825"), QColor("#c62828"), QColor("#ffffff")
NOMES = ("inicio", "novo", "abrir", "salvar", "imprimir", "desfazer", "refazer", "selecionar", "rodar")


def _folha(p):
    """Folha com o canto dobrado (base do Novo)."""
    p.setPen(QPen(ESCURO, 1.6))
    p.setBrush(PAPEL)
    p.drawPolygon(QPolygonF([QPointF(7, 3), QPointF(20, 3), QPointF(26, 9), QPointF(26, 29), QPointF(7, 29)]))
    p.setBrush(QColor("#e0e0e0"))
    p.drawPolygon(QPolygonF([QPointF(20, 3), QPointF(20, 9), QPointF(26, 9)]))


def _seta_curva(p, esquerda: bool, cor: QColor):
    """Seta curva de desfazer (esquerda) / refazer (direita)."""
    path = QPainterPath()
    if esquerda:
        path.moveTo(26, 25)
        path.cubicTo(28, 12, 18, 8, 9, 12)
        ponta = [QPointF(3, 13), QPointF(12, 6), QPointF(12, 18)]
    else:
        path.moveTo(6, 25)
        path.cubicTo(4, 12, 14, 8, 23, 12)
        ponta = [QPointF(29, 13), QPointF(20, 6), QPointF(20, 18)]
    p.setPen(QPen(cor, 4, Qt.SolidLine, Qt.RoundCap))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    p.setPen(Qt.NoPen)
    p.setBrush(cor)
    p.drawPolygon(QPolygonF(ponta))


def desenhar(nome: str, tam: int = 32, ativo: bool = True) -> QPixmap:
    if nome not in NOMES:                                  # antes do QPainter: erro com o pintor aberto derruba o Qt
        raise KeyError(nome)
    pm = QPixmap(tam, tam)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(tam / 32.0, tam / 32.0)
    if nome == "inicio":                                   # casinha
        p.setPen(QPen(ESCURO, 1.8))
        p.setBrush(PAPEL)
        p.drawPolygon(QPolygonF([QPointF(6, 15), QPointF(16, 5), QPointF(26, 15), QPointF(26, 28), QPointF(6, 28)]))
        p.setBrush(AZUL)
        p.drawRect(QRectF(13, 19, 6, 9))
        p.setPen(QPen(VERMELHO, 3, Qt.SolidLine, Qt.RoundCap))
        p.drawPolyline(QPolygonF([QPointF(3, 16), QPointF(16, 3), QPointF(29, 16)]))
    elif nome == "novo":
        _folha(p)
        p.setPen(QPen(AMARELO, 2))                          # brilho de "novo"
        for a, b in (((3, 4), (6, 7)), ((2, 11), (6, 11)), ((7, 0.5), (7, 3))):
            p.drawLine(QPointF(*a), QPointF(*b))
    elif nome == "abrir":                                   # pasta amarela com seta verde
        p.setPen(QPen(QColor("#8d6e00"), 1.4))
        p.setBrush(QColor("#ffd54f"))
        p.drawPolygon(QPolygonF([QPointF(2, 9), QPointF(11, 9), QPointF(13, 12), QPointF(26, 12), QPointF(26, 28),
                                 QPointF(2, 28)]))
        p.setBrush(QColor("#ffca28"))
        p.drawPolygon(QPolygonF([QPointF(2, 28), QPointF(7, 16), QPointF(30, 16), QPointF(26, 28)]))
        p.setPen(QPen(VERDE, 3, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(20, 11), QPointF(26, 3))
        p.setPen(Qt.NoPen)
        p.setBrush(VERDE)
        p.drawPolygon(QPolygonF([QPointF(29, 0), QPointF(29, 8), QPointF(21, 3)]))
    elif nome == "salvar":                                  # disquete azul
        p.setPen(QPen(QColor("#0d47a1"), 1.4))
        p.setBrush(AZUL)
        p.drawPolygon(QPolygonF([QPointF(4, 4), QPointF(24, 4), QPointF(28, 8), QPointF(28, 28), QPointF(4, 28)]))
        p.setBrush(PAPEL)
        p.drawRect(QRectF(8, 4, 14, 9))
        p.setBrush(QColor("#455a64"))
        p.drawRect(QRectF(17, 5.5, 3, 6))
        p.setBrush(QColor("#e3f2fd"))
        p.drawRect(QRectF(8, 17, 16, 11))
    elif nome == "imprimir":
        p.setPen(QPen(ESCURO, 1.4))
        p.setBrush(PAPEL)
        p.drawRect(QRectF(9, 3, 14, 9))
        p.setBrush(QColor("#78909c"))
        p.drawRoundedRect(QRectF(3, 11, 26, 12), 2, 2)
        p.setBrush(PAPEL)
        p.drawRect(QRectF(9, 19, 14, 10))
        p.setPen(QPen(CINZA, 1))
        for y in (22, 25):
            p.drawLine(QPointF(11, y), QPointF(21, y))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#76ff03"))
        p.drawEllipse(QPointF(25, 15), 1.5, 1.5)
    elif nome in ("desfazer", "refazer"):
        _seta_curva(p, nome == "desfazer", AZUL if ativo else CINZA)
    elif nome == "selecionar":                              # cursor de seta
        p.setPen(QPen(ESCURO, 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(PAPEL)
        p.drawPolygon(QPolygonF([QPointF(8, 3), QPointF(8, 25), QPointF(13, 20), QPointF(17, 29), QPointF(21, 27),
                                 QPointF(17, 19), QPointF(24, 19)]))
    elif nome == "rodar":                                   # semáforo (Reconstruir do SOLIDWORKS → rodar a análise)
        p.setPen(QPen(ESCURO, 1.4))
        p.setBrush(QColor("#37474f"))
        p.drawRoundedRect(QRectF(10, 2, 12, 28), 4, 4)
        p.setPen(Qt.NoPen)
        for y, c in ((8, VERMELHO), (16, AMARELO), (24, VERDE)):
            p.setBrush(QBrush(c if ativo else CINZA))
            p.drawEllipse(QPointF(16, y), 3.6, 3.6)
    p.end()
    return pm


def icone_arquivo(nome: str) -> QIcon:
    ic = QIcon()
    for t in (16, 24, 32, 48):
        ic.addPixmap(desenhar(nome, t), QIcon.Normal)
        ic.addPixmap(desenhar(nome, t, ativo=False), QIcon.Disabled)
    return ic
