"""Diálogo do "Novo" (como o New Model do SAP2000): em branco ou modelo pronto (viga, treliça, pórtico, prédio,
galpão) com dimensões, perfis, apoios e carga — prévia ao vivo do modelo que vai ser gerado."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
                               QFormLayout, QHBoxLayout, QLabel, QListWidget, QSpinBox, QVBoxLayout,
                               QWidget)

from interface.campo_multi import CampoMulti
from interface.campo_perfil import CampoPerfil
from nucleo import modelos_prontos as MP
from nucleo.modelador import catalogo


class Previa(QWidget):
    """Prévia 3D do modelo (barras em azul, apoios em vermelho) que gira com o mouse: arrastar = girar, roda =
    zoom, duplo clique = vista inicial. O ângulo fica ao mudar os valores do formulário."""
    GIRO0, INCL0 = -35.0, 25.0                                  # graus: giro em torno de Z e inclinação da câmera

    def __init__(self):
        super().__init__()
        self.setMinimumSize(340, 260)
        self.setCursor(Qt.OpenHandCursor)
        self.setToolTip("Arraste para girar · roda do mouse = zoom · duplo clique = vista inicial")
        self.m = None
        self.texto = ""
        self._ult = None
        self.vista_inicial()

    def vista_inicial(self):
        self.giro, self.incl, self.zoom = self.GIRO0, self.INCL0, 1.0
        self.update()

    def mostrar(self, m, texto=""):
        self.m, self.texto = m, texto
        self.update()

    def _proj(self, p):
        """Ponto 3D → 2D (y da tela para baixo): gira em Z, depois inclina em torno do eixo horizontal da tela."""
        g, t = np.radians(self.giro), np.radians(self.incl)
        x, y, z = np.asarray(p, float)
        xr = x * np.cos(g) - y * np.sin(g)
        prof = x * np.sin(g) + y * np.cos(g)                    # profundidade (para dentro da tela)
        return np.array([xr, -(z * np.cos(t) + prof * np.sin(t))])

    # ---- mouse
    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self._ult = ev.position()
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, ev):
        if self._ult is None:
            return
        d = ev.position() - self._ult
        self._ult = ev.position()
        self.girar(d.x() * 0.5, d.y() * 0.5)

    def mouseReleaseEvent(self, ev):
        self._ult = None
        self.setCursor(Qt.OpenHandCursor)

    def mouseDoubleClickEvent(self, ev):
        self.vista_inicial()

    def wheelEvent(self, ev):
        self.zoom = float(np.clip(self.zoom * (1.15 if ev.angleDelta().y() > 0 else 1 / 1.15), 0.2, 8.0))
        self.update()

    def girar(self, dgiro: float, dincl: float):
        self.giro = (self.giro + dgiro) % 360
        self.incl = float(np.clip(self.incl + dincl, -89.0, 89.0))
        self.update()

    # ---- desenho
    def paintEvent(self, ev):
        g = QPainter(self)
        g.setRenderHint(QPainter.Antialiasing)
        g.fillRect(self.rect(), QColor("white"))
        g.setPen(QColor("#555"))
        if self.m is None or not self.m.barras:
            g.drawText(self.rect(), Qt.AlignCenter, self.texto or "Modelo em branco")
            return
        P = np.array(list(self.m.juntas.values()))
        centro = (P.min(0) + P.max(0)) / 2
        raio = max(float(np.linalg.norm(P - centro, axis=1).max()), 1.0)
        esc = min(self.width(), self.height() - 30) / (2.1 * raio) * self.zoom      # não muda ao girar
        meio = np.array([self.width() / 2, (self.height() - 20) / 2])
        c0 = self._proj(centro)

        def q(p):
            v = (self._proj(p) - c0) * esc + meio
            return QPointF(float(v[0]), float(v[1]))

        g.setPen(QPen(QColor("#1f5fa8"), 2))
        for a, b in MP.linhas_previa(self.m):
            g.drawLine(q(a), q(b))
        g.setPen(QPen(QColor("#c62828"), 1))
        g.setBrush(QColor("#c62828"))
        for j, r in self.m.restricoes.items():
            if r[2]:                                          # apoio vertical (os travamentos fora do plano não)
                c = q(self.m.juntas[j])
                g.drawPolygon([c, c + QPointF(-6, 10), c + QPointF(6, 10)])
        g.setBrush(Qt.NoBrush)
        o = np.array([34.0, self.height() - 46.0])            # eixos X, Y, Z no canto
        for eixo, cor, nome in (((1, 0, 0), "#d32f2f", "X"), ((0, 1, 0), "#388e3c", "Y"), ((0, 0, 1), "#1976d2", "Z")):
            v = self._proj(eixo)
            n = np.linalg.norm(v)
            ponta = o + (v / n * 22 if n > 1e-6 else 0)
            g.setPen(QPen(QColor(cor), 2))
            g.drawLine(QPointF(*o), QPointF(*ponta))
            g.drawText(QPointF(*(ponta + (v / n * 8 if n > 1e-6 else 0) + (-3, 4))), nome)
        g.setPen(QColor("#333"))
        g.drawText(8, self.height() - 6, self.texto)
        g.setPen(QColor("#999"))
        g.drawText(self.rect().adjusted(0, 4, -6, 0), Qt.AlignRight | Qt.AlignTop, "arraste para girar")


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
            elif p.tipo == "multi":
                w = CampoMulti(p.opcoes, list(p.padrao))
                w.mudou.connect(self._atualizar)
            elif p.tipo == "bool":
                w = QCheckBox()
                w.setChecked(bool(p.padrao))
                w.toggled.connect(self._atualizar)
            else:                                             # perfil: família + lista do catálogo (ou digita)
                w = CampoPerfil(str(p.padrao))
                w.textChanged.connect(self._atualizar)
            self.campos[p.chave] = w
            self.form.addRow(p.rotulo + ":", w)
        cb = self.campos.get("norma")
        if isinstance(cb, CampoMulti):
            cb.mudou.connect(self._manual)
        elif cb is not None:
            cb.currentTextChanged.connect(self._manual)
        self._manual()
        self._atualizar()

    def _manual(self, *_):
        """Os campos de carga manual (q, P) só valem com a opção "Manual" da norma."""
        cb = self.campos.get("norma")
        livre = cb is None or MP.MANUAL in (cb.marcados() if isinstance(cb, CampoMulti) else [cb.currentText()])
        for k in ("q", "P"):
            if k in self.campos:
                self.campos[k].setEnabled(livre)

    def valores(self) -> dict:
        out = {}
        for p in self.modelo().params:
            w = self.campos[p.chave]
            out[p.chave] = (w.value() if isinstance(w, (QSpinBox, QDoubleSpinBox)) else
                            w.currentText() if isinstance(w, QComboBox) else
                            w.marcados() if isinstance(w, CampoMulti) else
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
