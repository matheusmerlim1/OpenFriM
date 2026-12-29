"""Itens da cena do detalhamento: um QGraphicsItem por grupo de primitivas (nucleo/detalhe/primitivas.Grupo).

Arrastar como no SOLIDWORKS:
  vista  — move a vista inteira (cotas e balões são filhos: vão junto);
  cota   — muda só o afastamento da linha de cota (horizontal: para cima/baixo; vertical e EL: para os lados);
  balão  — move o círculo; a ponta da linha de chamada fica na barra;
  nota   — move a nota;
  chamada — move o símbolo do detalhe / o texto da nota com chamada (a ponta fica); pegando a borda do círculo do
            detalhe, muda o raio (a vista ampliada acompanha).
Ao soltar, a cena avisa o editor (ouvinte.soltou(item)), que grava a edição (com desfazer) e refaz a folha. Duplo
clique: ouvinte.duplo(item) (editar texto/escala)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QGraphicsItem

from interface.detalhe import pintura as PT
from nucleo.detalhe import primitivas as PR

PRETO = QColor("#111111")
AZUL = QColor("#1565c0")
MOVEIS = ("vista", "cota", "balao", "nota", "chamada")


class ItemGrupo(QGraphicsItem):
    def __init__(self, g: PR.Grupo, pai=None):
        super().__init__(pai)
        self._ret = QRectF()
        self.g = g
        self.tipo = g.tipo
        self.dados = dict(g.dados)
        self._ini = None
        self._ini_dados = None
        self.setPos(g.ancora[0], -g.ancora[1])
        self._prims(g.prims)
        sel = g.tipo in MOVEIS + ("campo",)
        self.setFlag(QGraphicsItem.ItemIsSelectable, sel)
        self.setFlag(QGraphicsItem.ItemIsMovable, g.tipo in ("vista", "nota"))
        self.setAcceptHoverEvents(sel)
        if g.tipo in ("cota", "balao", "nota", "campo", "chamada"):
            self.setZValue(2)
        self.cor = QColor(g.cor) if g.cor else PRETO
        if g.tipo == "vista" and self.dados.get("trava"):
            self.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)

    def itemChange(self, mudanca, valor):
        """Vista alinhada (projetada): só anda na direção livre, como no SOLIDWORKS."""
        if mudanca == QGraphicsItem.ItemPositionChange and self.tipo == "vista" and self.dados.get("trava"):
            p0 = self.pos()
            return QPointF(p0.x(), valor.y()) if self.dados["trava"] == "x" else QPointF(valor.x(), p0.y())
        return super().itemChange(mudanca, valor)

    def _prims(self, prims):
        self.prepareGeometryChange()
        self.prims = prims
        self.caminhos = PT.caminhos(prims)
        self._ret = PT.retangulo(prims, self.caminhos)
        if self.tipo == "campo":
            self._ret = QRectF(0, -self.dados["h"], self.dados["w"], self.dados["h"])

    def boundingRect(self) -> QRectF:
        return self._ret

    def paint(self, pt, opcao, widget=None):
        cor = AZUL if self.isSelected() else self.cor
        PT.pintar(pt, self.prims, self.caminhos, cor, self.isSelected())

    # ---- arrastar ----------------------------------------------------------------------------------------------
    def mousePressEvent(self, ev):
        self._ini = ev.scenePos()
        self._ini_pos = self.pos()
        self._ini_dados = dict(self.dados)
        self.dados.pop("_arrasto", None)
        if self.tipo == "chamada" and self.dados.get("tipo") == "detalhe" and self.na_borda(ev.scenePos()):
            self.dados["_arrasto"] = "raio"
        super().mousePressEvent(ev)

    def na_borda(self, p: QPointF, tol: float = 1.5) -> bool:
        """Ponto (cena) sobre a borda do círculo da chamada de detalhe (mm do papel), fora do símbolo."""
        import math
        from nucleo.detalhe import chamadas as CH
        x, y = p.x(), -p.y()
        px, py = (float(v) for v in self.dados.get("ponta") or (0.0, 0.0))
        sx, sy = (float(v) for v in self.dados.get("pos") or (px + 15.0, py + 10.0))
        ra = float(self.dados.get("raio") or CH.RAIO)
        return abs(math.hypot(x - px, y - py) - ra) <= tol and math.hypot(x - sx, y - sy) > CH.R_SIMBOLO

    def mouseMoveEvent(self, ev):
        if self._ini is None:
            return super().mouseMoveEvent(ev)
        d = ev.scenePos() - self._ini
        dx, dy = d.x(), -d.y()                               # no papel (y para cima)
        if self.tipo == "cota":
            self.arrastar_cota(dx, dy)
        elif self.tipo == "balao":
            p = self._ini_dados["pos"]
            self.dados["pos"] = (p[0] + dx, p[1] + dy)
            self._prims(PR.prims_balao(self.dados))
        elif self.tipo == "chamada" and self.dados.get("_arrasto") == "raio":
            import math
            from nucleo.detalhe import chamadas as CH
            px, py = (float(v) for v in self.dados.get("ponta") or (0.0, 0.0))
            q = ev.scenePos()
            self.dados["raio"] = max(1.0, math.hypot(q.x() - px, -q.y() - py))
            self._prims(CH.prims(self.dados))
        elif self.tipo == "chamada":
            from nucleo.detalhe import chamadas as CH
            p = self._ini_dados.get("pos") or (0.0, 0.0)
            self.dados["pos"] = [p[0] + dx, p[1] + dy]
            self._prims(CH.prims(self.dados))
        else:
            super().mouseMoveEvent(ev)

    def arrastar_cota(self, dx, dy):
        c = self._ini_dados
        if c.get("usuario"):                                 # Cota inteligente: na direção normal à cota
            from nucleo.detalhe import cotas_usuario as CU
            nx, ny = CU.normal(c)
            self.dados["lado"] = c["lado"] + dx * nx + dy * ny
        else:
            from nucleo.detalhe.eixos import ARRASTO
            self.dados["lado"] = max(1.0, c["lado"] + ARRASTO.get(c["tipo"], lambda a, b: 0.0)(dx, dy))
        self._prims(PR.prims_cota(self.dados, c["hw"], c["hh"], c["escala"], c["cx"], c["cy"]))

    def mouseReleaseEvent(self, ev):
        super().mouseReleaseEvent(ev)
        ini, self._ini = self._ini, None
        if ini is None or (ev.scenePos() - ini).manhattanLength() < 1e-6:
            return
        ouv = getattr(self.scene(), "ouvinte", None)
        if ouv is not None:
            ouv.soltou(self)

    def mouseDoubleClickEvent(self, ev):
        ouv = getattr(self.scene(), "ouvinte", None)
        if ouv is not None:
            ouv.duplo(self)
        else:
            super().mouseDoubleClickEvent(ev)

    def posicao_papel(self) -> tuple[float, float]:
        """Âncora do item no papel (y para cima), relativa ao pai."""
        p: QPointF = self.pos()
        return p.x(), -p.y()
