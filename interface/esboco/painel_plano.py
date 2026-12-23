"""PropertyManager "Plano" como o do SOLIDWORKS: mensagem (verde = totalmente definido), 1ª/2ª/3ª referência (campo
colorido + relações: coincidente, paralelo, perpendicular, distância, ângulo, plano médio), opções e nome. A prévia
do plano novo vai na vista (interface/esboco/plano_pm.py)."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QSizePolicy, QSpinBox,
                               QToolButton, QVBoxLayout, QWidget)

from interface.esboco.paineis import _cabecalho, botao_recarregar, _spin
from nucleo.esboco_modelo.plano_ref import NOMES_REL, RELACOES

CORES = ("#4da6ff", "#ff7fbf", "#9b30ff")          # 1ª azul, 2ª rosa, 3ª roxa — as cores das referências no SW
TITULOS = ("Primeira referência", "Segunda referência", "Terceira referência")
OK_ESTILO = "background: #7dff7d; color: #1b1b1b; padding: 4px;"
FALTA_ESTILO = "background: #ffff8d; color: #212121; padding: 4px;"


class CampoReferencia(QGroupBox):
    """Uma referência: o campo (clique = é ele que recebe a próxima seleção) e as relações aceitas pelo tipo."""
    ativar = Signal()
    mudou = Signal()
    limpar = Signal()

    def __init__(self, k: int, parent=None):
        super().__init__(TITULOS[k], parent)
        self.k, self.ref = k, None
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 4, 6, 4)
        v.setSpacing(3)
        h = QHBoxLayout()
        self.campo = QLineEdit()
        self.campo.setReadOnly(True)
        self.campo.setPlaceholderText("clique num plano, nó/ponto ou linha")
        self.campo.mousePressEvent = lambda ev: self.ativar.emit()
        h.addWidget(self.campo, 1)
        self.bt_limpar = QToolButton()
        self.bt_limpar.setText("✕")
        self.bt_limpar.setToolTip("Tirar esta referência")
        self.bt_limpar.clicked.connect(lambda *_: self.limpar.emit())
        h.addWidget(self.bt_limpar)
        v.addLayout(h)
        self.grupo = QButtonGroup(self)
        self.grupo.setExclusive(True)
        self.bt_rel: dict[str, QToolButton] = {}
        for rel in ("coincidente", "paralelo", "perpendicular", "distancia", "angulo", "medio"):
            b = QToolButton()
            b.setText(NOMES_REL[rel])
            b.setCheckable(True)
            b.setToolButtonStyle(Qt.ToolButtonTextOnly)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.setStyleSheet("QToolButton { text-align: left; padding: 3px 6px; }")
            self.grupo.addButton(b)
            self.bt_rel[rel] = b
            b.toggled.connect(lambda on, *_: on and self._rel_mudou())
            v.addWidget(b)
        hv = QHBoxLayout()
        self.sp_valor = _spin(-1e7, 1e7, " mm", 2, 1000.0)
        self.sp_valor.valueChanged.connect(lambda _: self.mudou.emit())
        hv.addWidget(self.sp_valor, 1)
        self.ck_inverter = QCheckBox("Inverter")
        self.ck_inverter.setToolTip("Distância para o outro lado / ângulo no outro sentido")
        self.ck_inverter.toggled.connect(lambda _: self.mudou.emit())
        hv.addWidget(self.ck_inverter)
        v.addLayout(hv)
        hn = QHBoxLayout()
        self.lb_n = QLabel("Nº de planos")
        hn.addWidget(self.lb_n)
        self.sp_n = QSpinBox()
        self.sp_n.setRange(1, 50)
        self.sp_n.valueChanged.connect(lambda _: self.mudou.emit())
        hn.addWidget(self.sp_n, 1)
        v.addLayout(hn)
        self.definir(None)
        self.marcar_ativo(False)

    def rel(self) -> str | None:
        return next((r for r, b in self.bt_rel.items() if b.isChecked()), None)

    def _rel_mudou(self):
        rel = self.rel()
        dist, ang = rel == "distancia", rel == "angulo"
        self.sp_valor.blockSignals(True)
        if ang and self.sp_valor.suffix() != "°":
            self.sp_valor.setSuffix("°")
            self.sp_valor.setValue(45.0)
        elif dist and self.sp_valor.suffix() != " mm":
            self.sp_valor.setSuffix(" mm")
            self.sp_valor.setValue(1000.0)
        self.sp_valor.blockSignals(False)
        for w in (self.sp_valor, self.ck_inverter):
            w.setVisible(dist or ang)
        self.lb_n.setVisible(dist)
        self.sp_n.setVisible(dist)
        self.mudou.emit()

    def definir(self, ref: dict | None, texto: str = "", rel: str | None = None):
        """Põe a referência no campo e mostra só as relações que o tipo aceita (a padrão marcada)."""
        self.ref = ref
        self.campo.setText(texto)
        aceitas = RELACOES.get(ref["tipo"], ()) if ref else ()
        for r, b in self.bt_rel.items():
            b.setVisible(r in aceitas and len(aceitas) > 1)
        alvo = rel if rel in aceitas else (aceitas[0] if aceitas else None)
        for r, b in self.bt_rel.items():
            b.blockSignals(True)
            b.setChecked(r == alvo)
            b.blockSignals(False)
        self.bt_limpar.setEnabled(ref is not None)
        self._rel_mudou()

    def marcar_ativo(self, sim: bool):
        cor = CORES[self.k]
        borda = f"2px solid {cor}" if sim else "1px solid #888"
        self.campo.setStyleSheet(f"QLineEdit {{ border: {borda}; border-left: 8px solid {cor}; padding: 2px; "
                                 f"{'background: rgba(77,166,255,0.15);' if sim else ''} }}")

    def item(self) -> dict | None:
        if self.ref is None:
            return None
        return {"ref": self.ref, "rel": self.rel(), "valor": self.sp_valor.value(),
                "inverter": self.ck_inverter.isChecked(), "n": self.sp_n.value()}


class PainelPlano(QWidget):
    ok = Signal()
    cancelar = Signal()
    recarregar = Signal()            # Recarregar (Ctrl+B): aplica sem fechar
    mudou = Signal()
    campo_ativo = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        h, self.lb_titulo = _cabecalho("Plano", self.ok, self.cancelar)
        self.bt_recarregar = botao_recarregar(h, self.recarregar)
        v.addLayout(h)
        g = QGroupBox("Mensagem")
        gv = QVBoxLayout(g)
        self.lb_msg = QLabel()
        self.lb_msg.setWordWrap(True)
        gv.addWidget(self.lb_msg)
        v.addWidget(g)
        self.refs = [CampoReferencia(k) for k in range(3)]
        for c in self.refs:
            c.ativar.connect(lambda c=c: self.ativar(c.k))
            c.mudou.connect(self.mudou.emit)
            c.limpar.connect(lambda c=c: (c.definir(None), self.ativar(c.k), self.mudou.emit()))
            v.addWidget(c)
        g = QGroupBox("Opções")
        go = QVBoxLayout(g)
        self.ck_normal = QCheckBox("Inverter normal")
        self.ck_normal.toggled.connect(lambda _: self.mudou.emit())
        go.addWidget(self.ck_normal)
        hn = QHBoxLayout()
        hn.addWidget(QLabel("Nome"))
        self.e_nome = QLineEdit()
        self.e_nome.setPlaceholderText("Plano 1, Plano 2… (automático)")
        hn.addWidget(self.e_nome, 1)
        go.addLayout(hn)
        v.addWidget(g)
        v.addStretch(1)
        self.ativo = 0
        self.ativar(0)
        self.mensagem("Selecione as referências (plano, nó/ponto ou linha) na vista ou na árvore.", False)

    def ativar(self, k: int):
        self.ativo = k
        for c in self.refs:
            c.marcar_ativo(c.k == k)
        self.campo_ativo.emit(k)

    def mensagem(self, txt: str, definido: bool):
        self.lb_msg.setText(txt)
        self.lb_msg.setStyleSheet(OK_ESTILO if definido else FALTA_ESTILO)

    def receber(self, ref: dict, texto: str):
        """Referência clicada (vista/árvore) vai para o campo ativo; o seguinte vazio fica ativo."""
        c = self.refs[self.ativo]
        c.definir(ref, texto)
        prox = next((x.k for x in self.refs if x.ref is None and x.k > c.k), None)
        if prox is not None:
            self.ativar(prox)
        self.mudou.emit()

    def itens(self) -> list[dict]:
        return [x for x in (c.item() for c in self.refs) if x]

    def zerar(self):
        for c in self.refs:
            c.definir(None)
        self.ck_normal.setChecked(False)
        self.e_nome.clear()
        self.ativar(0)
