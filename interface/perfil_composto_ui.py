"""Perfil composto (pedido de 18/dez: perfis que são combinações — 2 cantoneiras soldadas pelas pontas formando um
U, 2L, caixões, I + chapa…): tabela de partes (perfil, x, y, rotação, espelho), modelos prontos que só preenchem as
partes, prévia da seção e propriedades recalculadas pelo contorno (nucleo.perfil_composto) a cada mudança.
20/dez: rotação em graus livres (as setas andam de 90°), opções "Solda contínua (seção fechada)" (J de Bredt),
"Partes formadas a frio (NBR 14762)" e centro de cisalhamento x0, y0 (opcional) para a verificação pela norma."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (QCheckBox, QComboBox, QCompleter, QDialog, QDialogButtonBox, QDoubleSpinBox,
                               QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from nucleo import perfil_composto as PC
from nucleo import perfil_composto_modelos as PM
from nucleo import perfil_editavel as E

CORES = ("#90caf9", "#a5d6a7", "#ffcc80", "#ce93d8", "#80cbc4", "#ef9a9a")
COLUNAS = ("Perfil", "x (mm)", "y (mm)", "Rotação", "Espelho")


class DesenhoComposto(QWidget):
    """Seção composta: cada parte com a sua cor e o seu número, cotas totais e o centroide."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(240, 220)
        self.por, self.cg = None, None

    def definir(self, por, cg=None):
        self.por, self.cg = por, cg
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#ffffff"))
        if not self.por:
            p.setPen(QColor("#c62828"))
            p.drawText(self.rect(), Qt.AlignCenter | Qt.TextWordWrap, "partes inválidas")
            p.end()
            return
        tudo = np.vstack([a for g in self.por for a in g])
        (x0, y0), (x1, y1) = tudo.min(axis=0), tudo.max(axis=0)
        mg = 34
        esc = min((self.width() - 2 * mg) / max(x1 - x0, 1e-9), (self.height() - 2 * mg) / max(y1 - y0, 1e-9))
        cx, cy = self.width() / 2, self.height() / 2

        def T(x, y):
            return QPointF(cx + (x - (x0 + x1) / 2) * esc, cy - (y - (y0 + y1) / 2) * esc)
        for k, g in enumerate(self.por):
            path = QPainterPath()
            path.setFillRule(Qt.OddEvenFill)
            for r in g:
                path.addPolygon(QPolygonF([T(*q) for q in r] + [T(*r[0])]))
            p.setPen(QPen(QColor("#37474f"), 1.4))
            p.setBrush(QColor(CORES[k % len(CORES)]))
            p.drawPath(path)
            c = np.vstack(g)
            q = T(*((c.min(axis=0) + c.max(axis=0)) / 2))
            p.setPen(QColor("#0d47a1"))
            p.drawText(QRectF(q.x() - 10, q.y() - 9, 20, 18), Qt.AlignCenter, str(k + 1))
        p.setPen(QPen(QColor("#607d8b"), 1))
        a, b = T(x0, y0), T(x1, y1)
        p.drawText(QRectF(a.x(), a.y() + 4, b.x() - a.x(), 18), Qt.AlignCenter, f"{x1 - x0:.1f}")
        p.save()
        p.translate(b.x() + 16, (a.y() + b.y()) / 2)
        p.rotate(-90)
        p.drawText(QRectF(-60, -9, 120, 18), Qt.AlignCenter, f"{y1 - y0:.1f}")
        p.restore()
        if self.cg is not None:
            q = T(*self.cg)
            p.setPen(QPen(QColor("#ef6c00"), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(q, 5, 5)
            p.drawLine(QPointF(q.x() - 9, q.y()), QPointF(q.x() + 9, q.y()))
            p.drawLine(QPointF(q.x(), q.y() - 9), QPointF(q.x(), q.y() + 9))
        p.end()


class DialogoPerfilComposto(QDialog):
    """Ao OK, self.resultado = (nome, seção). catalogo=True: grava em Meus perfis (perfis_usuario)."""

    def __init__(self, pai=None, nome: str = "COMPOSTO-1", partes: list | None = None, material: str = "A36",
                 gama: float = 7.69729e-5, permitir: str | None = None, opcoes: dict | None = None):
        super().__init__(pai)
        self.setWindowTitle("Perfil composto (partes soldadas)")
        self.material, self.gama, self.permitir = material, gama, permitir
        self.resultado, self.nova, self._enchendo = None, None, False
        lay = QVBoxLayout(self)
        topo = QFormLayout()
        self.ed_nome = QLineEdit(nome)
        topo.addRow("Nome do perfil", self.ed_nome)
        self.ck_catalogo = QCheckBox("Salvar em Meus perfis (usar em qualquer modelo)")
        self.ck_catalogo.setChecked(True)
        topo.addRow(self.ck_catalogo)
        lay.addLayout(topo)
        lay.addWidget(self._grupo_modelos())
        meio = QHBoxLayout()
        esq = QVBoxLayout()
        g = QGroupBox("Partes (posição = centro da caixa de cada parte; espelho antes de girar)")
        gv = QVBoxLayout(g)
        self.tab = QTableWidget(0, len(COLUNAS))
        self.tab.setHorizontalHeaderLabels(COLUNAS)
        hh = self.tab.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        self.tab.setMinimumWidth(430)
        self.tab.itemChanged.connect(self.calcular)
        gv.addWidget(self.tab)
        hb = QHBoxLayout()
        for txt, fn in (("+ Parte", self.mais_parte), ("− Parte", self.menos_parte)):
            b = QPushButton(txt)
            b.clicked.connect(lambda *_, f=fn: f())
            hb.addWidget(b)
        hb.addStretch(1)
        gv.addLayout(hb)
        esq.addWidget(g, 1)
        esq.addWidget(self._grupo_opcoes(PC.opcoes_de(opcoes)))
        meio.addLayout(esq, 3)
        dir_ = QVBoxLayout()
        self.desenho = DesenhoComposto()
        dir_.addWidget(self.desenho, 1)
        self.props = QTableWidget(len(E.PROPS), 1)
        self.props.setHorizontalHeaderLabels(["Composto"])
        self.props.setVerticalHeaderLabels([f"{rot} [{u}]" for _, rot, u, _ in E.PROPS])
        self.props.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.props.setEditTriggers(QTableWidget.NoEditTriggers)
        self.props.setMinimumHeight(260)
        dir_.addWidget(self.props, 2)
        meio.addLayout(dir_, 2)
        lay.addLayout(meio, 1)
        self.lb_aviso = QLabel()
        self.lb_aviso.setWordWrap(True)
        self.lb_aviso.setStyleSheet("color: #e65100;")
        lay.addWidget(self.lb_aviso)
        self.lb_erro = QLabel()
        self.lb_erro.setWordWrap(True)
        self.lb_erro.setStyleSheet("color: #c62828;")
        lay.addWidget(self.lb_erro)
        self.bts = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bts.accepted.connect(self._ok)
        self.bts.rejected.connect(self.reject)
        lay.addWidget(self.bts)
        self.resize(960, 760)
        self.definir_partes(partes if partes else PM.aplicar(next(iter(PM.MODELOS)), self.ed_base.text()))

    def _grupo_modelos(self) -> QGroupBox:
        g = QGroupBox("Modelo pronto (preenche as partes — editáveis depois)")
        h = QHBoxLayout(g)
        self.cb_modelo = QComboBox()
        self.cb_modelo.addItems(list(PM.MODELOS))
        self.cb_modelo.currentTextChanged.connect(self._modelo_mudou)
        h.addWidget(self.cb_modelo, 3)
        self.lb_base = QLabel("Perfil base")
        h.addWidget(self.lb_base)
        self.ed_base = QLineEdit(PM.MODELOS[self.cb_modelo.currentText()][3])
        self.ed_base.setToolTip("Nome do catálogo (W200X26.6…) ou paramétrico: L 1.1/2\"x1/8\", U 4\"x2\"x1/4\", "
                                "CHATA 50x6…")
        from interface.seletor_grupos import parametricos
        from nucleo.modelador import catalogo
        comp = QCompleter(sorted(set(catalogo()) | set(parametricos())), self.ed_base)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        comp.setFilterMode(Qt.MatchContains)
        self.ed_base.setCompleter(comp)
        h.addWidget(self.ed_base, 2)
        self.lb_g = QLabel("Afastamento")
        h.addWidget(self.lb_g)
        self.sp_g = QDoubleSpinBox()
        self.sp_g.setRange(0.0, 500.0)
        self.sp_g.setDecimals(1)
        self.sp_g.setSuffix(" mm")
        self.sp_g.setToolTip("Espaço entre as partes (chapa de ligação / presilhas)")
        h.addWidget(self.sp_g)
        b = QPushButton("Aplicar modelo")
        b.clicked.connect(lambda *_: self.aplicar_modelo())
        h.addWidget(b)
        self._modelo_mudou(self.cb_modelo.currentText())
        return g

    def _grupo_opcoes(self, opc: dict) -> QGroupBox:
        g = QGroupBox("Seção e verificação pela norma")
        f = QFormLayout(g)
        self.ck_solda = QCheckBox("Solda contínua (seção fechada)")
        self.ck_solda.setToolTip("Partes que cercam uma célula, soldadas em todo o comprimento: J pela fórmula de "
                                 "Bredt (4·Am²/∮ds/t) + o J aberto das abas fora da célula")
        self.ck_frio = QCheckBox("Partes formadas a frio (verificar pela NBR 14762)")
        self.ed_x0, self.ed_y0 = QLineEdit(), QLineEdit()
        for ed, k in ((self.ed_x0, "x0"), (self.ed_y0, "y0")):
            ed.setPlaceholderText("automático")
            ed.setToolTip("Centro de cisalhamento a partir do centroide (mm). Vazio: o da célula (seção fechada) ou "
                          "0 com aviso (seção aberta)")
            ed.setText("" if opc[k] is None else f"{opc[k]:g}")
            ed.textChanged.connect(self.calcular)
        self.ck_solda.setChecked(opc["solda_continua"])
        self.ck_frio.setChecked(opc["formado_frio"])
        for ck in (self.ck_solda, self.ck_frio):
            ck.toggled.connect(self.calcular)
            f.addRow(ck)
        h = QHBoxLayout()
        for txt, ed in (("x0", self.ed_x0), ("y0", self.ed_y0)):
            h.addWidget(QLabel(txt))
            h.addWidget(ed)
        f.addRow("Centro de cisalhamento (mm)", h)
        return g

    def opcoes(self) -> dict:
        """Opções da seção (nucleo.perfil_composto.OPCOES) dos campos; ValueError se x0/y0 inválido."""
        out = {"solda_continua": self.ck_solda.isChecked(), "formado_frio": self.ck_frio.isChecked()}
        for k, ed in (("x0", self.ed_x0), ("y0", self.ed_y0)):
            t = ed.text().strip().replace(",", ".")
            try:
                out[k] = float(t) if t else None
            except ValueError:
                raise ValueError(f"{k} inválido ('{ed.text()}')") from None
        return out

    def _modelo_mudou(self, modelo: str):
        _, rot, usa_g, ex = PM.MODELOS[modelo]
        self.lb_base.setText(f"{rot} base")
        self.ed_base.setText(ex)
        self.lb_g.setVisible(usa_g)
        self.sp_g.setVisible(usa_g)

    def aplicar_modelo(self, modelo: str | None = None, base: str | None = None, g: float | None = None):
        if modelo:
            self.cb_modelo.setCurrentText(modelo)
        if base is not None:
            self.ed_base.setText(base)
        if g is not None:
            self.sp_g.setValue(g)
        try:
            ps = PM.aplicar(self.cb_modelo.currentText(), self.ed_base.text(), self.sp_g.value())
        except (ValueError, KeyError) as ex:
            self.lb_erro.setText(f"Modelo: {ex}")
            return False
        self.definir_partes(ps)
        return True

    # ---------------------------------------------------------------- tabela

    def _linha(self, i: int, p: dict):
        self.tab.setItem(i, 0, QTableWidgetItem(PC.rotulo(p)))
        for c, k in ((1, "x"), (2, "y")):
            self.tab.setItem(i, c, QTableWidgetItem(f"{float(p.get(k, 0) or 0):g}"))
        sp = QDoubleSpinBox()                                  # graus livres; as setas andam de 90°
        sp.setRange(-360.0, 360.0)
        sp.setDecimals(2)
        sp.setSingleStep(90.0)
        sp.setWrapping(True)
        sp.setSuffix("°")
        sp.setKeyboardTracking(False)
        sp.setToolTip("Ângulo anti-horário em graus (qualquer valor; setas: 0/90/180/270)")
        sp.setValue(float(p.get("rot", 0) or 0))
        sp.valueChanged.connect(self.calcular)
        self.tab.setCellWidget(i, 3, sp)
        it = QTableWidgetItem("")
        it.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
        it.setCheckState(Qt.Checked if p.get("espelho") else Qt.Unchecked)
        self.tab.setItem(i, 4, it)

    def definir_partes(self, partes: list[dict]):
        self._enchendo = True
        self.tab.setRowCount(len(partes))
        for i, p in enumerate(partes):
            self._linha(i, p)
        self._enchendo = False
        self.calcular()

    def partes(self) -> list[dict]:
        out = []
        for i in range(self.tab.rowCount()):
            txt = lambda c: (self.tab.item(i, c).text() if self.tab.item(i, c) else "")  # noqa: E731
            p = PC.de_rotulo(txt(0))
            for c, k in ((1, "x"), (2, "y")):
                try:
                    p[k] = float(txt(c).replace(",", ".") or 0)
                except ValueError:
                    raise ValueError(f"parte {i + 1}: {k} inválido ('{txt(c)}')") from None
            p["rot"] = self.tab.cellWidget(i, 3).value()
            p["espelho"] = self.tab.item(i, 4).checkState() == Qt.Checked
            out.append(p)
        return out

    def mais_parte(self, p: dict | None = None):
        if p is None:
            atual = self.partes() if self.tab.rowCount() else []
            p = dict(atual[-1]) if atual else {"perfil": self.ed_base.text()}
            p["x"] = float(p.get("x", 0)) + 50.0
        self._enchendo = True
        i = self.tab.rowCount()
        self.tab.setRowCount(i + 1)
        self._linha(i, PC.normalizar(p))
        self._enchendo = False
        self.calcular()

    def menos_parte(self):
        i = self.tab.currentRow()
        i = self.tab.rowCount() - 1 if i < 0 else i
        if i >= 0 and self.tab.rowCount() > 1:
            self.tab.removeRow(i)
            self.calcular()

    # ---------------------------------------------------------------- cálculo

    def calcular(self, *_):
        if self._enchendo:
            return self.nova
        try:
            mt = PC.montar(self.partes(), self.opcoes())
            self.nova = PC.secao(self.ed_nome.text().strip() or "COMPOSTO", self.material, mt["partes"], mt)
            self.lb_erro.setText("")
            info = []
            cd = self.nova.get("CompostoDados") or {}
            if cd.get("fechada"):
                info.append(f"Seção fechada: J = {cd['J']:,.0f} mm⁴ (Bredt {cd['J_bredt']:,.0f} + abas abertas; "
                            f"aberto seria {cd['J_aberto']:,.0f}); centro de cisalhamento x0 = {cd['x0_calc']:g}, "
                            f"y0 = {cd['y0_calc']:g} mm")
            self.lb_aviso.setText("\n".join(info + ["Aviso: " + a for a in mt["avisos"]]))
            self.desenho.definir(mt["aneis"], (self.nova["CGOffset3"], self.nova["CGOffset2"]))
        except (ValueError, KeyError, ZeroDivisionError) as ex:
            self.nova = None
            self.lb_erro.setText(f"Partes inválidas: {ex}")
            self.lb_aviso.setText("")
            self.desenho.definir(None)
        r = E.resumo(self.nova, self.gama) if self.nova else {}
        for i, (k, _, _, fat) in enumerate(E.PROPS):
            v = r.get(k)
            self.props.setItem(i, 0, QTableWidgetItem("—" if not v else f"{v * fat:,.4g}"))
        self.bts.button(QDialogButtonBox.Ok).setEnabled(self.nova is not None)
        return self.nova

    def _ok(self):
        if self.calcular() is None:
            return
        nome = self.ed_nome.text().strip()
        if not nome:
            self.lb_erro.setText("Dê um nome ao perfil.")
            return
        from nucleo.modelador import catalogo
        if self.ck_catalogo.isChecked():
            if nome != self.permitir and nome in catalogo():
                self.lb_erro.setText(f"Já existe um perfil {nome} no catálogo — use outro nome.")
                return
            from nucleo import perfis_usuario as PU
            PU.salvar_composto(nome, self.nova["Composto"], self.opcoes())
        self.nova["SectionName"] = nome
        self.resultado = (nome, self.nova)
        self.accept()


def editar_composto(pai, secao: dict, nome: str, material: str, cat: dict | None = None, gama: float = 7.69729e-5,
                    exec_: bool = True):
    """Como perfil_editar_ui.editar_perfil, para uma seção composta (com "Composto"): devolve (nome, seção)."""
    dlg = DialogoPerfilComposto(pai, nome, [dict(p) for p in secao.get("Composto", [])], material, gama,
                                opcoes=secao.get("CompostoDados"))
    dlg.ck_catalogo.setChecked(False)
    if not exec_:
        return dlg
    return dlg.resultado if dlg.exec() == QDialog.Accepted else None
