"""Cena de uma folha do detalhamento (QGraphicsScene em mm, y para baixo): fundo de papel branco + um ItemGrupo por
grupo de primitivas; cotas e balões são filhos da vista. Também a exportação de imagem (PNG de conferência) e o
desenho direto num QPainter (PDF)."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QGraphicsRectItem, QGraphicsScene

from interface.detalhe.itens import ItemGrupo
from nucleo.detalhe import formatos as F, primitivas as PR


class CenaFolha(QGraphicsScene):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.ouvinte = None
        self.itens: dict[str, ItemGrupo] = {}
        self.folha = None

    def montar(self, des, k: int):
        self.clear()
        self.itens = {}
        fo = des.folhas[k]
        self.folha = fo
        W, H = F.tamanho(fo.formato)
        self.setSceneRect(QRectF(-20, -20, W + 40, H + 40))
        papel = QGraphicsRectItem(0, 0, W, H)
        papel.setBrush(QBrush(QColor("white")))
        papel.setPen(QPen(Qt.NoPen))
        papel.setZValue(-10)
        self.addItem(papel)
        raiz = _Raiz(H)
        self.addItem(raiz)
        for g in PR.grupos(des, k):
            pai = self.itens.get(g.pai) if g.pai else raiz
            it = ItemGrupo(g, pai)
            self.itens[g.id] = it
        return self


class _Raiz(ItemGrupo):
    """Item vazio no canto inferior esquerdo do papel (y para cima a partir dele)."""

    def __init__(self, H: float):
        super().__init__(PR.Grupo("raiz", "", (0.0, -H), []))
        self.setFlag(self.GraphicsItemFlag.ItemHasNoContents, True)

    def boundingRect(self) -> QRectF:
        return QRectF()

    def paint(self, *a):
        pass


def pintar_folha(pt: QPainter, des, k: int, alvo: QRectF | None = None):
    """Desenha a folha k inteira (papel em mm) no QPainter — PDF e PNG."""
    cena = CenaFolha().montar(des, k)
    for it in cena.selectedItems():
        it.setSelected(False)
    W, H = F.tamanho(des.folhas[k].formato)
    cena.render(pt, alvo or QRectF(0, 0, W, H), QRectF(0, 0, W, H))


def png(des, k: int, arquivo, dpi: int = 150):
    W, H = F.tamanho(des.folhas[k].formato)
    px = dpi / 25.4
    img = QImage(int(W * px), int(H * px), QImage.Format_RGB32)
    img.fill(QColor("white"))
    pt = QPainter(img)
    pt.setRenderHint(QPainter.Antialiasing)
    pt.setRenderHint(QPainter.TextAntialiasing)
    pintar_folha(pt, des, k, QRectF(0, 0, img.width(), img.height()))
    pt.end()
    img.save(str(arquivo))
    return arquivo
