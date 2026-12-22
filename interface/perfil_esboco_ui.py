"""Área de desenho do perfil DESENHADO (Editar perfil › Criar perfil): esboço 2D com linha, retângulo, círculo, arco,
cotas de comando (clicar no valor e digitar muda o desenho), apagar e desfazer; snap a pontas/centros e à grade.
Pontas soltas (contorno aberto) em vermelho; regiões escolhidas pintadas de azul (clique no modo Região).

Widget próprio com QPainter (não usa a vista pyvista); o esboço e as contas estão em nucleo.perfil_desenho(_secao).
"""
from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QInputDialog, QWidget

from nucleo import perfil_desenho as D
from nucleo import perfil_desenho_secao as S
from nucleo.relacoes.referencias import raio

MODOS = ("selecionar", "linha", "retangulo", "circulo", "arco", "cota", "apagar", "regiao")
SNAP_PX = 9.0
COR_ENT, COR_SEL, COR_COTA = QColor("#263238"), QColor("#1565c0"), QColor("#e65100")
COR_SOLTA, COR_REG = QColor("#d32f2f"), QColor(66, 165, 245, 90)


class EsbocoPerfil(QWidget):
    """Esboço da seção (x = largura, y = altura, mm). Sinal mudou após cada alteração do desenho."""
    mudou = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(320, 300)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.e = D.vazio()
        self.modo, self.pend, self.refs_cota, self.sel = "linha", [], [], None
        self.mouse = None
        self.grade = 5.0
        self.esc, self.centro = 2.0, np.array([50.0, 50.0])
        self.pilha: list[dict] = []
        self.estado = S.verificar(self.e)
        self._rs: list = []
        self._caixas: list = []                     # (QRectF, k) do texto de cada cota (clique para editar)
        self._arrasto = None
        self.pedir_valor = self._pedir_valor      # testes trocam (sem diálogo)

    # ---------------------------------------------------------------- estado
    def carregar(self, e: dict):
        self.e, self.pilha, self.pend, self.sel = e, [], [], None
        self._atualizar(emitir=False)
        self.ajustar()

    def definir_modo(self, modo: str):
        if modo not in MODOS:
            raise ValueError(modo)
        self.modo, self.pend, self.refs_cota = modo, [], []
        self.setCursor(Qt.ArrowCursor if modo in ("selecionar", "apagar", "regiao") else Qt.CrossCursor)
        self.update()

    def _atualizar(self, emitir=True):
        self.estado = S.verificar(self.e)
        self._rs = S.regioes(self.e) if self.estado["fechado"] else []
        self.update()
        if emitir:
            self.mudou.emit()

    def alterar(self, fn, manter: bool = True):
        """Executa uma mudança do desenho com desfazer; a escolha de regiões acompanha se a topologia não mudou
        (manter=False: a própria mudança é a escolha de regiões)."""
        antes = D.copia(self.e)
        rs0, sel0 = (self._rs, self.estado["escolhidas"]) if self._rs else ([], [])
        try:
            out = fn()
        except ValueError:
            self.e.clear()
            self.e.update(antes)
            raise
        self.pilha.append(antes)
        if rs0 and manter:
            S.manter_escolha(self.e, rs0, sel0)
        self._atualizar()
        return out

    def desfazer(self) -> bool:
        if not self.pilha:
            return False
        self.e = self.pilha.pop()
        self.pend, self.sel = [], None
        self._atualizar()
        return True

    # ---------------------------------------------------------------- ações (também para os testes)
    def editar_cota(self, k: int, valor: float | None = None) -> bool:
        c = self.e["cotas"][k]
        if valor is None:
            valor = self.pedir_valor(f"Cota ({c['tipo']})", float(c["valor"]))
            if valor is None:
                return False
        try:
            self.alterar(lambda: D.mudar_cota(self.e, k, valor))
        except ValueError as ex:
            self.estado = dict(self.estado, msg=f"Cota recusada: {ex}")
            self.mudou.emit()
            return False
        return True

    def cotar(self, refs: list[str], valor: float | None = None) -> bool:
        try:
            tipo = D.tipo_cota(self.e, refs)
            atual = D.valor_cota(self.e, tipo, refs)
            if valor is None:
                valor = self.pedir_valor("Cota", atual)
                if valor is None:
                    return False
            self.alterar(lambda: D.cotar(self.e, refs, valor, tipo))
        except ValueError as ex:
            self.estado = dict(self.estado, msg=f"Cota recusada: {ex}")
            self.mudou.emit()
            return False
        return True

    def _pedir_valor(self, titulo: str, atual: float):
        v, ok = QInputDialog.getDouble(self, titulo, "Valor (mm):", atual, 0.001, 1e6, 3)
        return v if ok else None

    # ---------------------------------------------------------------- vista
    def T(self, x, y) -> QPointF:
        return QPointF(self.width() / 2 + (x - self.centro[0]) * self.esc,
                       self.height() / 2 - (y - self.centro[1]) * self.esc)

    def mundo(self, q: QPointF) -> np.ndarray:
        return np.array([(q.x() - self.width() / 2) / self.esc + self.centro[0],
                         -(q.y() - self.height() / 2) / self.esc + self.centro[1]])

    def ajustar(self):
        ps = D.pontos(self.e)
        for o in self.e["arcos"]:
            c, r = D.p2(o["c"]), raio(o)
            ps += [c - r, c + r]
        if not ps:
            self.esc, self.centro = min(self.width(), self.height()) / 160.0, np.array([50.0, 50.0])
        else:
            P = np.array(ps)
            lo, hi = P.min(axis=0), P.max(axis=0)
            self.centro = (lo + hi) / 2
            tam = max(float((hi - lo).max()), 10.0)
            self.esc = min(self.width(), self.height()) * 0.7 / tam
        self.update()

    def snap(self, q: QPointF) -> np.ndarray:
        w = self.mundo(q)
        tol = SNAP_PX / self.esc
        perto = [p for p in D.pontos(self.e) if np.linalg.norm(p - w) <= tol]
        if self.pend:
            perto += [p for p in self.pend if np.linalg.norm(p - w) <= tol]
        if perto:
            return min(perto, key=lambda p: float(np.linalg.norm(p - w))).copy()
        g = self.grade
        return np.round(w / g) * g if g > 0 else w

    # ---------------------------------------------------------------- mouse/teclado
    def clicar(self, w, botao=Qt.LeftButton, tela: QPointF | None = None):
        """Clique em coordenadas do desenho (w, mm) — o mouse chama com o ponto já com snap."""
        w = np.asarray(w, float)
        tela = self.T(*w) if tela is None else tela
        if botao != Qt.LeftButton:
            self.pend, self.refs_cota = [], []
            self.update()
            return
        k = next((k for r, k in self._caixas if r.contains(tela)), None)
        if k is not None and self.modo in ("selecionar", "cota"):
            self.editar_cota(k)
            return
        tol = SNAP_PX / self.esc
        try:
            self._clique_modo(w, tol)
        except ValueError as ex:
            self.estado = dict(self.estado, msg=str(ex))
            self.pend = []
            self.mudou.emit()
        self.update()

    def _clique_modo(self, w, tol):
        m = self.modo
        if m == "linha":
            if self.pend:
                a = self.pend[-1]
                if np.linalg.norm(w - a) > 1e-9:
                    self.alterar(lambda: D.linha(self.e, a, w))
                fechou = len(self.pend) > 1 and np.linalg.norm(w - self.pend[0]) < 1e-9
                self.pend = [] if fechou else self.pend + [w]
            else:
                self.pend = [w]
        elif m == "retangulo":
            if self.pend:
                p = self.pend[0]
                self.pend = []
                self.alterar(lambda: D.retangulo(self.e, p, w))
            else:
                self.pend = [w]
        elif m == "circulo":
            if self.pend:
                c = self.pend[0]
                self.pend = []
                self.alterar(lambda: D.circulo(self.e, c, float(np.linalg.norm(w - c))))
            else:
                self.pend = [w]
        elif m == "arco":
            if len(self.pend) == 2:
                c, a = self.pend
                self.pend = []
                self.alterar(lambda: D.arco(self.e, c, a, w))
            else:
                self.pend.append(w)
        elif m in ("selecionar", "apagar"):
            ref = D.entidade_em(self.e, w, tol)
            self.sel = ref
            if m == "apagar" and ref:
                self.apagar_sel()
        elif m == "cota":
            ref = D.ponto_ref(self.e, w, tol) or D.entidade_em(self.e, w, tol)
            if ref and ref not in self.refs_cota:
                self.refs_cota.append(ref)
            if len(self.refs_cota) == 2 or (ref is None and self.refs_cota):
                refs, self.refs_cota = self.refs_cota, []
                self.cotar(refs)
        elif m == "regiao":
            self.alterar_regiao(w)

    def alterar_regiao(self, w):
        if not self.estado["fechado"]:
            raise ValueError(self.estado["msg"])
        self.alterar(lambda: S.alternar(self.e, w), manter=False)

    def apagar_sel(self) -> bool:
        if not self.sel:
            return False
        ref, self.sel = self.sel, None
        self.alterar(lambda: D.apagar(self.e, ref))
        return True

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MiddleButton:
            self._arrasto = (ev.position(), self.centro.copy())
            return
        self.clicar(self.snap(ev.position()), ev.button(), ev.position())

    def mouseMoveEvent(self, ev):
        if self._arrasto is not None:
            q0, c0 = self._arrasto
            d = ev.position() - q0
            self.centro = c0 - np.array([d.x(), -d.y()]) / self.esc
        self.mouse = self.snap(ev.position())
        self.update()

    def mouseReleaseEvent(self, ev):
        self._arrasto = None

    def wheelEvent(self, ev):
        w0 = self.mundo(ev.position())
        self.esc *= 1.15 if ev.angleDelta().y() > 0 else 1 / 1.15
        self.centro += w0 - self.mundo(ev.position())
        self.update()

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape:
            self.pend, self.refs_cota = [], []
        elif ev.key() == Qt.Key_Delete:
            self.apagar_sel()
        elif ev.key() == Qt.Key_Z and ev.modifiers() & Qt.ControlModifier:
            self.desfazer()
        else:
            return super().keyPressEvent(ev)
        self.update()

    # ---------------------------------------------------------------- pintura
    def _grade(self, p):
        g = self.grade if self.grade > 0 else 10.0
        while g * self.esc < 8:
            g *= 2
        lo, hi = self.mundo(QPointF(0, self.height())), self.mundo(QPointF(self.width(), 0))
        p.setPen(QPen(QColor("#eceff1"), 1))
        for x in np.arange(math.floor(lo[0] / g) * g, hi[0] + g, g):
            p.drawLine(self.T(x, lo[1]), self.T(x, hi[1]))
        for y in np.arange(math.floor(lo[1] / g) * g, hi[1] + g, g):
            p.drawLine(self.T(lo[0], y), self.T(hi[0], y))
        p.setPen(QPen(QColor("#90a4ae"), 1))
        o = self.T(0, 0)
        p.drawLine(o - QPointF(8, 0), o + QPointF(8, 0))
        p.drawLine(o - QPointF(0, 8), o + QPointF(0, 8))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#ffffff"))
        self._grade(p)
        sel = set(self.estado["escolhidas"]) if self._rs else set()
        for k, r in enumerate(self._rs):                      # regiões escolhidas (com furos)
            if k not in sel:
                continue
            path = QPainterPath()
            path.setFillRule(Qt.OddEvenFill)
            for anel in [r["anel"], *r["furos"]]:
                path.addPolygon(QPolygonF([self.T(*q) for q in anel] + [self.T(*anel[0])]))
            p.fillPath(path, COR_REG)
        for a, b, ref in self._tracos():
            cor = COR_SEL if ref in (self.sel, *self.refs_cota) else COR_ENT
            p.setPen(QPen(cor, 2.2 if cor == COR_SEL else 1.6))
            p.drawLine(self.T(*a), self.T(*b))
        p.setPen(QPen(COR_ENT, 1))
        p.setBrush(QColor("#ffffff"))
        for q in D.pontos(self.e):
            p.drawEllipse(self.T(*q), 2.5, 2.5)
        p.setPen(QPen(COR_SOLTA, 2))
        p.setBrush(Qt.NoBrush)
        for q in self.estado["soltas"]:                       # contorno aberto: onde
            p.drawEllipse(self.T(*q), 7, 7)
        self._cotas(p)
        self._previa(p)
        p.end()

    def _tracos(self):
        for o in self.e["linhas"]:
            yield D.p2(o["a"]), D.p2(o["b"]), f"L{o['id']}"
        for o in self.e["arcos"]:
            sub = D.vazio()
            sub["arcos"] = [o]
            for a, b in S.segmentos(sub):
                yield a, b, f"A{o['id']}"

    def _cotas(self, p):
        self._caixas = []
        fm = p.fontMetrics()
        for k, c in enumerate(self.e["cotas"]):
            a, b, t = D.pos_cota(self.e, c)
            A, B = self.T(*a), self.T(*b)
            d = B - A
            n = math.hypot(d.x(), d.y()) or 1.0
            off = QPointF(-d.y() / n, d.x() / n) * (16 if c["tipo"] not in ("raio", "diametro") else 0)
            p.setPen(QPen(COR_COTA, 1.1))
            p.drawLine(A + off, B + off)
            if off.manhattanLength():
                p.setPen(QPen(QColor("#90a4ae"), 0.8, Qt.DashLine))
                p.drawLine(A, A + off)
                p.drawLine(B, B + off)
            txt = D.texto_cota(c)
            m = (A + B) / 2 + off * 1.6 if off.manhattanLength() else self.T(*t)
            r = QRectF(m.x() - fm.horizontalAdvance(txt) / 2 - 4, m.y() - fm.height() / 2 - 1,
                       fm.horizontalAdvance(txt) + 8, fm.height() + 2)
            p.setPen(QPen(COR_COTA, 1))
            p.setBrush(QColor(255, 243, 224))
            p.drawRoundedRect(r, 3, 3)
            p.drawText(r, Qt.AlignCenter, txt)
            self._caixas.append((r, k))
        p.setBrush(Qt.NoBrush)

    def _previa(self, p):
        if not self.pend or self.mouse is None:
            return
        p.setPen(QPen(COR_SEL, 1.2, Qt.DashLine))
        a, w = self.pend[-1], self.mouse
        if self.modo == "linha":
            p.drawLine(self.T(*a), self.T(*w))
        elif self.modo == "retangulo":
            p.drawRect(QRectF(self.T(*a), self.T(*w)).normalized())
        elif self.modo in ("circulo", "arco"):
            c = self.pend[0]
            r = float(np.linalg.norm((self.pend[1] if len(self.pend) > 1 else w) - c)) * self.esc
            p.drawEllipse(self.T(*c), r, r)
