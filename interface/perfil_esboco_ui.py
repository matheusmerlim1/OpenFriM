"""Área de desenho do perfil DESENHADO (Editar perfil › Criar perfil): esboço 2D com linha, retângulo, círculo, arco,
cotas de comando (clicar no valor e digitar muda o desenho), apagar e desfazer; snap a pontas/centros e à grade.
Pontas soltas (contorno aberto) em vermelho; regiões escolhidas pintadas de azul (clique no modo Região).

Widget próprio com QPainter (não usa a vista pyvista); o esboço e as contas estão em nucleo.perfil_desenho(_secao).
"""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtWidgets import QInputDialog, QWidget

from nucleo import perfil_desenho as D
from nucleo import perfil_desenho_secao as S
from nucleo.relacoes.referencias import raio
from interface.perfil_esboco_pintura import (COR_COTA, COR_ENT, COR_REG, COR_SEL, COR_SOLTA,  # noqa: F401
                                              PinturaEsbocoMixin)

MODOS = ("selecionar", "linha", "retangulo", "circulo", "arco", "cota", "apagar", "regiao")
SNAP_PX = 9.0


class EsbocoPerfil(PinturaEsbocoMixin, QWidget):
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
