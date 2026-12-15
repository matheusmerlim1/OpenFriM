"""Editar perfil (como editar o esboço do perfil no SOLIDWORKS): forma e dimensões com o desenho cotado ao lado; a cada
mudança TODAS as propriedades são recalculadas pelo contorno e comparadas com as do perfil original."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QGroupBox,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from nucleo import perfil_editavel as E
from interface.cotas_perfil import desenhar_cotas

CHAVES = ("d", "bf", "tf", "tw", "r")


class DesenhoCotado(QWidget):
    """Seção editada com as cotas (d, b, tf, tw, r) — o valor escrito em cada uma."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(260, 260)
        self.forma, self.v, self.rs = "I", {}, None

    def definir(self, forma: str, v: dict, rs):
        self.forma, self.v, self.rs = forma, dict(v), rs
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#ffffff"))
        if not self.rs:
            p.setPen(QColor("#c62828"))
            p.drawText(self.rect(), Qt.AlignCenter, "dimensões inválidas")
            p.end()
            return
        tudo = np.vstack(self.rs)
        (x0, y0), (x1, y1) = tudo.min(axis=0), tudo.max(axis=0)
        mg = 46
        esc = min((self.width() - 2 * mg) / max(x1 - x0, 1e-9), (self.height() - 2 * mg) / max(y1 - y0, 1e-9))
        cx, cy = self.width() / 2, self.height() / 2

        def T(x, y):
            return QPointF(cx + (x - (x0 + x1) / 2) * esc, cy - (y - (y0 + y1) / 2) * esc)

        path = QPainterPath()
        path.setFillRule(Qt.OddEvenFill)
        for r in self.rs:
            path.addPolygon(QPolygonF([T(*q) for q in r] + [T(*r[0])]))
        p.setPen(QPen(QColor("#37474f"), 1.6))
        p.setBrush(QColor("#cfd8dc"))
        p.drawPath(path)
        desenhar_cotas(p, self.forma, self.v, T, (x0, y0, x1, y1), esc, self.font(), self.width())
        p.end()


