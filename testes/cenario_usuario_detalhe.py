"""Cenário de usuário do detalhamento: dirige a janela REAL do OpenFriM como uma pessoa — clica na aba
"9 Detalhamento", nos botões da faixa (com o estado de botão apertado), na folha (ferramentas), arrasta itens,
duplo clique, Delete, Ctrl+Z — e, se houver um Filme, grava cada quadro da janela (QWidget.grab, fora da tela) com o
cursor desenhado indo até o alvo, o clique marcado e a legenda do passo (GIF/MP4).

Uso (testes/test_detalhe_cenario_usuario.py; gravação do vídeo: Filme(j, fps=8) e filme.salvar_gif/mp4):
    c = Cenario(j, Filme(j))            # ou Cenario(j) sem gravar
    c.aba()                             # 9 Detalhamento
    c.botao("Balão", "Autobalão")       # seta ▾ + item do menu
    c.folha(1); c.botao("Chamada de detalhe"); c.clicar_papel(x, y)
    c.arrastar(item, dx, dy); c.tecla(Qt.Key_Delete); c.desfazer(); c.exportar_pdf(caminho)
"""
from __future__ import annotations

import contextlib
import math

from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, QSizeF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QMouseEvent, QPainter, QPen, QPolygonF
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QToolButton, QWidget

TITULO = "9 Detalhamento"
LARG_FILME = 1280               # px de largura dos quadros gravados
SETA = ((0, 0), (0, 17), (4.5, 13), (8, 21), (11, 19.5), (7.5, 12), (13, 12))   # cursor (ponta em 0, 0)


class Filme:
    """Quadros da janela com o cursor, o destaque do alvo e a legenda; sem Filme o cenário só age."""

    def __init__(self, j: QWidget, fps: int = 8, passos_mov: int = 5):
        self.j, self.fps, self.passos_mov = j, fps, passos_mov
        self.quadros: list = []
        self.cursor = QPointF(j.width() * 0.5, j.height() * 0.6)
        self.texto = ""
        self.alvo: QRectF | None = None

    def legenda(self, texto: str, segurar: int = 4):
        self.texto = texto
        self.quadro(segurar)

    def quadro(self, n: int = 1, clique: float = 0.0, apertado: bool = False):
        QApplication.processEvents()
        px = self.j.grab()
        p = QPainter(px)
        p.setRenderHint(QPainter.Antialiasing)
        if self.alvo is not None:                                    # destaque do controle/ponto (hover)
            p.setPen(QPen(QColor(255, 140, 0), 2.5))
            p.setBrush(QColor(255, 200, 0, 60 if not apertado else 120))
            p.drawRoundedRect(self.alvo, 4, 4)
        if clique:                                                   # onda do clique
            p.setPen(QPen(QColor(220, 30, 30), 3))
            p.setBrush(Qt.NoBrush)
            r = 6 + 16 * clique
            p.drawEllipse(self.cursor, r, r)
        poli = QPolygonF([self.cursor + QPointF(x, y) for x, y in SETA])
        p.setPen(QPen(QColor(255, 255, 255), 1.5))
        p.setBrush(QColor(0, 0, 0))
        p.drawPolygon(poli)
        if self.texto:                                               # legenda do passo, embaixo
            f = QFont("Segoe UI", 15, QFont.Bold)
            p.setFont(f)
            h = 44
            caixa = QRectF(0, px.height() - h, px.width(), h)
            p.fillRect(caixa, QColor(20, 30, 45, 215))
            p.setPen(QColor(255, 255, 255))
            p.drawText(caixa, Qt.AlignCenter, self.texto)
        p.end()
        img = px.toImage().scaledToWidth(min(LARG_FILME, px.width()), Qt.SmoothTransformation)
        self.quadros += [img] * max(1, n)

    def mover(self, alvo: QPointF, ret: QRectF | None = None):
        a = QPointF(self.cursor)
        for k in range(1, self.passos_mov + 1):
            t = k / self.passos_mov
            t = t * t * (3 - 2 * t)                                  # suave (ease in/out)
            self.cursor = a + (alvo - a) * t
            self.alvo = ret if k == self.passos_mov else None
            self.quadro()

    def clicar(self, apertado_fn=None):
        """Quadros do clique: apertado (o botão afunda) e a onda."""
        if apertado_fn is not None:
            apertado_fn(True)
        self.quadro(2, clique=0.3, apertado=True)
        if apertado_fn is not None:
            apertado_fn(False)
        self.quadro(1, clique=0.8)
        self.alvo = None

    def salvar_gif(self, caminho: str, max_lado: int = 960) -> str:
        from PIL import Image
        ims = []
        for q in self.quadros:
            q = q.scaledToWidth(min(max_lado, q.width()), Qt.SmoothTransformation)
            q = q.convertToFormat(QImage.Format.Format_RGB888)
            b = bytes(q.constBits())[: q.sizeInBytes()]
            im = Image.frombuffer("RGB", (q.width(), q.height()), b, "raw", "RGB", q.bytesPerLine(), 1)
            ims.append(im.quantize(colors=128))
        ims[0].save(caminho, save_all=True, append_images=ims[1:], duration=int(1000 / self.fps), loop=0,
                    optimize=True)
        return caminho

    def salvar_mp4(self, caminho: str) -> str | None:
        try:
            import cv2
            import numpy as np
        except ImportError:
            return None
        q0 = self.quadros[0]
        w, h = q0.width() // 2 * 2, q0.height() // 2 * 2
        vw = cv2.VideoWriter(caminho, cv2.VideoWriter_fourcc(*"mp4v"), self.fps, (w, h))
        for q in self.quadros:
            q = q.convertToFormat(QImage.Format.Format_RGB888)
            a = np.frombuffer(bytes(q.constBits())[: q.sizeInBytes()], np.uint8).reshape(q.height(),
                                                                                       q.bytesPerLine())
            a = a[:, : q.width() * 3].reshape(q.height(), q.width(), 3)[:h, :w]
            vw.write(cv2.cvtColor(np.ascontiguousarray(a), cv2.COLOR_RGB2BGR))
        vw.release()
        return caminho


