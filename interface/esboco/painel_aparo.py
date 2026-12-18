"""Grupos do PropertyManager Aparar/Estender de perfil (Trim/Extend dos Weldments do SOLIDWORKS), dentro do painel das
ferramentas de soldagem (PainelFerramenta: título, ✓ ✗ e Recarregar): Tipo de canto (4 botões com ícone), Corpos a
aparar (lista; clique nos perfis na vista), Permitir extensão, Limite de corte (Face/plano ou Corpos + lista), Folga e
Prévia. A caixa de seleção ativa (onde o próximo clique na vista entra) fica com a borda azul, como a rosa do SW."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QGroupBox, QHBoxLayout, QListWidget,
                               QRadioButton, QToolButton, QVBoxLayout, QWidget)

from interface.esboco.paineis import _spin
from interface.esboco.popup_canto import icone_canto
from nucleo.aparar_perfil import TIPOS

ATIVA = "QListWidget { border: 2px solid #1e88e5; }"
DICAS = {"fim": "Aparar no limite (End Trim): cada corpo termina na face do limite (ou no plano) virada para ele",
         "esquadria": "Meia-esquadria (End Miter): um corpo e um perfil-limite cortados no plano bissetor",
         "topo1": "Topo 1 (End Butt 1): o perfil-limite passa e o corpo encosta na face dele",
         "topo2": "Topo 2 (End Butt 2): o corpo passa e o perfil-limite encosta na face dele"}


def icone_tipo(tipo: str, lado: int = 26) -> QIcon:
    """Ícone de cada tipo: os do Tratamento de canto e, para Aparar no limite, a barra (azul) parada numa chapa
    (cinza) com a linha de corte tracejada."""
    if tipo != "fim":
        return icone_canto(tipo, lado)
    px = QPixmap(lado, lado)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    s = lado / 26.0
    pol = lambda *xy: QPolygonF([QPointF(x * s, y * s) for x, y in zip(xy[::2], xy[1::2])])  # noqa: E731
    p.setPen(QPen(QColor("#37474f"), 1))
    p.setBrush(QColor("#b0bec5"))
    p.drawPolygon(pol(17, 2, 22, 2, 22, 24, 17, 24))
    p.setBrush(QColor("#64b5f6"))
    p.drawPolygon(pol(2, 10, 17, 10, 17, 16, 2, 16))
    q = QPen(QColor("#ef6c00"), 1.6, Qt.DashLine)
    p.setPen(q)
    p.drawLine(QPointF(17 * s, 6 * s), QPointF(17 * s, 20 * s))
    p.end()
    return QIcon(px)


class GruposAparo(QWidget):
    """Sinais: mudou (qualquer parâmetro: prévia e Recarregar), alvo_mudou(str) ("corpos" | "limite")."""
    mudou = Signal()
    alvo_mudou = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._carregando = True                             # montando: os sinais dos campos ainda não emitem
        self.alvo = "corpos"
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        g = QGroupBox("Tipo de canto")
        h = QHBoxLayout(g)
        h.setSpacing(2)
        self.grupo_tipo = QButtonGroup(self)
        self.bt_tipo = {}
        for k in TIPOS:
            b = QToolButton()
            b.setCheckable(True)
            b.setIcon(icone_tipo(k))
            b.setIconSize(QSize(26, 26))
            b.setToolTip(DICAS[k])
            b.setAutoRaise(True)
            self.grupo_tipo.addButton(b)
            self.bt_tipo[k] = b
            h.addWidget(b)
            b.toggled.connect(lambda chk, *_: chk and self._emitir())
        h.addStretch(1)
        self.bt_tipo["fim"].setChecked(True)
        v.addWidget(g)
        g = QGroupBox("Corpos a aparar")
        gv = QVBoxLayout(g)
        self.lista_corpos = self._lista("Clique nos perfis que vão ser aparados/estendidos (na linha ou no sólido); "
                                        "clicar de novo tira da lista")
        gv.addWidget(self.lista_corpos)
        self.ck_estender = QCheckBox("Permitir extensão")
        self.ck_estender.setChecked(True)
        self.ck_estender.setToolTip("Corpo que não chega ao limite é estendido até ele (desligado: só apara o que "
                                    "passa)")
        gv.addWidget(self.ck_estender)
        v.addWidget(g)
        g = QGroupBox("Limite de corte")
        gv = QVBoxLayout(g)
        h = QHBoxLayout()
        self.rb_plano, self.rb_corpos = QRadioButton("Face / plano"), QRadioButton("Corpos")
        self.rb_plano.setToolTip("Uma face de perfil (clique no sólido), um plano de referência ou a face de uma "
                                 "chapa/área")
        self.rb_corpos.setToolTip("Outros perfis: cada corpo termina na face do perfil mais perto")
        self.rb_corpos.setChecked(True)
        h.addWidget(self.rb_plano)
        h.addWidget(self.rb_corpos)
        h.addStretch(1)
        gv.addLayout(h)
        self.lista_limite = self._lista("Clique aqui e depois no limite na vista (face, plano, chapa ou perfis)")
        gv.addWidget(self.lista_limite)
        h = QHBoxLayout()
        self.sp_folga = _spin(0.0, 500.0, " mm", 1, 0.0)
        self.sp_folga.setToolTip("Folga de solda: o corte recua do limite")
        self.ck_folga = QCheckBox("Folga")
        self.ck_folga.setToolTip(self.sp_folga.toolTip())
        h.addWidget(self.ck_folga)
        h.addWidget(self.sp_folga, 1)
        gv.addLayout(h)
        v.addWidget(g)
        self.ck_previa = QCheckBox("Prévia")
        self.ck_previa.setChecked(True)
        self.ck_previa.setToolTip("Mostra os perfis já aparados/estendidos antes do ✓")
        v.addWidget(self.ck_previa)
        self.sp_folga.setEnabled(False)
        self.ck_folga.toggled.connect(self.sp_folga.setEnabled)
        for s in (self.ck_estender.toggled, self.ck_folga.toggled, self.sp_folga.valueChanged, self.ck_previa.toggled,
                  self.rb_plano.toggled):
            s.connect(lambda *_: self._emitir())
        self.rb_plano.toggled.connect(lambda *_: self.definir_alvo("limite"))
        self._carregando = False
        self.definir_alvo("corpos")

    def _lista(self, dica: str) -> QListWidget:
        w = QListWidget()
        w.setToolTip(dica)
        w.setSelectionMode(QAbstractItemView.NoSelection)
        w.setMaximumHeight(84)
        w.viewport().installEventFilter(self)
        return w

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        if ev.type() == QEvent.MouseButtonPress:            # clicar na caixa a torna ativa (o clique na vista vai p/ ela)
            self.definir_alvo("corpos" if obj is self.lista_corpos.viewport() else "limite")
        return super().eventFilter(obj, ev)

    def _emitir(self):
        if not self._carregando:
            self.mudou.emit()

    # ---- estado ------------------------------------------------------------------------------------------------------
    def definir_alvo(self, alvo: str):
        self.alvo = alvo
        self.lista_corpos.setStyleSheet(ATIVA if alvo == "corpos" else "")
        self.lista_limite.setStyleSheet(ATIVA if alvo == "limite" else "")
        self.alvo_mudou.emit(alvo)

    def tipo(self) -> str:
        return next((k for k, b in self.bt_tipo.items() if b.isChecked()), "fim")

    def modo(self) -> str:
        return "plano" if self.rb_plano.isChecked() else "corpos"

    def valores(self) -> dict:
        return {"tipo": self.tipo(), "modo": self.modo(), "estender": self.ck_estender.isChecked(),
                "folga": self.sp_folga.value() if self.ck_folga.isChecked() else 0.0,
                "previa": self.ck_previa.isChecked()}

    def carregar(self, a: dict | None = None):
        """Valores de uma feature (editar) ou os padrões (nova)."""
        self._carregando = True
        a = a or {}
        self.bt_tipo[a.get("tipo", "fim")].setChecked(True)
        (self.rb_plano if a.get("modo") == "plano" else self.rb_corpos).setChecked(True)
        self.ck_estender.setChecked(bool(a.get("estender", True)))
        f = float(a.get("folga", 0.0) or 0.0)
        self.ck_folga.setChecked(f > 0)
        self.sp_folga.setValue(f)
        self.ck_previa.setChecked(True)
        self._carregando = False
        self.definir_alvo("corpos")

    def mostrar_listas(self, corpos: list[str], limite: list[str]):
        for w, itens in ((self.lista_corpos, corpos), (self.lista_limite, limite)):
            w.clear()
            w.addItems(itens)
