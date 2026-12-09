"""Comparar normas: escolher as normas (e de onde vêm as combinações) e mostrar a tabela por barra + o parecer."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QListWidget,
                               QListWidgetItem, QRadioButton, QSplitter, QTableWidget, QTableWidgetItem, QTextEdit,
                               QVBoxLayout)

from nucleo.normas import NORMAS, metodo_do_modelo, norma_do_modelo


class DialogoVerificar(QDialog):
    """Verificar norma (F6): primeiro escolhe a norma e o método, depois verifica."""

    def __init__(self, pai, m):
        super().__init__(pai)
        self.setWindowTitle("Verificar norma")
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Escolha a norma para verificar as barras:"))
        self.lista = QListWidget()
        atual = norma_do_modelo(m)
        for n, e in NORMAS.items():
            it = QListWidgetItem(f"{n}   —   {e['titulo']}")
            it.setData(Qt.UserRole, n)
            self.lista.addItem(it)
            if n == atual:
                self.lista.setCurrentItem(it)
        self.lista.setMinimumHeight(150)
        v.addWidget(self.lista)
        f = QFormLayout()
        self.cb_metodo = QComboBox()
        f.addRow("Método / coeficientes", self.cb_metodo)
        v.addLayout(f)
        self.lb_nota = QLabel()
        self.lb_nota.setWordWrap(True)
        self.lb_nota.setStyleSheet("color: #555")
        v.addWidget(self.lb_nota)
        self._m, self._atual = m, atual
        self.lista.currentItemChanged.connect(lambda *_: self._norma_mudou())
        self.lista.itemDoubleClicked.connect(lambda *_: self.accept())
        self._norma_mudou()
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Verificar")
        bb.button(QDialogButtonBox.Cancel).setText("Cancelar")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.resize(560, 380)

    def _norma_mudou(self):
        n = self.norma()
        e = NORMAS[n]
        self.cb_metodo.clear()
        self.cb_metodo.addItems(e["metodos"])
        if n == self._atual:
            self.cb_metodo.setCurrentText(metodo_do_modelo(self._m))
        self.lb_nota.setText(f"<b>{e['titulo']}</b> — {e['nota']}")

    def norma(self) -> str:
        it = self.lista.currentItem()
        return it.data(Qt.UserRole) if it else self._atual

    def metodo(self) -> str:
        return self.cb_metodo.currentText()

    def escolher(self, norma: str, metodo: str | None = None):
        for i in range(self.lista.count()):
            if self.lista.item(i).data(Qt.UserRole) == norma:
                self.lista.setCurrentRow(i)
        if metodo:
            self.cb_metodo.setCurrentText(metodo)


class DialogoNormas(QDialog):
    def __init__(self, pai, m):
        super().__init__(pai)
        self.setWindowTitle("Comparar normas")
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Verificar as barras por cada norma marcada e comparar os resultados:"))
        atual = norma_do_modelo(m)
        self.ck = {}
        for n, e in NORMAS.items():
            c = QCheckBox(f"{n} — {e['titulo']}")
            c.setChecked(n == atual)
            c.setToolTip(e["nota"])
            self.ck[n] = c
            v.addWidget(c)
        v.addWidget(QLabel("Combinações:"))
        self.rb_norma = QRadioButton("as de cada norma (geradas pelo Tipo dos padrões; AISC 360 usa as do modelo)")
        self.rb_modelo = QRadioButton("as marcadas 'Verificar aço' no modelo, para todas")
        self.rb_norma.setChecked(True)
        v.addWidget(self.rb_norma)
        v.addWidget(self.rb_modelo)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def normas(self) -> list[str]:
        return [n for n, c in self.ck.items() if c.isChecked()]

    def fonte(self) -> str:
        return "norma" if self.rb_norma.isChecked() else "modelo"


class DialogoParecer(QDialog):
    """Tabela barra × norma (vermelho > 1,0) e o parecer em texto."""

    def __init__(self, pai, resultado: dict):
        super().__init__(pai)
        self.setWindowTitle("Comparação entre normas — parecer")
        self.resize(1000, 650)
        normas = list(resultado["normas"])
        v = QVBoxLayout(self)
        sp = QSplitter(Qt.Vertical)
        self.texto = QTextEdit()
        self.texto.setReadOnly(True)
        self.texto.setPlainText("\n".join(resultado["parecer"]))
        sp.addWidget(self.texto)
        cab = ["Barra", "Seção"] + normas + ["Governa", "Situação"]
        tab = resultado["tabela"]
        self.tabela = QTableWidget(len(tab), len(cab))
        self.tabela.setHorizontalHeaderLabels(cab)
        for i, t in enumerate(sorted(tab, key=lambda t: -max(t["razoes"].values()))):
            vals = [str(t["barra"]), t["secao"]] + [f"{t['razoes'][n]:.3f}".replace(".", ",") if n in t["razoes"]
                                                    else "–" for n in normas] + [t["governa"], t["situacao"]]
            for k, x in enumerate(vals):
                it = QTableWidgetItem(x)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                if 2 <= k < 2 + len(normas) and normas[k - 2] in t["razoes"]:
                    n = normas[k - 2]
                    it.setToolTip(f"{t['combo'][n]}, {t['eq'][n]}")
                    if t["razoes"][n] > 1.0:
                        it.setForeground(QColor("#c62828"))
                if k == len(vals) - 1 and x == "diverge":
                    it.setForeground(QColor("#e65100"))
                self.tabela.setItem(i, k, it)
        self.tabela.resizeColumnsToContents()
        sp.addWidget(self.tabela)
        v.addWidget(sp)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
