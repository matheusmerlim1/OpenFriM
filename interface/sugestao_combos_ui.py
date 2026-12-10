"""Sugestão de combinações (09/dez: "ao gerar os casos combinados adicione a opção de sugestão onde mostra como
seria os casos combinados com os carregamentos"): antes de criar, mostra cada combinação que a norma geraria com os
padrões de carga do modelo — fator de cada padrão por coluna, a fórmula, de onde veio — e cria só as marcadas.
unica=True: escolher UMA sugestão para preencher o diálogo de combinação."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QHeaderView, QLabel,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

from nucleo.modelador import formula_combinacao
from nucleo.normas import NORMAS, PARAMETROS_ROTULO, combinacoes, gerar_combinacoes, norma_do_modelo, \
    parametros_do_modelo

COM_GERADOR = [n for n, e in NORMAS.items() if not getattr(e["gerar"], "sem_gerador", False)]


def _num(x: float) -> str:
    return f"{x:g}".replace(".", ",")


class DialogoSugestao(QDialog):
    def __init__(self, pai, m, unica: bool = False):
        super().__init__(pai)
        self.m, self.unica = m, unica
        self.geracao = None
        self.setWindowTitle("Sugestão de combinação" if unica else "Sugestão de combinações pela norma")
        self.resize(1000, 620)
        v = QVBoxLayout(self)
        f = QFormLayout()
        self.cb_norma = QComboBox()
        self.cb_norma.addItems(COM_GERADOR)
        nm = norma_do_modelo(m)
        self.cb_norma.setCurrentText(nm if nm in COM_GERADOR else COM_GERADOR[0])
        f.addRow("Norma", self.cb_norma)
        self.lb_norma = QLabel()
        self.lb_norma.setWordWrap(True)
        self.lb_norma.setStyleSheet("color:#8a6d00")
        f.addRow(self.lb_norma)
        self.form_par = QFormLayout()
        f.addRow(self.form_par)
        v.addLayout(f)
        self.cb_par = {}
        v.addWidget(QLabel("<b>Como cada carregamento entra</b>"))
        self.lb_expl = QLabel()
        self.lb_expl.setWordWrap(True)
        self.lb_expl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v.addWidget(self.lb_expl)
        v.addWidget(QLabel("<b>Combinações sugeridas</b> — fator de cada padrão de carga (vazio = não entra)"))
        self.tab = QTableWidget()
        self.tab.verticalHeader().setVisible(False)
        self.tab.setEditTriggers(QTableWidget.NoEditTriggers)
        if unica:
            self.tab.setSelectionBehavior(QTableWidget.SelectRows)
            self.tab.setSelectionMode(QTableWidget.SingleSelection)
        v.addWidget(self.tab, 1)
        self.lb_avisos = QLabel()
        self.lb_avisos.setWordWrap(True)
        self.lb_avisos.setStyleSheet("color:#c62828")
        v.addWidget(self.lb_avisos)
        h = QHBoxLayout()
        if not unica:
            for txt, sim in (("Marcar todas", True), ("Desmarcar todas", False)):
                b = QPushButton(txt)
                b.clicked.connect(lambda *_, s=sim: self._marcar(s))
                h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        self.bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bb.button(QDialogButtonBox.Ok).setText("Usar esta" if unica else "Criar as marcadas")
        self.bb.accepted.connect(self._ok)
        self.bb.rejected.connect(self.reject)
        v.addWidget(self.bb)
        self.cb_norma.currentTextChanged.connect(lambda *_: self._norma())
        self._norma()

    # ---- dados --------------------------------------------------------------------------------------------------
    def norma(self) -> str:
        return self.cb_norma.currentText()

    def parametros(self) -> dict:
        return {k: cb.currentData() for k, cb in self.cb_par.items()}

    def _norma(self):
        n = self.norma()
        while self.form_par.rowCount():
            self.form_par.removeRow(0)
        self.cb_par = {}
        atuais = parametros_do_modelo(self.m, n)
        for k, ops in NORMAS[n]["parametros"].items():
            cb = QComboBox()
            for rot, val in ops.items():
                cb.addItem(rot, val)
            cb.setCurrentIndex(max(cb.findData(atuais.get(k)), 0))
            cb.currentIndexChanged.connect(lambda *_: self.atualizar())
            self.form_par.addRow(PARAMETROS_ROTULO.get(k, k), cb)
            self.cb_par[k] = cb
        nm = norma_do_modelo(self.m)
        self.lb_norma.setText("" if n == nm else
                              f"A norma do modelo é {nm}" + (" (sem gerador de combinações: o AISC 360 remete ao "
                                                             "código de obras/ASCE 7)" if nm not in COM_GERADOR else "")
                              + f" — a sugestão abaixo é pela {n}.")
        self.atualizar()

    def atualizar(self):
        n, par = self.norma(), self.parametros()
        self.geracao = gerar_combinacoes(n, self.m.padroes, **par)
        self.lb_expl.setText("<br>".join(combinacoes.explicar(n, self.m.padroes, **par)))
        pads = list(self.m.padroes)
        cols = ([] if self.unica else ["Criar"]) + ["Nome"] + pads + ["+1/3", "Fórmula", "De onde vem"]
        t = self.tab
        t.clear()
        t.setColumnCount(len(cols))
        t.setRowCount(len(self.geracao.combos))
        t.setHorizontalHeaderLabels(cols)
        o = 0 if self.unica else 1
        for i, c in enumerate(self.geracao.combos):
            if not self.unica:
                it = QTableWidgetItem()
                it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
                it.setCheckState(Qt.Checked)
                t.setItem(i, 0, it)
            existe = c.nome in self.m.combos
            nome = QTableWidgetItem(c.nome + (" (substitui)" if existe else ""))
            t.setItem(i, o, nome)
            fat = dict(c.casos)
            for j, p in enumerate(pads):
                it = QTableWidgetItem(_num(fat[p]) if p in fat else "")
                it.setTextAlignment(Qt.AlignCenter)
                t.setItem(i, o + 1 + j, it)
            t.setItem(i, o + 1 + len(pads), QTableWidgetItem("sim" if c.mais_um_terco else ""))
            t.setItem(i, o + 2 + len(pads), QTableWidgetItem(formula_combinacao(c.casos)))
            t.setItem(i, o + 3 + len(pads), QTableWidgetItem(c.descricao))
        t.resizeColumnsToContents()
        t.horizontalHeader().setSectionResizeMode(len(cols) - 1, QHeaderView.Stretch)
        self.lb_avisos.setText("<br>".join(self.geracao.avisos))
        self.bb.button(QDialogButtonBox.Ok).setEnabled(bool(self.geracao.combos))

    def _marcar(self, sim: bool):
        for i in range(self.tab.rowCount()):
            self.tab.item(i, 0).setCheckState(Qt.Checked if sim else Qt.Unchecked)

    def marcar(self, nomes):
        """Deixa marcadas só essas (testes e atalhos)."""
        for i, c in enumerate(self.geracao.combos):
            self.tab.item(i, 0).setCheckState(Qt.Checked if c.nome in nomes else Qt.Unchecked)

    def escolhidas(self) -> list:
        if self.unica:
            k = self.tab.currentRow()
            return [self.geracao.combos[k]] if 0 <= k < len(self.geracao.combos) else []
        return [c for i, c in enumerate(self.geracao.combos) if self.tab.item(i, 0).checkState() == Qt.Checked]

    def _ok(self):
        if not self.escolhidas():
            self.lb_avisos.setText("Escolha ao menos uma combinação.")
            return
        self.accept()

    def criar(self, proj_ou_modelo=None) -> list[str]:
        """Grava no modelo as combinações marcadas (as outras da norma não) e as marca para verificação."""
        from nucleo.comparacao import aplicar_combinacoes
        g = combinacoes.Geracao(combos=self.escolhidas(), avisos=list(self.geracao.avisos))
        return aplicar_combinacoes(proj_ou_modelo or self.m, g, marcar=True)
