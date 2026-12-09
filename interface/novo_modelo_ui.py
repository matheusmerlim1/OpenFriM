"""Diálogo do "Novo" (como o New Model do SAP2000): em branco ou modelo pronto (viga, treliça, pórtico, prédio,
galpão) com dimensões, perfis, apoios e carga — prévia ao vivo do modelo que vai ser gerado."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QCompleter, QDialog, QDialogButtonBox, QDoubleSpinBox,
                               QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QSpinBox, QVBoxLayout,
                               QWidget)

from nucleo import modelos_prontos as MP
from nucleo.modelador import catalogo


class Previa(QWidget):
    """Desenho do modelo em perspectiva isométrica simples (barras em azul, apoios em vermelho)."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(340, 260)
        self.m = None
        self.texto = ""

    def mostrar(self, m, texto=""):
        self.m, self.texto = m, texto
        self.update()

    @staticmethod
    def _proj(p):
        x, y, z = p
        return np.array([x - 0.55 * y, -z + 0.3 * y])          # oblíqua: Y entra na tela

    def paintEvent(self, ev):
        g = QPainter(self)
        g.setRenderHint(QPainter.Antialiasing)
        g.fillRect(self.rect(), QColor("white"))
        g.setPen(QColor("#555"))
        if self.m is None or not self.m.barras:
            g.drawText(self.rect(), Qt.AlignCenter, self.texto or "Modelo em branco")
            return
        seg = [(self._proj(a), self._proj(b)) for a, b in MP.linhas_previa(self.m)]
        pts = np.array([p for s in seg for p in s])
        lo, hi = pts.min(0), pts.max(0)
        esc = min((self.width() - 40) / max(hi[0] - lo[0], 1), (self.height() - 50) / max(hi[1] - lo[1], 1))
        off = np.array([(self.width() - esc * (hi[0] - lo[0])) / 2, (self.height() - 20 - esc * (hi[1] - lo[1])) / 2])

        def q(p):
            v = (p - lo) * esc + off
            return QPointF(float(v[0]), float(v[1]))

        g.setPen(QPen(QColor("#1f5fa8"), 2))
        for a, b in seg:
            g.drawLine(q(a), q(b))
        g.setPen(QPen(QColor("#c62828"), 1))
        g.setBrush(QColor("#c62828"))
        for j, r in self.m.restricoes.items():
            if r[2]:                                          # apoio vertical (os travamentos fora do plano não)
                c = q(self._proj(self.m.juntas[j]))
                g.drawPolygon([c, c + QPointF(-6, 10), c + QPointF(6, 10)])
        g.setPen(QColor("#333"))
        g.drawText(8, self.height() - 6, self.texto)


class DialogoNovo(QDialog):
    def __init__(self, pai=None, escolha: str = "branco"):
        super().__init__(pai)
        self.setWindowTitle("Novo modelo")
        self.resize(820, 520)
        v = QVBoxLayout(self)
        h = QHBoxLayout()
        self.lista = QListWidget()
        self.lista.setFixedWidth(220)
        for x in MP.MODELOS:
            self.lista.addItem(x.nome)
        h.addWidget(self.lista)
        meio = QVBoxLayout()
        self.lb_desc = QLabel()
        self.lb_desc.setWordWrap(True)
        meio.addWidget(self.lb_desc)
        self.form_w = QWidget()
        self.form = QFormLayout(self.form_w)
        meio.addWidget(self.form_w)
        meio.addStretch(1)
        h.addLayout(meio, 1)
        self.previa = Previa()
        h.addWidget(self.previa, 1)
        v.addLayout(h, 1)
        self.lb_erro = QLabel("")
        self.lb_erro.setStyleSheet("color: #c62828;")
        v.addWidget(self.lb_erro)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bt_ok = bb.button(QDialogButtonBox.Ok)
        self.bt_ok.setText("Criar")
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.campos = {}
        self._perfis = sorted(catalogo())
        self._por_nome = {k.upper(): k for k in self._perfis}
        self.lista.currentRowChanged.connect(self._escolheu)
        self.lista.setCurrentRow([x.chave for x in MP.MODELOS].index(escolha))
        self.lista.itemDoubleClicked.connect(lambda _: self._ok())

    def modelo(self) -> MP.Modelo:
        return MP.MODELOS[self.lista.currentRow()]

    def _escolheu(self, _row=None):
        mod = self.modelo()
        self.lb_desc.setText(f"<b>{mod.nome}</b><br>{mod.descricao}")
        while self.form.rowCount():
            self.form.removeRow(0)
        self.campos = {}
        for p in mod.params:
            if p.tipo == "int":
                w = QSpinBox()
                w.setRange(int(p.minimo), int(p.maximo))
                w.setValue(int(p.padrao))
                w.valueChanged.connect(self._atualizar)
            elif p.tipo == "float":
                w = QDoubleSpinBox()
                w.setRange(p.minimo, p.maximo)
                w.setDecimals(2)
                w.setValue(float(p.padrao))
                if p.unidade:
                    w.setSuffix(" " + p.unidade)
                w.valueChanged.connect(self._atualizar)
            elif p.tipo == "escolha":
                w = QComboBox()
                w.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
                w.setMinimumContentsLength(22)
                w.addItems(p.opcoes)
                w.setCurrentText(str(p.padrao))
                w.currentTextChanged.connect(self._atualizar)
            elif p.tipo == "bool":
                w = QCheckBox()
                w.setChecked(bool(p.padrao))
                w.toggled.connect(self._atualizar)
            else:                                             # perfil: digita com sugestões do catálogo
                w = QLineEdit(str(p.padrao))
                c = QCompleter(self._perfis, w)
                c.setCaseSensitivity(Qt.CaseInsensitive)
                c.setFilterMode(Qt.MatchContains)
                w.setCompleter(c)
                w.textChanged.connect(self._atualizar)
            self.campos[p.chave] = w
            self.form.addRow(p.rotulo + ":", w)
        self._atualizar()

    def valores(self) -> dict:
        out = {}
        for p in self.modelo().params:
            w = self.campos[p.chave]
            out[p.chave] = (w.value() if isinstance(w, (QSpinBox, QDoubleSpinBox)) else
                            w.currentText() if isinstance(w, QComboBox) else
                            w.isChecked() if isinstance(w, QCheckBox) else self._perfil(w.text()))
        return out

    def _perfil(self, t: str) -> str:
        """Nome do catálogo sem depender de maiúsculas (w250x32.7 → W250X32.7; L_ANGLE_100x75x10 fica)."""
        t = t.strip()
        if t in self._por_nome.values():
            return t
        return self._por_nome.get(t.upper(), t)

    def gerar(self):
        return MP.gerar(self.modelo().chave, self.valores())

    def _atualizar(self, *_):
        try:
            m = self.gerar()
        except ValueError as e:
            self.lb_erro.setText(str(e))
            self.bt_ok.setEnabled(False)
            self.previa.mostrar(None, "—")
            return
        self.lb_erro.setText("")
        self.bt_ok.setEnabled(True)
        txt = "" if m is None else f"{len(m.juntas)} nós, {len(m.barras)} barras, {len(m.restricoes)} apoios"
        self.previa.mostrar(m, txt)

    def _ok(self):
        if self.bt_ok.isEnabled():
            self.accept()
