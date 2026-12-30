"""Popup do Tratamento de canto (como o do SOLIDWORKS ao clicar na bolinha do canto de um Membro estrutural): lista
das barras com a ordem de corte (Trim Order), 3 botões de acabamento (meia-esquadria, topo 1, topo 2), unir os corpos
da meia-esquadria, folga de solda específica do canto, ligação rotulada na análise e ✓ / ✗. Fica sobre a vista 3D,
junto da bolinha clicada."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QSpinBox, QToolButton, QVBoxLayout)

from nucleo import cantos as K


def icone_canto(tipo: str, lado: int = 26) -> QIcon:
    """Ícone de canto em L visto de cima, com o corte de cada tipo em laranja (30/dez: os três eram quase iguais).
    Meia-esquadria: as duas peças iguais (cinza) e o corte a 45° com o arco do ângulo. Topo 1: a horizontal (azul
    escuro) passa por cima até o fim e a vertical (cinza) para embaixo dela. Topo 2: a vertical (azul escuro) passa e
    a horizontal (cinza) encosta na face dela."""
    px = QPixmap(lado, lado)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    s = lado / 26.0
    P = lambda *xy: QPolygonF([QPointF(x * s, y * s) for x, y in zip(xy[::2], xy[1::2])])  # noqa: E731
    passa, para, cinza = QColor("#1565c0"), QColor("#b0bec5"), QColor("#cfd8dc")
    laranja = QColor("#ef6c00")
    if tipo == "esquadria":          # duas peças cortadas a 45°
        pecas = ((P(1, 2, 24, 2, 16, 10, 1, 10), cinza), (P(24, 2, 24, 25, 16, 25, 16, 10), cinza))
        corte = ((16, 10), (24, 2))
    elif tipo == "topo1":            # a horizontal passa até o fim; a vertical apoia embaixo dela
        pecas = ((P(16, 10, 24, 10, 24, 25, 16, 25), para), (P(1, 2, 24, 2, 24, 10, 1, 10), passa))
        corte = ((16, 10), (24, 10))
    else:                            # topo2: a vertical passa; a horizontal para na face dela
        pecas = ((P(1, 2, 16, 2, 16, 10, 1, 10), para), (P(16, 2, 24, 2, 24, 25, 16, 25), passa))
        corte = ((16, 2), (16, 10))
    p.setPen(QPen(QColor("#37474f"), 1))
    for pol, cor in pecas:
        p.setBrush(cor)
        p.drawPolygon(pol)
    q = QPen(laranja, 2.6 * s)
    q.setCapStyle(Qt.RoundCap)
    p.setPen(q)
    (x0, y0), (x1, y1) = corte
    p.drawLine(QPointF(x0 * s, y0 * s), QPointF(x1 * s, y1 * s))
    if tipo == "esquadria":          # o ângulo do corte no canto vazio
        f = p.font()
        f.setPixelSize(max(6, int(9 * s)))
        f.setBold(True)
        p.setFont(f)
        p.setPen(laranja)
        p.drawText(QRectF(0, 12 * s, 15 * s, 12 * s), Qt.AlignCenter, "45°")
    p.end()
    return QIcon(px)


class PopupCanto(QFrame):
    """Popup pequeno sobre a vista. Sinais: mudou (prévia), ok (✓ grava o canto), cancelar (✗)."""
    mudou = Signal()
    ok = Signal()
    cancelar = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("popup_canto")
        self.setStyleSheet("#popup_canto { background: #f7f9fb; border: 1px solid #7d8b99; border-radius: 4px; }"
                           "QToolButton { padding: 2px; } QToolButton:checked { background: #bbdefb; "
                           "border: 1px solid #1e88e5; border-radius: 3px; }")
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 4, 6, 6)
        v.setSpacing(3)
        h = QHBoxLayout()
        self.lb_titulo = QLabel("<b>Tratamento de canto</b>")
        h.addWidget(self.lb_titulo, 1)
        self.bt_ok, self.bt_x = QToolButton(), QToolButton()
        for b, t, dica, sinal in ((self.bt_ok, "✓", "Aplicar neste canto (Enter)", self.ok),
                                  (self.bt_x, "✗", "Cancelar (Esc)", self.cancelar)):
            b.setText(t)
            b.setToolTip(dica)
            b.setAutoRaise(True)
            b.clicked.connect(lambda *_, s=sinal: s.emit())
            h.addWidget(b)
        v.addLayout(h)
        self.lista = QListWidget()
        self.lista.setToolTip("Barras que se encontram neste canto e a ordem de corte de cada uma (1 = passa / "
                              "continua)")
        v.addWidget(self.lista)
        g = QGridLayout()
        g.setHorizontalSpacing(4)
        g.addWidget(QLabel("Ordem de corte"), 0, 0)
        self.sp_ordem = QSpinBox()
        self.sp_ordem.setToolTip("Ordem de corte (Trim Order) da barra marcada na lista")
        g.addWidget(self.sp_ordem, 0, 1)
        v.addLayout(g)
        h = QHBoxLayout()
        h.setSpacing(2)
        self.grupo = QButtonGroup(self)
        self.grupo.setExclusive(False)                     # clicar no marcado desmarca (canto sem tratamento)
        self.bt_tipo = {}
        for k, dica in K.BOTOES_SW.items():
            b = QToolButton()
            b.setCheckable(True)
            b.setIcon(icone_canto(k))
            b.setIconSize(QSize(26, 26))
            b.setToolTip(dica)
            b.clicked.connect(lambda chk, kk=k: self._tipo_clicado(kk, chk))
            self.grupo.addButton(b)
            self.bt_tipo[k] = b
            h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        self.ck_juntar = QCheckBox("Unir corpos da meia-esquadria")
        self.ck_juntar.setToolTip("Merge miter trimmed bodies do SOLIDWORKS: as duas peças viram um corpo só")
        v.addWidget(self.ck_juntar)
        h = QHBoxLayout()
        self.ck_folga = QCheckBox("Folga de solda do canto")
        self.ck_folga.setToolTip("Folga específica deste canto (para a solda)")
        h.addWidget(self.ck_folga)
        self.sp_folga = QDoubleSpinBox()
        self.sp_folga.setRange(0.0, 1000.0)
        self.sp_folga.setDecimals(1)
        self.sp_folga.setSuffix(" mm")
        h.addWidget(self.sp_folga)
        v.addLayout(h)
        self.ck_rotulada = QCheckBox("Ligação rotulada na análise")
        self.ck_rotulada.setToolTip("Libera M2 e M3 das barras que chegam, menos a de ordem 1 (como o SAP2000)")
        v.addWidget(self.ck_rotulada)
        self.ck_folga.toggled.connect(self.sp_folga.setEnabled)
        for s in (self.ck_juntar.toggled, self.ck_folga.toggled, self.sp_folga.valueChanged, self.ck_rotulada.toggled):
            s.connect(lambda *_: self._emitir())
        self.lista.currentRowChanged.connect(self._linha_mudou)
        self.sp_ordem.valueChanged.connect(self._ordem_mudou)
        self._ordem, self._nomes, self._carregando = [], {}, False
        self.no = None
        self.hide()

    # ---- estado ---------------------------------------------------------------------------------------------------
    def carregar(self, c: dict, nomes: dict):
        """c = canto (cantos.padrao/do_no); nomes = {barra: texto}."""
        self._carregando = True
        self.no = c["no"]
        self._ordem, self._nomes = list(c["ordem"]), dict(nomes)
        self.lb_titulo.setText(f"<b>Tratamento de canto</b> — nó {nomes.get('_no', c['no'])}")
        for k, b in self.bt_tipo.items():
            b.setChecked(k == c["tratamento"])
        self.ck_juntar.setChecked(bool(c.get("juntar")))
        f = float(c.get("folga", 0.0))
        self.ck_folga.setChecked(f > 0)
        self.sp_folga.setEnabled(f > 0)
        self.sp_folga.setValue(f)
        self.ck_rotulada.setChecked(c.get("ligacao") == "rotulada")
        self.sp_ordem.setRange(1, max(1, len(self._ordem)))
        self._encher_lista(0)
        self._carregando = False
        self._habilitar()

    def tratamento(self) -> str:
        return next((k for k, b in self.bt_tipo.items() if b.isChecked()), "nenhum")

    def valores(self) -> dict:
        t = self.tratamento()
        return {"tratamento": t, "folga": float(self.sp_folga.value()) if self.ck_folga.isChecked() else 0.0,
                "ligacao": "rotulada" if self.ck_rotulada.isChecked() else "rigida", "ordem": list(self._ordem),
                "juntar": t == "esquadria" and self.ck_juntar.isChecked()}

    def escolher(self, tipo: str):
        """Marca o acabamento (como clicar no botão; "nenhum" desmarca todos)."""
        for k, b in self.bt_tipo.items():
            b.setChecked(k == tipo)
        self._habilitar()
        self._emitir()

    # ---- interno --------------------------------------------------------------------------------------------------
    def _encher_lista(self, linha: int):
        self.lista.blockSignals(True)
        self.lista.clear()
        for k, f in enumerate(self._ordem):
            QListWidgetItem(f"{self._nomes.get(f, f'Barra {f}')} — ordem {k + 1}", self.lista)
        self.lista.setCurrentRow(linha)
        self.lista.blockSignals(False)
        n = max(1, len(self._ordem))
        self.lista.setFixedHeight(self.lista.sizeHintForRow(0) * min(n, 4) + 2 * self.lista.frameWidth() + 2)
        self.sp_ordem.blockSignals(True)
        self.sp_ordem.setValue(linha + 1)
        self.sp_ordem.blockSignals(False)

    def _linha_mudou(self, linha: int):
        self.sp_ordem.blockSignals(True)
        self.sp_ordem.setValue(max(0, linha) + 1)
        self.sp_ordem.blockSignals(False)

    def _ordem_mudou(self, nova: int):
        """A barra marcada vai para a posição `nova` da ordem de corte."""
        k = self.lista.currentRow()
        if self._carregando or k < 0 or k >= len(self._ordem):
            return
        f = self._ordem.pop(k)
        self._ordem.insert(nova - 1, f)
        self._encher_lista(nova - 1)
        self._emitir()

    def _tipo_clicado(self, tipo: str, marcado: bool):
        for k, b in self.bt_tipo.items():
            if k != tipo:
                b.setChecked(False)
        self.bt_tipo[tipo].setChecked(marcado)
        self._habilitar()
        self._emitir()

    def _habilitar(self):
        self.ck_juntar.setEnabled(self.tratamento() == "esquadria")

    def _emitir(self):
        if not self._carregando:
            self.mudou.emit()

    def mostrar_em(self, x: float, y: float):
        """Abre com o canto superior esquerdo perto de (x, y) — pixels Qt do widget pai — sem sair dele."""
        self.resize(self.sizeHint())
        self.layout().activate()                           # dispõe os filhos já (texto inteiro, sem cortar)
        pai = self.parentWidget()
        w, h = self.width(), self.height()
        px = int(min(max(4, x + 16), max(4, pai.width() - w - 4)))
        py = int(min(max(4, y + 16), max(4, pai.height() - h - 4)))
        self.move(px, py)
        self.show()
        self.raise_()
