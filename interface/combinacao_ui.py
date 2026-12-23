"""Diálogo Combinação de cargas (como Define › Load Combinations do SAP2000): nome, cargas (padrões e outras
combinações) marcadas com o fator de cada uma, tipo, se entra na verificação da norma e se já é majorada (ELU) —
marca que decide o γf = 1,4 do concreto e da sapata (nucleo.combos_majoradas; balão animado ao parar o mouse)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)

from nucleo.modelador import TIPOS_COMBO, definir_combinacao, formula_combinacao


def nome_livre(m, base: str = "COMB") -> str:
    k = len(m.combos) + 1
    while f"{base}{k}" in m.combos or f"{base}{k}" in m.padroes:
        k += 1
    return f"{base}{k}"


class DialogoCombinacao(QDialog):
    """editando = nome da combinação existente (None = nova). OK grava no modelo; self.nome = nome final."""

    def __init__(self, pai, m, editando: str | None = None):
        super().__init__(pai)
        self.m, self.editando, self.nome = m, editando, None
        atual = m.combos.get(editando, {}) if editando else {}
        self.setWindowTitle(f"Combinação de cargas — {editando}" if editando else "Nova combinação de cargas")
        self.resize(560, 520)
        v = QVBoxLayout(self)
        f = QFormLayout()
        self.ed_nome = QLineEdit(editando or nome_livre(m))
        self.cb_tipo = QComboBox()
        for k, t in TIPOS_COMBO.items():
            self.cb_tipo.addItem(t, k)
        self.cb_tipo.setCurrentIndex(max(self.cb_tipo.findData(atual.get("tipo") or "Linear Add"), 0))
        self.cb_tipo.setToolTip("Só a soma linear é analisada aqui; os outros tipos ficam gravados para o SAP2000")
        self.ck_aco = QCheckBox("Entra na verificação da norma (combinação de resistência)")
        self.ck_aco.setChecked(atual.get("aco") == "Strength" if editando else True)
        f.addRow("Nome", self.ed_nome)
        f.addRow("Tipo", self.cb_tipo)
        from nucleo import combos_majoradas as CMJ
        self.ck_majorada = QCheckBox("Combinação já majorada (ELU)")
        self._mj_informada = CMJ.informada(m, editando) if editando else None
        self.ck_majorada.clicked.connect(self._mj_clicada)
        f.addRow(self.ck_aco)
        f.addRow(self.ck_majorada)
        v.addLayout(f)
        v.addWidget(QLabel("Cargas: marque as que entram e o fator de cada uma (negativo inverte o sentido)."))
        fat = dict(atual.get("casos", []))
        itens = [(p, "padrão") for p in m.padroes] + [(c, "combinação") for c in m.combos if c != editando]
        self.tab = QTableWidget(len(itens), 3)
        self.tab.setHorizontalHeaderLabels(["Carga", "Tipo", "Fator"])
        self.tab.verticalHeader().setVisible(False)
        self.tab.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.marca, self.fator = {}, {}
        for i, (p, tp) in enumerate(itens):
            it = QTableWidgetItem(p)
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if p in fat else Qt.Unchecked)
            self.tab.setItem(i, 0, it)
            t = m.padroes[p].tipo if tp == "padrão" and getattr(m.padroes[p], "tipo", "") else tp
            it2 = QTableWidgetItem(t)
            it2.setFlags(Qt.ItemIsEnabled)
            self.tab.setItem(i, 1, it2)
            sp = QDoubleSpinBox()
            sp.setRange(-100, 100)
            sp.setDecimals(3)
            sp.setSingleStep(0.1)
            sp.setValue(fat.get(p, 1.0))
            sp.valueChanged.connect(lambda *_: self._atualizar())
            self.tab.setCellWidget(i, 2, sp)
            self.marca[p], self.fator[p] = it, sp
        self.tab.itemChanged.connect(lambda *_: self._atualizar())
        v.addWidget(self.tab, 1)
        h = QHBoxLayout()
        for txt, fn in (("Marcar todas", lambda: self._marcar(True)), ("Desmarcar todas", lambda: self._marcar(False))):
            b = QPushButton(txt)
            b.clicked.connect(fn)
            h.addWidget(b)
        b = QPushButton("Sugestão da norma…")
        b.setToolTip("Preencher com uma das combinações que a norma geraria com estes carregamentos")
        b.clicked.connect(lambda: self.sugestao())
        h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        self.lb_formula = QLabel()
        self.lb_formula.setWordWrap(True)
        self.lb_formula.setStyleSheet("font-weight:bold")
        v.addWidget(self.lb_formula)
        self.lb_erro = QLabel()
        self.lb_erro.setStyleSheet("color:#c62828")
        self.lb_erro.setWordWrap(True)
        v.addWidget(self.lb_erro)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self._atualizar()
        from interface.dica_campos import instalar
        instalar(self)                                   # balão animado da caixa "já majorada"

    def _mj_clicada(self, sim: bool):
        self._mj_informada = bool(sim)                   # o usuário decidiu: os fatores não mudam mais a marca

    def casos(self) -> list[tuple[str, float]]:
        return [(p, self.fator[p].value()) for p, it in self.marca.items() if it.checkState() == Qt.Checked]

    def marcar(self, cargas: dict):
        """{carga: fator} — marca essas e desmarca as outras (testes e atalhos)."""
        for p, it in self.marca.items():
            it.setCheckState(Qt.Checked if p in cargas else Qt.Unchecked)
            if p in cargas:
                self.fator[p].setValue(cargas[p])

    def sugestao(self, preencher=None):
        """Escolhe UMA combinação sugerida pela norma e preenche as cargas/fatores (o nome fica o digitado)."""
        from interface.sugestao_combos_ui import DialogoSugestao
        d = DialogoSugestao(self, self.m, unica=True)
        ok = preencher(d) if preencher is not None else d.exec() == QDialog.Accepted
        if not ok or not d.escolhidas():
            return None
        c = d.escolhidas()[0]
        self.marcar(dict(c.casos))
        self.ck_aco.setChecked(True)
        self.lb_erro.setText(f"Preenchida com {c.nome} da {d.norma()}" + (f" — {c.descricao}" if c.descricao else "")
                             + (" (tem acréscimo de 1/3: marque-a na aba Norma)" if c.mais_um_terco else ""))
        self.lb_erro.setStyleSheet("color:#2e7d32")
        return c

    def _marcar(self, sim: bool):
        for it in self.marca.values():
            it.setCheckState(Qt.Checked if sim else Qt.Unchecked)

    def _atualizar(self):
        self.lb_formula.setText(f"{self.ed_nome.text().strip() or '?'} = {formula_combinacao(self.casos())}")
        if self._mj_informada is None:                   # sem decisão do usuário: a marca sugerida pelos fatores
            from nucleo.combos_majoradas import sugerida_casos
            self.ck_majorada.setChecked(sugerida_casos(self.m, self.casos()))
        else:
            self.ck_majorada.setChecked(self._mj_informada)

    def _ok(self):
        try:
            self.nome = definir_combinacao(self.m, self.ed_nome.text(), self.casos(), self.cb_tipo.currentData(),
                                           self.ck_aco.isChecked(), antigo=self.editando,
                                           majorada=self.ck_majorada.isChecked())
        except ValueError as e:
            self.lb_erro.setText(str(e))
            return
        self.accept()