class DialogoEditarPerfil(QDialog):
    """secao = a seção atual (do modelo ou do catálogo); ao OK, self.resultado = (nome, seção nova)."""

    def __init__(self, pai, secao: dict, nome: str, material: str, cat: dict | None = None, gama: float = 7.849e-5):
        super().__init__(pai)
        self.setWindowTitle(f"Editar perfil — {nome}")
        self.material, self.gama, self.resultado, self.nova = material, gama, None, None
        self.original = E.resumo(secao, gama)
        forma, v = E.dimensoes_de(secao, cat)
        lay = QVBoxLayout(self)
        topo = QFormLayout()
        self.cb_forma = QComboBox()
        for k, (_, rot, _) in E.FORMAS.items():
            self.cb_forma.addItem(rot, k)
        # o editado é SEMPRE um perfil novo (10/dez): nome livre, diferente do original e dos que já existem
        self.nome_original, self.permitir = nome, None
        self.ocupados = _nomes_ocupados(pai)
        base = nome[:-3] if nome.endswith("-ED") else nome
        self.ed_nome = QLineEdit(self._sugerir(f"{base}-ED"))
        self.ed_nome.setToolTip("Nome do perfil NOVO — o perfil original não é alterado")
        topo.addRow("Forma", self.cb_forma)
        topo.addRow("Nome do perfil novo", self.ed_nome)
        from PySide6.QtWidgets import QCheckBox
        self.ck_catalogo = QCheckBox("Salvar também em Meus perfis (catálogo: usar em outros modelos, como no SAP2000)")
        self.ck_catalogo.setToolTip("O perfil fica no seletor de perfis, na norma 'Meus perfis', para qualquer modelo")
        topo.addRow(self.ck_catalogo)
        lay.addLayout(topo)
        meio = QHBoxLayout()
        esq = QVBoxLayout()
        g = QGroupBox("Dimensões (mm)")
        self.form = QFormLayout(g)
        self.sp = {}
        for k in CHAVES:
            s = QDoubleSpinBox()
            s.setRange(0.0, 20000.0)
            s.setDecimals(2)
            s.setSuffix(" mm")
            s.setKeyboardTracking(False)
            s.setValue(float(v.get(k, 0.0) or 0.0))
            s.valueChanged.connect(self.calcular)
            self.sp[k] = s
            self.form.addRow(E.ROTULOS[k], s)
        esq.addWidget(g)
        self.desenho = DesenhoCotado()
        esq.addWidget(self.desenho, 1)
        meio.addLayout(esq, 1)
        g = QGroupBox("Propriedades (recalculadas pelo contorno)")
        gv = QVBoxLayout(g)
        self.tab = QTableWidget(len(E.PROPS), 3)
        self.tab.setHorizontalHeaderLabels(["Original", "Editado", "Δ"])
        self.tab.setVerticalHeaderLabels([f"{rot} [{u}]" for _, rot, u, _ in E.PROPS])
        self.tab.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tab.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.tab.setWordWrap(False)
        self.tab.setEditTriggers(QTableWidget.NoEditTriggers)
        gv.addWidget(self.tab)
        meio.addWidget(g, 1)
        lay.addLayout(meio, 1)
        self.lb_erro = QLabel()
        self.lb_erro.setStyleSheet("color: #c62828;")
        self.lb_erro.setWordWrap(True)
        lay.addWidget(self.lb_erro)
        self.bts = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bts.accepted.connect(self._ok)
        self.bts.rejected.connect(self.reject)
        lay.addWidget(self.bts)
        self.cb_forma.setCurrentIndex(list(E.FORMAS).index(forma))
        self.cb_forma.currentIndexChanged.connect(self._forma_mudou)
        self._forma_mudou()
        self.resize(820, 560)

    def forma(self) -> str:
        return self.cb_forma.currentData()

    def valores(self) -> dict:
        return {k: self.sp[k].value() for k in E.FORMAS[self.forma()][2]}

    def definir(self, **v):
        for k, x in v.items():
            self.sp[k].setValue(float(x))

    def _forma_mudou(self, *_):
        f = self.forma()
        usadas = E.FORMAS[f][2]
        for k in CHAVES:
            vis = k in usadas
            self.sp[k].setVisible(vis)
            self.form.labelForField(self.sp[k]).setVisible(vis)
            if vis:
                self.form.labelForField(self.sp[k]).setText(E.rotulo(f, k))
        d = self.sp["d"].value() or 200.0
        for k, pad in (("bf", d / 2), ("tf", d / 20), ("tw", d / 30)):     # dimensão que faltava: um valor razoável
            if k in usadas and not self.sp[k].value():
                self.sp[k].blockSignals(True)
                self.sp[k].setValue(round(pad, 1))
                self.sp[k].blockSignals(False)
        self.calcular()

    def calcular(self, *_):
        f, v = self.forma(), self.valores()
        try:
            self.nova = E.secao(self.ed_nome.text().strip() or "Editado", self.material, f, v)
            rs = E.aneis(f, v)
            self.lb_erro.setText("")
        except ValueError as ex:
            self.nova, rs = None, None
            self.lb_erro.setText(f"Dimensões inválidas: {ex}")
        self.desenho.definir(f, v, rs)
        ed = E.resumo(self.nova, self.gama) if self.nova else {}
        for i, (k, _, _, fat) in enumerate(E.PROPS):
            o, n = self.original.get(k, 0.0), ed.get(k)
            self.tab.setItem(i, 0, QTableWidgetItem(f"{o * fat:,.4g}" if o else "—"))
            self.tab.setItem(i, 1, QTableWidgetItem("—" if n is None else f"{n * fat:,.4g}"))
            dt = "" if (n is None or not o) else f"{(n / o - 1) * 100:+.1f} %"
            it = QTableWidgetItem(dt)
            if dt and abs(n / o - 1) > 0.005:
                it.setForeground(QColor("#1565c0" if n > o else "#c62828"))
            self.tab.setItem(i, 2, it)
        self.bts.button(QDialogButtonBox.Ok).setEnabled(self.nova is not None)
        return self.nova

    def _sugerir(self, nome: str) -> str:
        if nome not in self.ocupados and nome != self.nome_original:
            return nome
        k = 2
        while f"{nome}-{k}" in self.ocupados:
            k += 1
        return f"{nome}-{k}"

    def _ok(self):
        if self.calcular() is None:
            return
        nome = self.ed_nome.text().strip()
        if not nome:
            self.lb_erro.setText("Dê um nome à seção.")
            return
        if nome != self.permitir and (nome == self.nome_original or nome in self.ocupados):
            self.lb_erro.setText(f"Já existe um perfil {nome}. O perfil editado é salvo como um perfil NOVO (o "
                                 f"existente não muda) — use outro nome, ex.: {self._sugerir(nome)}.")
            return
        self.nova["SectionName"] = nome
        if self.ck_catalogo.isChecked():
            from nucleo import perfis_usuario as PU
            try:
                PU.salvar(nome, self.forma(), self.valores())
            except ValueError as e:
                self.lb_erro.setText(str(e))
                return
        self.resultado = (nome, self.nova)
        self.accept()


def editar_perfil(pai, secao: dict, nome: str, material: str, cat: dict | None = None, gama: float = 7.849e-5,
                  exec_: bool = True):
    """Abre o diálogo; devolve (nome, seção) ou None. exec_=False devolve o diálogo aberto (testes)."""
    dlg = DialogoEditarPerfil(pai, secao, nome, material, cat, gama)
    if not exec_:
        return dlg
    return dlg.resultado if dlg.exec() == QDialog.Accepted else None


def _nomes_ocupados(pai) -> set:
    """Nomes que um perfil editado não pode tomar: seções do modelo aberto e perfis do catálogo."""
    from nucleo.modelador import catalogo
    nomes = set(catalogo())
    m = getattr(pai, "_m", None)
    if m is None:
        proj = getattr(pai, "proj", None)
        m = getattr(proj, "sap", None)
    if m is not None:
        nomes |= set(m.secoes)
    return nomes


def nome_livre(m, nome: str, barras=()) -> str:
    """Nome para a seção nova: nunca o de uma seção que já existe (o perfil editado é sempre novo — a seção
    existente não é sobrescrita); se tomado, nome-2, nome-3…"""
    if nome not in m.secoes:
        return nome
    k = 2
    while f"{nome}-{k}" in m.secoes:
        k += 1
    return f"{nome}-{k}"
