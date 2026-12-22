"""Controle da faixa da Análise otimizada (pedido de 22/dez: "algo pra ajustar esse range, tipo uma barra igual de
volume do computador para clicar e arrastar aumentando ou diminuindo"): uma barra com o valor ATUAL no meio e duas
alças — a da esquerda dá quantos valores abaixo, a da direita quantos acima (0 a MAX). Clicar na barra leva a alça
mais perto até ali; arrastar ajusta; setas do teclado (← → mexem na de cima, Shift+← → na de baixo).

LinhaVariavel: uma linha por variável — caixa de marcar (variar ou não), passo (cotas) ou ordem/série (perfis),
a barra e o texto vivo com os valores que vão rodar ("H: 800, 900, … 1 800 mm (11 valores)")."""
from __future__ import annotations

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QHBoxLayout, QLabel, QSizePolicy, QWidget)

from nucleo.otimizacao import faixas as F

MAX = 10
PASSOS = (10.0, 25.0, 50.0, 100.0, 200.0, 250.0, 500.0)


class BarraFaixa(QWidget):
    """Barra de dupla alça: menos (0–MAX, à esquerda do centro) e mais (0–MAX, à direita)."""
    mudou = Signal(int, int)

    def __init__(self, menos: int = 2, mais: int = 2, parent=None):
        super().__init__(parent)
        self.menos, self.mais = int(menos), int(mais)
        self._arrastando = None
        self.setMinimumSize(200, 30)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Arraste as alças: a da esquerda = quantos valores ABAIXO do atual, a da direita = quantos "
                        "ACIMA (como a barra de volume). Clique na barra para levar a alça mais perto até ali.")

    # ---- geometria
    def _x(self, k: int) -> float:
        m = 12.0
        return m + (self.width() - 2 * m) * (k + MAX) / (2 * MAX)

    def _k(self, x: float) -> int:
        m = 12.0
        k = round((x - m) / max(1.0, self.width() - 2 * m) * 2 * MAX - MAX)
        return max(-MAX, min(MAX, int(k)))

    def definir(self, menos: int, mais: int, emitir: bool = True):
        menos, mais = max(0, min(MAX, int(menos))), max(0, min(MAX, int(mais)))
        if (menos, mais) == (self.menos, self.mais):
            return
        self.menos, self.mais = menos, mais
        self.update()
        if emitir:
            self.mudou.emit(self.menos, self.mais)

    # ---- mouse / teclado
    def mousePressEvent(self, ev):
        k = self._k(ev.position().x())
        self._arrastando = "menos" if k < 0 or (k == 0 and self.menos >= self.mais and self.menos > 0) else "mais"
        self._mover(k)

    def mouseMoveEvent(self, ev):
        if self._arrastando:
            self._mover(self._k(ev.position().x()))

    def mouseReleaseEvent(self, _ev):
        self._arrastando = None

    def _mover(self, k: int):
        if self._arrastando == "menos":
            self.definir(max(0, -k), self.mais)
        else:
            self.definir(self.menos, max(0, k))

    def keyPressEvent(self, ev):
        d = {Qt.Key_Right: 1, Qt.Key_Left: -1}.get(ev.key())
        if d is None:
            return super().keyPressEvent(ev)
        if ev.modifiers() & Qt.ShiftModifier:
            self.definir(self.menos - d, self.mais)
        else:
            self.definir(self.menos, self.mais + d)

    # ---- desenho
    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pal = self.palette()
        cy = self.height() / 2
        trilho = pal.mid().color()
        p.setPen(Qt.NoPen)
        p.setBrush(trilho)
        p.drawRoundedRect(QRectF(self._x(-MAX), cy - 3, self._x(MAX) - self._x(-MAX), 6), 3, 3)
        cor = QColor("#1e88e5") if self.isEnabled() else pal.dark().color()
        p.setBrush(cor)
        p.drawRoundedRect(QRectF(self._x(-self.menos), cy - 4, self._x(self.mais) - self._x(-self.menos), 8), 4, 4)
        p.setPen(QPen(pal.text().color(), 1))
        for k in range(-MAX, MAX + 1):                      # marcas de cada valor; o atual mais alto
            x = self._x(k)
            h = 9 if k == 0 else 4
            p.drawLine(QPointF(x, cy + 6), QPointF(x, cy + 6 + h))
        for k in (-self.menos, self.mais):
            p.setPen(QPen(QColor("#0d47a1"), 1.4))
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(QPointF(self._x(k), cy), 7, 7)
        p.setPen(QPen(QColor("#ef6c00"), 2))
        p.drawLine(QPointF(self._x(0), cy - 9), QPointF(self._x(0), cy + 9))
        p.end()