class Cenario:
    """As ações de quem usa a aba Detalhamento, pelos widgets de verdade (QTest), gravadas no Filme se houver."""

    def __init__(self, j, filme: Filme | None = None):
        self.j, self.filme = j, filme
        self.passos: list[str] = []

    # ---- infraestrutura ----------------------------------------------------------------------------------------
    @property
    def ed(self):
        return self.j.det_editor

    def pe(self, n: int = 3):
        for _ in range(n):
            QApplication.processEvents()

    def legenda(self, texto: str, segurar: int = 4):
        self.passos.append(texto)
        if self.filme is not None:
            self.filme.legenda(texto, segurar)

    def _na_janela(self, w: QWidget, p: QPoint) -> QPointF:
        return QPointF(w.mapTo(self.j, p))

    def _ret(self, w: QWidget, r=None) -> QRectF:
        r = r if r is not None else w.rect()
        tl = w.mapTo(self.j, r.topLeft())
        return QRectF(tl.x(), tl.y(), r.width(), r.height())

    def _ir(self, w: QWidget, p: QPoint, ret: QRectF | None = None, apertado_fn=None):
        QTest.mouseMove(w, p)                                        # hover de verdade
        if self.filme is not None:
            self.filme.mover(self._na_janela(w, p), ret)
            self.filme.clicar(apertado_fn)

    # ---- faixa e abas --------------------------------------------------------------------------------------------
    def aba(self, titulo: str = TITULO):
        cm = self.j.cm
        k = next(i for i in range(cm.abas.count()) if cm.abas.tabText(i) == titulo)
        r = cm.abas.tabRect(k)
        self._ir(cm.abas, r.center(), self._ret(cm.abas, r))
        QTest.mouseClick(cm.abas, Qt.LeftButton, Qt.NoModifier, r.center())
        self.pe()
        if self.filme is not None:
            self.filme.quadro(3)

    def botao(self, nome: str, variante: str | None = None):
        """Botão da faixa da aba atual (o texto que a pessoa lê); variante = item do menu da seta ▾."""
        pg = self.j.cm.paginas[self.j.cm.atual()]
        b = pg.botoes.get(nome) or next(x for x in pg.findChildren(QToolButton)
                                        if x.defaultAction() is not None and x.defaultAction().text() == nome)
        assert b.isVisible() and b.isEnabled(), nome
        if variante:
            seta = QPoint(b.width() - 6, b.height() - 6) if b.popupMode() else b.rect().center()
            self._ir(b, seta, self._ret(b), b.setDown)
            acao = next(a for a in b.menu().actions() if a.text() == variante)
            acao.trigger()                                           # o item do menu (QMenu.exec bloquearia)
        else:
            self._ir(b, b.rect().center(), self._ret(b), b.setDown)
            QTest.mouseClick(b, Qt.LeftButton, Qt.NoModifier, b.rect().center())
        self.pe()
        if self.filme is not None:
            self.filme.quadro(3)

    def folha(self, k: int):
        """Clica na aba da folha k (embaixo, como no SOLIDWORKS)."""
        ab = self.ed.abas
        r = ab.tabRect(k)
        self._ir(ab, r.center(), self._ret(ab, r))
        QTest.mouseClick(ab, Qt.LeftButton, Qt.NoModifier, r.center())
        self.pe()
        if self.filme is not None:
            self.filme.quadro(3)

    # ---- folha ---------------------------------------------------------------------------------------------------
    def _pos(self, x: float, y: float) -> QPoint:
        from nucleo.detalhe import formatos as F
        H = F.tamanho(self.ed.des.folhas[self.ed.k].formato)[1]
        return self.ed.vista.mapFromScene(QPointF(x, H - y))

    def clicar_papel(self, x: float, y: float):
        vp = self.ed.vista.viewport()
        p = self._pos(x, y)
        self._ir(vp, p, QRectF(self._na_janela(vp, p) - QPointF(8, 8), QSizeF(16, 16)))
        QTest.mouseClick(vp, Qt.LeftButton, Qt.NoModifier, p)
        self.pe()

    def duplo(self, item):
        vp = self.ed.vista.viewport()
        p = self.ed.vista.mapFromScene(item.sceneBoundingRect().center())
        self._ir(vp, p)
        QTest.mouseDClick(vp, Qt.LeftButton, Qt.NoModifier, p)
        self.pe()

    def selecionar(self, item):
        vp = self.ed.vista.viewport()
        p = self._ponto_do_item(item)
        self._ir(vp, p)
        QTest.mouseClick(vp, Qt.LeftButton, Qt.NoModifier, p)
        self.pe()

    def _ponto_do_item(self, item) -> QPoint:
        """Um ponto do viewport em cima do item (o centro do retângulo dele; senão um canto do traço)."""
        v = self.ed.vista
        r = item.sceneBoundingRect()
        for q in (r.center(), r.topLeft() + QPointF(r.width() * 0.3, r.height() * 0.5),
                  r.topLeft() + QPointF(r.width() * 0.5, r.height() * 0.3)):
            p = v.mapFromScene(q)
            it = v.itemAt(p)
            while it is not None and it is not item:
                it = it.parentItem()
            if it is item:
                return p
        return v.mapFromScene(r.center())

    def arrastar(self, item, dx_mm: float, dy_mm: float, passos: int = 6):
        """Aperta em cima do item, arrasta (dx, dy em mm do papel; y para cima) e solta — o editor grava."""
        v = self.ed.vista
        vp = v.viewport()
        p0 = self._ponto_do_item(item)
        q0 = v.mapToScene(p0)
        p1 = v.mapFromScene(q0 + QPointF(dx_mm, -dy_mm))
        self._ir(vp, p0)
        self._evento(vp, QEvent.MouseButtonPress, p0, Qt.LeftButton, Qt.LeftButton)
        for k in range(1, passos + 1):
            pk = p0 + (p1 - p0) * (k / passos)
            self._evento(vp, QEvent.MouseMove, pk, Qt.NoButton, Qt.LeftButton)
            if self.filme is not None:
                self.filme.cursor = self._na_janela(vp, pk)
                self.filme.quadro()
        self._evento(vp, QEvent.MouseButtonRelease, p1, Qt.LeftButton, Qt.NoButton)
        self.pe()

    @staticmethod
    def _evento(w, tipo, p: QPoint, botao, botoes):
        ev = QMouseEvent(tipo, QPointF(p), QPointF(w.mapToGlobal(p)), botao, botoes, Qt.NoModifier)
        QApplication.sendEvent(w, ev)

    def tecla(self, k, mod=Qt.NoModifier):
        QTest.keyClick(self.ed.vista, k, mod)
        self.pe()
        if self.filme is not None:
            self.filme.quadro(3)

    def desfazer(self):
        self.tecla(Qt.Key_Z, Qt.ControlModifier)

    def refazer(self):
        self.tecla(Qt.Key_Y, Qt.ControlModifier)

    # ---- diálogos (a pessoa digita) ------------------------------------------------------------------------------
    @contextlib.contextmanager
    def digitando(self, texto: str):
        """O próximo pedido de texto do editor recebe o que a pessoa digitou."""
        ant = self.ed.pedir_texto
        self.ed.pedir_texto = lambda *a: texto
        try:
            yield
        finally:
            self.ed.pedir_texto = ant

    def exportar(self, botao: str, caminho: str) -> str:
        ant = QFileDialog.getSaveFileName
        QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (caminho, ""))
        try:
            self.botao(botao)
        finally:
            QFileDialog.getSaveFileName = ant
        return caminho


def janela(largura: int = 1600, altura: int = 900):
    """Janela do OpenFriM fora da tela do usuário (offscreen), no tamanho do filme."""
    from interface.app import Janela
    if QApplication.platformName() != "offscreen":                   # nunca na tela do usuário
        raise RuntimeError("cenário de usuário só com QT_QPA_PLATFORM=offscreen")
    j = Janela(fora_da_tela=True)
    j.resize(largura, altura)
    j.show()                                                         # mostrada no offscreen: widgets visíveis
    QApplication.processEvents()
    return j


def no_papel(v, x: float, y: float) -> tuple[float, float]:
    """Ponto (mm do modelo, coordenadas da vista v) → papel."""
    from nucleo.detalhe import ampliado as AM
    return AM.no_papel(v, x, y)


def ponto_no(v, m, n) -> tuple[float, float]:
    """Nó n do modelo → papel na vista v."""
    from nucleo.detalhe import projecao as P
    return no_papel(v, *P.ponto_vista(v.nome, m.juntas[n]))


def distancia(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])
