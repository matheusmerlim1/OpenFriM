"""Painel de relações e diálogos de cota, deslocar e padrões do esboço."""
from __future__ import annotations
from interface.esboco.cores import PALETA_CLARA
import math
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QSpinBox,
    QToolButton, QVBoxLayout, QWidget)
from nucleo import esboco_rel as R
from interface.tema import ajuda as ajuda_tema


COR_ESTADO = {k: PALETA_CLARA[k] for k in ("sub", "def", "conf")}   # fundo escuro: esboco/cores.py


def _botoes(dlg, v):
    from interface.pt import botoes
    bb = botoes(QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel))
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)
    v.addWidget(bb)
    return bb


def _sp(minimo, maximo, valor, sufixo=" mm", dec=1):
    from interface.spin_unidades import SpinComprimento
    s = SpinComprimento() if sufixo.strip() == "mm" else QDoubleSpinBox()     # em mm: aceita "2m", "250cm"…
    s.setRange(minimo, maximo)
    s.setDecimals(dec)
    s.setSuffix(sufixo)
    s.setValue(valor)
    return s


class PainelRelacoes(QWidget):
    """Grupo do PropertyManager do esboço: estado de definição, botões das relações que cabem na seleção, cota
    inteligente da seleção e a lista das relações/cotas existentes (duplo clique numa cota muda o valor)."""
    relacao = Signal(str)          # tipo escolhido
    cotar = Signal()
    apagar = Signal()
    editar_cota = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(3)
        self.lb_estado = QLabel("—")
        self.lb_estado.setStyleSheet("font-weight: 600;")
        self.lb_estado.setWordWrap(True)
        v.addWidget(self.lb_estado)
        self.lb_sel = QLabel("Seleção: —")
        self.lb_sel.setWordWrap(True)
        ajuda_tema(self.lb_sel, "font-size: 8pt;")
        v.addWidget(self.lb_sel)
        self.grade = QGridLayout()
        self.grade.setSpacing(2)
        self.bt_rel = {}
        for k, (tipo, nome) in enumerate(R.RELACOES.items()):
            b = QToolButton(self)                   # sem pai sobrevivia à janela (preso pela própria conexão; r44)
            b.setText(f"{R.GLIFO.get(tipo, '')}  {nome}")
            b.setToolTip(f"Adicionar relação: {nome}")
            b.setToolButtonStyle(Qt.ToolButtonTextOnly)
            b.setSizePolicy(b.sizePolicy().horizontalPolicy(), b.sizePolicy().verticalPolicy())
            b.clicked.connect(lambda *_, t=tipo: self.relacao.emit(t))
            b.hide()
            self.bt_rel[tipo] = b
        v.addLayout(self.grade)
        h = QHBoxLayout()
        self.bt_cota = QPushButton("Cota inteligente…")
        self.bt_cota.setToolTip("Cota da seleção: comprimento/raio de 1 entidade, distância ou ângulo entre 2 (D)")
        self.bt_cota.clicked.connect(lambda *_: self.cotar.emit())
        h.addWidget(self.bt_cota, 1)
        v.addLayout(h)
        self.lista = QListWidget()
        self.lista.setMinimumHeight(60)
        self.lista.setToolTip("Relações (glifo) e cotas de comando. Duplo clique numa cota muda o valor.")
        self.lista.itemDoubleClicked.connect(self._duplo)
        v.addWidget(self.lista, 1)
        self.bt_apagar = QPushButton("Apagar relação/cota")
        self.bt_apagar.clicked.connect(lambda *_: self.apagar.emit())
        v.addWidget(self.bt_apagar)

    def _duplo(self, it):
        tipo, k = it.data(Qt.UserRole)
        if tipo == "cota":
            self.editar_cota.emit(k)

    def mostrar_possiveis(self, tipos: list[str], refs: list[str]):
        for b in self.bt_rel.values():
            self.grade.removeWidget(b)
            b.hide()
        for i, t in enumerate(tipos):
            b = self.bt_rel[t]
            self.grade.addWidget(b, i // 2, i % 2)
            b.show()
        self.lb_sel.setText("Seleção: " + (", ".join(refs) if refs else "— (clique em linhas, pontos, arcos; "
                                           "as relações que cabem aparecem aqui)"))
        self.bt_cota.setEnabled(1 <= len(refs) <= 2)

    def mostrar_estado(self, st: dict | None):
        if st is None:
            self.lb_estado.setText("Estado: —")
            return
        cor = COR_ESTADO["conf"] if st["conflitos"] else (COR_ESTADO["def"] if st["gl"] == 0 else COR_ESTADO["sub"])
        self.lb_estado.setText(st["texto"])
        self.lb_estado.setStyleSheet(f"font-weight: 600; color: {cor if cor != '#111111' else '#e0e0e0'};")

    def carregar(self, e: dict):
        self.lista.clear()
        for k, r in enumerate(e.get("relacoes", [])):
            it = QListWidgetItem(f"{R.GLIFO.get(r['tipo'], '?')}  {R.descricao(r)}")
            it.setData(Qt.UserRole, ("rel", k))
            self.lista.addItem(it)
        for k, c in enumerate(e.get("cotas", [])):
            it = QListWidgetItem(f"⟷  {R.descricao_cota(c)}")
            it.setData(Qt.UserRole, ("cota", k))
            self.lista.addItem(it)

    def escolhido(self):
        it = self.lista.currentItem()
        return None if it is None else it.data(Qt.UserRole)


class DialogoCotaSel(QDialog):
    """Cota inteligente da seleção (1 ou 2 entidades): o tipo vem de esboco_rel.cotas_possiveis."""

    def __init__(self, pai, m, refs: list[str], base):
        super().__init__(pai)
        self.m, self.refs, self.base = m, refs, base
        self.setWindowTitle("Cota inteligente — " + ", ".join(refs))
        v = QVBoxLayout(self)
        f = QFormLayout()
        self.cb = QComboBox()
        for t in R.cotas_possiveis(m, refs):
            self.cb.addItem(R.COTAS[t], t)
        self.sp = _sp(-1e7, 1e7, 0.0)
        f.addRow("Cota", self.cb)
        f.addRow("Valor", self.sp)
        v.addLayout(f)
        self.cb.currentIndexChanged.connect(lambda _: self._atual())
        self._atual()
        _botoes(self, v)
        self.sp.setFocus()
        self.sp.selectAll()

    def _atual(self):
        t = self.tipo()
        if t is None:
            return
        self.sp.setSuffix("°" if t in ("angulo", "angulo_eixo") else " mm")
        self.sp.setDecimals(2 if t in ("angulo", "angulo_eixo") else 1)
        try:
            self.sp.setValue(R.valor_atual(self.m, t, self.refs, self.base))
        except Exception:
            pass

    def tipo(self):
        return self.cb.currentData()

    def valor(self) -> float:
        return self.sp.value()


class DialogoDeslocar(QDialog):
    def __init__(self, pai, n: int):
        super().__init__(pai)
        self.setWindowTitle(f"Deslocar entidades ({n})")
        v = QVBoxLayout(self)
        f = QFormLayout()
        self.sp = _sp(0.1, 1e7, 100.0)
        self.ck_inv = QCheckBox("Inverter o lado")
        self.ck_bi = QCheckBox("Bidirecional (para os dois lados)")
        self.ck_cons = QCheckBox("Original vira construção")
        f.addRow("Distância", self.sp)
        for w in (self.ck_inv, self.ck_bi, self.ck_cons):
            f.addRow(w)
        v.addLayout(f)
        dica = QLabel("Linhas encadeadas: os cantos do contorno deslocado ficam unidos; arcos mudam de raio.")
        dica.setWordWrap(True)
        ajuda_tema(dica, "font-size: 8pt;")
        v.addWidget(dica)
        _botoes(self, v)

    def valores(self) -> dict:
        return {"distancia": self.sp.value(), "inverter": self.ck_inv.isChecked(),
                "bidirecional": self.ck_bi.isChecked(), "construcao_original": self.ck_cons.isChecked()}


class DialogoPadraoLinear(QDialog):
    def __init__(self, pai, n: int):
        super().__init__(pai)
        self.setWindowTitle(f"Padrão linear de esboço ({n} entidade(s))")
        v = QVBoxLayout(self)
        g1 = QGroupBox("Direção 1")
        f1 = QFormLayout(g1)
        self.sp_ang1 = _sp(-360, 360, 0.0, "°", 2)
        self.sp_passo1 = _sp(0.1, 1e7, 1000.0)
        self.sp_n1 = QSpinBox()
        self.sp_n1.setRange(1, 999)
        self.sp_n1.setValue(3)
        f1.addRow("Ângulo (do eixo u)", self.sp_ang1)
        f1.addRow("Espaçamento", self.sp_passo1)
        f1.addRow("Instâncias", self.sp_n1)
        v.addWidget(g1)
        self.g2 = QGroupBox("Direção 2")
        self.g2.setCheckable(True)
        self.g2.setChecked(False)
        f2 = QFormLayout(self.g2)
        self.sp_ang2 = _sp(-360, 360, 90.0, "°", 2)
        self.sp_passo2 = _sp(0.1, 1e7, 1000.0)
        self.sp_n2 = QSpinBox()
        self.sp_n2.setRange(1, 999)
        self.sp_n2.setValue(2)
        f2.addRow("Ângulo (do eixo u)", self.sp_ang2)
        f2.addRow("Espaçamento", self.sp_passo2)
        f2.addRow("Instâncias", self.sp_n2)
        v.addWidget(self.g2)
        _botoes(self, v)

    def valores(self) -> dict:
        a1 = math.radians(self.sp_ang1.value())
        out = {"direcao": (math.cos(a1), math.sin(a1)), "passo": self.sp_passo1.value(), "n": self.sp_n1.value()}
        if self.g2.isChecked():
            a2 = math.radians(self.sp_ang2.value())
            out.update(direcao2=(math.cos(a2), math.sin(a2)), passo2=self.sp_passo2.value(), n2=self.sp_n2.value())
        return out


class DialogoPadraoCircular(QDialog):
    def __init__(self, pai, n: int, centro=(0.0, 0.0)):
        super().__init__(pai)
        self.setWindowTitle(f"Padrão circular de esboço ({n} entidade(s))")
        v = QVBoxLayout(self)
        f = QFormLayout()
        self.sp_u, self.sp_v = _sp(-1e7, 1e7, float(centro[0])), _sp(-1e7, 1e7, float(centro[1]))
        self.sp_n = QSpinBox()
        self.sp_n.setRange(2, 999)
        self.sp_n.setValue(4)
        self.sp_ang = _sp(0.1, 360, 360.0, "°", 2)
        f.addRow("Centro u", self.sp_u)
        f.addRow("Centro v", self.sp_v)
        f.addRow("Instâncias", self.sp_n)
        f.addRow("Ângulo total", self.sp_ang)
        v.addLayout(f)
        dica = QLabel("Centro: o ponto selecionado (se houver) ou a origem do plano. 360° = volta inteira.")
        dica.setWordWrap(True)
        ajuda_tema(dica, "font-size: 8pt;")
        v.addWidget(dica)
        _botoes(self, v)

    def valores(self) -> dict:
        return {"centro_uv": (self.sp_u.value(), self.sp_v.value()), "n": self.sp_n.value(),
                "angulo_total": self.sp_ang.value()}


def botoes_relacao(layout, emitir) -> dict:
    """Botões "Adicionar relações" do SW (glifo + nome, alinhados à esquerda), todos escondidos; mostra-se os que
    cabem na seleção."""
    from PySide6.QtWidgets import QSizePolicy
    out = {}
    for tipo, nome in R.RELACOES.items():
        b = QPushButton(f"{R.GLIFO.get(tipo, ''):>2}    {nome}")
        b.setToolTip(f"Adicionar relação: {nome}")
        b.setFlat(True)
        b.setCursor(Qt.PointingHandCursor)
        b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        b.setStyleSheet("QPushButton { text-align: left; padding: 3px 6px; border: none; }"
                        "QPushButton:hover { background: rgba(77,166,255,0.25); }")
        b.clicked.connect(lambda *_, t=tipo: emitir(t))
        b.hide()
        layout.addWidget(b)
        out[tipo] = b
    return out