class LinhaVariavel(QObject):
    """Uma variável numa linha da grade do grupo: [✓ rótulo] [passo | ordem] [série] [barra] [valores].
    Sinal mudou quando a lista de valores muda."""
    mudou = Signal()
    CABECALHO = ("Variar", "Passo / ordem", "", "Faixa de valores", "Valores que vão rodar")

    def __init__(self, var: dict, menos: int = 2, mais: int = 2, parent=None):
        super().__init__(parent)
        self.var = var
        self.ck = QCheckBox(var["rotulo"])
        self.ck.setToolTip(f"Variar: {var['rotulo']} (atual: {_txt(var['atual'], var['unidade'])})")
        self.sp_passo = self.cb_ordem = self.ck_serie = None
        self.opcao = QWidget()
        h = QHBoxLayout(self.opcao)
        h.setContentsMargins(0, 0, 0, 0)
        if var["tipo"] == "cota":
            h.addWidget(QLabel("Passo da cota"))
            self.sp_passo = QDoubleSpinBox()
            self.sp_passo.setRange(1.0, 10000.0)
            self.sp_passo.setDecimals(0)
            self.sp_passo.setSuffix(" mm")
            self.sp_passo.setValue(100.0 if float(var["atual"]) >= 400 else 50.0)
            self.sp_passo.setToolTip("De quanto em quanto a cota varia (ex.: 50 ou 100 mm)")
            self.sp_passo.valueChanged.connect(lambda _: self._mudou())
            h.addWidget(self.sp_passo, 1)
            self.serie = QLabel("")
        else:
            h.addWidget(QLabel("Ordem dos perfis"))
            self.cb_ordem = QComboBox()
            for k, t in F.ORDENS.items():
                self.cb_ordem.addItem(t, k)
            self.cb_ordem.setToolTip("Como os perfis da família são enfileirados para pegar os menores e os maiores")
            self.cb_ordem.currentIndexChanged.connect(lambda _: self._mudou())
            h.addWidget(self.cb_ordem, 1)
            self.ck_serie = self.serie = QCheckBox("Mesma série")
            self.ck_serie.setToolTip("Só os perfis da mesma altura nominal do atual (ex.: W 200 × …)")
            self.ck_serie.toggled.connect(lambda _: self._mudou())
        self.barra = BarraFaixa(menos, mais)
        self.barra.mudou.connect(lambda *_: self._mudou())
        self.lb = QLabel("")
        self.lb.setMinimumWidth(240)
        self.lb.setWordWrap(True)                         # lista longa de perfis: 2 linhas, nunca cortada
        self.ck.toggled.connect(lambda _: self._mudou())
        self.fixa = var["tipo"] == "perfil" and len(F.vizinhos(var["atual"], 1, 1)) <= 1
        if self.fixa:                                   # seção só do modelo (concreto, perfil próprio): sem vizinhos
            self.ck.setEnabled(False)
            self.ck.setToolTip(f"{var['rotulo']}: perfil sem família no catálogo (seção do modelo, ex.: concreto) "
                               "— não há perfis vizinhos para variar")
        self._mudou(emitir=False)

    def celulas(self) -> list[QWidget]:
        return [self.ck, self.opcao, self.serie, self.barra, self.lb]

    def valores(self) -> list:
        """Valores que vão rodar (o atual incluso); [atual] com a caixa desmarcada."""
        v = self.var
        if v["tipo"] == "cota":
            return F.alturas(v["atual"], self.sp_passo.value(), self.barra.menos, self.barra.mais)
        return F.vizinhos(v["atual"], self.barra.menos, self.barra.mais, self.cb_ordem.currentData(),
                          self.ck_serie.isChecked())

    def marcada(self) -> bool:
        return self.ck.isChecked()

    def texto(self) -> str:
        return F.texto_valores(self.valores(), self.var["unidade"])

    def _mudou(self, emitir: bool = True):
        on = self.ck.isChecked()
        for w in (self.opcao, self.serie, self.barra):
            w.setEnabled(on)
        atual = _txt(self.var['atual'], self.var['unidade'])
        fica = f"fica {atual} (sem perfis vizinhos)" if getattr(self, "fixa", False) else f"fica {atual}"
        self.lb.setText(self.texto() if on else fica)
        self.lb.setToolTip(", ".join(str(x) for x in self.valores()) if on else "")
        if emitir:
            self.mudou.emit()


def _txt(v, un) -> str:
    return F.texto_valores([v], un).rsplit(" (", 1)[0]
