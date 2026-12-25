"""Comparar normas: escolher as normas (e de onde vêm as combinações) e mostrar a tabela por barra + o parecer."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QListWidget,
                               QListWidgetItem, QRadioButton, QTableWidget, QTableWidgetItem, QTextEdit,
                               QVBoxLayout)

from nucleo.normas import NORMAS, metodo_do_modelo, norma_do_modelo
from interface.tema import ajuda as ajuda_tema


class DialogoVerificar(QDialog):
    """Verificar norma (F6): primeiro escolhe a norma e o método, depois verifica."""

    def __init__(self, pai, m):
        super().__init__(pai)
        self.setWindowTitle("Verificar norma")
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Clique nas normas para verificar as barras — uma ou mais (com duas ou mais, compara as "
                           "normas e mostra a que governa em cada barra):"))
        self.lista = QListWidget()
        self.lista.setSelectionMode(QListWidget.MultiSelection)     # cada clique marca/desmarca (pedido 15/dez)
        atual = norma_do_modelo(m)
        for n, e in NORMAS.items():
            it = QListWidgetItem(f"{n}   —   {e['titulo']}")
            it.setData(Qt.UserRole, n)
            self.lista.addItem(it)
            if n == atual:
                self.lista.setCurrentItem(it)
                it.setSelected(True)
        self.lista.setMinimumHeight(150)
        v.addWidget(self.lista)
        f = QFormLayout()
        self.cb_metodo = QComboBox()
        f.addRow("Método / coeficientes", self.cb_metodo)
        v.addLayout(f)
        self.lb_nota = QLabel()
        self.lb_nota.setWordWrap(True)
        ajuda_tema(self.lb_nota)
        v.addWidget(self.lb_nota)
        self._m, self._atual = m, atual
        self.lista.currentItemChanged.connect(lambda *_: self._norma_mudou())
        self.lista.itemSelectionChanged.connect(self._marcadas_mudou)
        self._norma_mudou()
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Verificar")
        bb.button(QDialogButtonBox.Cancel).setText("Cancelar")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.bt_ok = bb.button(QDialogButtonBox.Ok)
        self._marcadas_mudou()
        self.resize(560, 400)

    def normas(self) -> list[str]:
        """Normas marcadas, na ordem da lista."""
        return [self.lista.item(i).data(Qt.UserRole) for i in range(self.lista.count())
                if self.lista.item(i).isSelected()]

    def _marcadas_mudou(self):
        k = len(self.normas())
        self.bt_ok.setEnabled(k > 0)
        self.bt_ok.setText(f"Comparar {k} normas" if k > 1 else "Verificar")
        self.cb_metodo.setEnabled(k <= 1)
        self.cb_metodo.setToolTip("" if k <= 1 else "Comparando normas: cada uma usa o seu método padrão")

    def resposta(self):
        """(norma, método) com uma norma marcada; (lista de normas, None) com duas ou mais."""
        ns = self.normas()
        return (self.norma(), self.metodo()) if len(ns) <= 1 else (ns, None)

    def _norma_mudou(self):
        n = self.norma()
        e = NORMAS[n]
        self.cb_metodo.clear()
        self.cb_metodo.addItems(e["metodos"])
        if n == self._atual:
            self.cb_metodo.setCurrentText(metodo_do_modelo(self._m))
        self.lb_nota.setText(f"<b>{e['titulo']}</b> — {e['nota']}")

    def norma(self) -> str:
        ns = self.normas() if hasattr(self, "bt_ok") else []
        it = self.lista.currentItem()
        cur = it.data(Qt.UserRole) if it else self._atual
        return cur if cur in ns or len(ns) != 1 else ns[0]

    def metodo(self) -> str:
        return self.cb_metodo.currentText()

    def escolher(self, norma: str, metodo: str | None = None):
        """Marca só esta norma (testes e atalhos)."""
        from PySide6.QtCore import QItemSelectionModel
        self.lista.clearSelection()
        for i in range(self.lista.count()):
            if self.lista.item(i).data(Qt.UserRole) == norma:
                self.lista.setCurrentRow(i, QItemSelectionModel.Select)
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
    """Comparação entre normas, simples: o resultado numa faixa colorida, um resumo por norma e a razão de cada barra
    (cor = passa / não passa). O texto completo (bases, médias, avisos) fica no botão Mostrar detalhes."""

    VERDE, VERMELHO, LARANJA = "#2e7d32", "#c62828", "#e65100"
    FUNDO_OK, FUNDO_FALHA = "#e8f5e9", "#ffebee"

    def __init__(self, pai, resultado: dict):
        super().__init__(pai)
        self.setWindowTitle("Comparação entre normas")
        normas = list(resultado["normas"])
        tab = resultado["tabela"]
        v = QVBoxLayout(self)
        # 1) resultado em uma frase
        rp = [x for x in tab if x["situacao"] == "reprovada"]
        dv = [x for x in tab if x["situacao"] == "diverge"]
        if rp:
            cor, txt = self.VERMELHO, f"✖  REPROVADA — {len(rp)} barra(s) não passam em nenhuma norma"
        elif dv:
            cor, txt = self.LARANJA, f"⚠  DEPENDE DA NORMA — {len(dv)} barra(s) passam numa norma e não em outra"
        else:
            cor, txt = self.VERDE, "✔  APROVADA por todas as normas comparadas"
        self.lb_resultado = QLabel(txt)
        self.lb_resultado.setStyleSheet(f"background:{cor};color:white;font-size:13pt;font-weight:bold;"
                                        "padding:10px;border-radius:4px")
        v.addWidget(self.lb_resultado)
        maior = {n: max(resultado["normas"][n]["barras"].items(), key=lambda kv: kv[1]["razao"], default=None)
                 for n in normas}
        maior = {n: x for n, x in maior.items() if x}
        if maior:
            n_gov = max(maior, key=lambda n: maior[n][1]["razao"])
            lb = QLabel(f"Norma mais restritiva: <b>{n_gov}</b> — maior razão "
                        f"<b>{self._num(maior[n_gov][1]['razao'])}</b> na barra {maior[n_gov][0]}")
            v.addWidget(lb)
        # 2) resumo por norma
        v.addWidget(self._titulo("Resumo por norma"))
        cab = ["Norma", "Maior razão", "Na barra", "Barras acima de 1,0"]
        self.resumo = QTableWidget(len(normas), len(cab))
        self.resumo.setHorizontalHeaderLabels(cab)
        self.resumo.verticalHeader().hide()
        for i, n in enumerate(normas):
            r = resultado["normas"][n]
            falhas = sum(1 for b in r["barras"].values() if b["razao"] > 1.0)
            mx = maior.get(n)
            vals = [n + (f" ({r.get('metodo')})" if r.get("metodo") else ""),
                    self._num(mx[1]["razao"]) if mx else "–", str(mx[0]) if mx else "–", str(falhas)]
            for k, x in enumerate(vals):
                it = self._item(x)
                if k == 1 and mx:
                    self._colorir(it, mx[1]["razao"])
                    it.setToolTip(f"{mx[1].get('combo', '')}, {mx[1].get('eq', '')}")
                if k == 3 and falhas:
                    it.setForeground(QColor(self.VERMELHO))
                self.resumo.setItem(i, k, it)
        self._ajustar(self.resumo)
        v.addWidget(self.resumo)
        # 3) por barra
        v.addWidget(self._titulo("Razão por barra (verde passa, vermelho não passa; negrito = a que governa)"))
        cab = ["Barra", "Seção"] + normas
        self.tabela = QTableWidget(len(tab), len(cab))
        self.tabela.setHorizontalHeaderLabels(cab)
        self.tabela.verticalHeader().hide()
        for i, x in enumerate(sorted(tab, key=lambda x: -max(x["razoes"].values()))):
            self.tabela.setItem(i, 0, self._item(str(x["barra"])))
            self.tabela.setItem(i, 1, self._item(x["secao"]))
            for k, n in enumerate(normas):
                if n not in x["razoes"]:
                    self.tabela.setItem(i, 2 + k, self._item("–"))
                    continue
                it = self._item(self._num(x["razoes"][n]))
                self._colorir(it, x["razoes"][n])
                it.setToolTip(f"{x['combo'][n]}, {x['eq'][n]}")
                if n == x["governa"]:
                    fo = it.font()
                    fo.setBold(True)
                    it.setFont(fo)
                self.tabela.setItem(i, 2 + k, it)
        self.tabela.resizeColumnsToContents()
        v.addWidget(self.tabela, 1)
        # 4) detalhes (texto completo) só no botão
        self.texto = QTextEdit()
        self.texto.setReadOnly(True)
        self.texto.setPlainText(chr(10).join(resultado["parecer"]))
        self.texto.setVisible(False)
        v.addWidget(self.texto, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        self.bt_detalhes = bb.addButton("Mostrar detalhes ▸", QDialogButtonBox.ActionRole)
        self.bt_detalhes.setToolTip("Texto completo: combinações de cada norma, médias entre normas, bases e avisos")
        self.bt_detalhes.clicked.connect(lambda: self.mostrar_detalhes(not self.texto.isVisible()))
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.resize(760, 520)

    def mostrar_detalhes(self, sim: bool):
        self.texto.setVisible(sim)
        self.bt_detalhes.setText("Esconder detalhes ▾" if sim else "Mostrar detalhes ▸")
        if sim and self.height() < 760:
            self.resize(max(self.width(), 900), 760)

    @staticmethod
    def _num(x) -> str:
        return f"{x:.3f}".replace(".", ",")

    @staticmethod
    def _item(txt) -> QTableWidgetItem:
        it = QTableWidgetItem(txt)
        it.setFlags(it.flags() & ~Qt.ItemIsEditable)
        it.setTextAlignment(Qt.AlignCenter)
        return it

    def _colorir(self, it, razao):
        ok = razao <= 1.0
        it.setBackground(QColor(self.FUNDO_OK if ok else self.FUNDO_FALHA))
        it.setForeground(QColor(self.VERDE if ok else self.VERMELHO))

    @staticmethod
    def _titulo(txt) -> QLabel:
        lb = QLabel(txt)
        lb.setStyleSheet("font-weight:bold;margin-top:6px")
        return lb

    @staticmethod
    def _ajustar(t: QTableWidget):
        t.resizeColumnsToContents()
        t.horizontalHeader().setStretchLastSection(True)
        h = t.horizontalHeader().height() + sum(t.rowHeight(i) for i in range(t.rowCount())) + 4
        t.setFixedHeight(min(h, 220))
