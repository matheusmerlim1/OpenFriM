"""Rodar a análise (F5): escolher UMA OU MAIS combinações (como o "Set Load Cases to Run" do SAP2000) e gerar os casos
L1, L2, L3… = combinações das cargas criadas (pedido de 09/dez)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QHBoxLayout, QHeaderView, QLabel, QListWidget, QListWidgetItem, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout)

from nucleo import modelador as M
from nucleo.conversor_sap import combos_analisaveis
from nucleo.projeto import ANALISES_MOTOR, MOTORES, motor_disponivel, motores_instalados


def _fmt(f: float) -> str:
    return f"{f:g}".replace(".", ",")


class DialogoGerarCasos(QDialog):
    """Cria L1, L2, L3… com todas as combinações das cargas escolhidas: cada carga com o seu fator; as marcadas
    'Sempre' (peso próprio, permanentes) entram em todos os casos."""

    def __init__(self, pai, m):
        super().__init__(pai)
        self.m, self.criados = m, []
        self.setWindowTitle("Criar casos L1, L2, L3… (combinações das cargas)")
        v = QVBoxLayout(self)
        lb = QLabel("Cada caso é uma combinação das cargas abaixo. As cargas marcadas em <b>Sempre</b> entram em "
                    "todos os casos; as outras entram em todos os arranjos possíveis (uma, duas… todas juntas).")
        lb.setWordWrap(True)
        v.addWidget(lb)
        self.tab = QTableWidget(len(m.padroes), 4)
        self.tab.setHorizontalHeaderLabels(["Usar", "Carga (padrão)", "Fator", "Sempre"])
        self.tab.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tab.verticalHeader().setVisible(False)
        self.usar, self.fator, self.sempre = {}, {}, {}
        for i, (p, pad) in enumerate(m.padroes.items()):
            ck = QCheckBox()
            ck.setChecked(bool(pad.peso_proprio or pad.nos or pad.barras or pad.pontos))
            sp = QDoubleSpinBox()
            sp.setRange(-100, 100)
            sp.setDecimals(3)
            sp.setValue(1.0)
            ks = QCheckBox()
            ks.setChecked(M.tipo_padrao(pad) in ("Dead", "Super Dead") or bool(pad.peso_proprio))
            for w in (ck, sp, ks):
                w.toggled.connect(self._previa) if isinstance(w, QCheckBox) else w.valueChanged.connect(self._previa)
            self.tab.setCellWidget(i, 0, ck)
            it = QTableWidgetItem(p)
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            self.tab.setItem(i, 1, it)
            self.tab.setCellWidget(i, 2, sp)
            self.tab.setCellWidget(i, 3, ks)
            self.usar[p], self.fator[p], self.sempre[p] = ck, sp, ks
        v.addWidget(self.tab)
        self.ck_subst = QCheckBox("Substituir os casos L1, L2… que já existem")
        self.ck_subst.setChecked(True)
        v.addWidget(self.ck_subst)
        self.ck_aco = QCheckBox("Entram na verificação do aço")
        self.ck_aco.setChecked(True)
        v.addWidget(self.ck_aco)
        self.lb_previa = QLabel()
        self.lb_previa.setWordWrap(True)
        self.lb_previa.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v.addWidget(self.lb_previa)
        self.lb_erro = QLabel()
        self.lb_erro.setStyleSheet("color: #c62828;")
        v.addWidget(self.lb_erro)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Criar casos")
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.resize(560, 480)
        self._previa()

    def fatores(self) -> dict:
        return {p: self.fator[p].value() for p in self.usar if self.usar[p].isChecked()}

    def fixas(self) -> set:
        return {p for p in self.sempre if self.sempre[p].isChecked()}

    def _previa(self, *_):
        try:
            lista = M.combinacoes_das_cargas(self.fatores(), self.fixas())
        except ValueError as e:
            self.lb_previa.setText("")
            self.lb_erro.setText(str(e))
            return
        self.lb_erro.setText("" if lista else "escolha ao menos uma carga")
        linhas = [f"L{k} = {M.formula_combinacao(c)}" for k, c in enumerate(lista[:12], start=1)]
        mais = f"<br>… e mais {len(lista) - 12}" if len(lista) > 12 else ""
        self.lb_previa.setText(f"<b>{len(lista)} caso(s):</b><br>" + "<br>".join(linhas) + mais)

    def _ok(self):
        try:
            self.criados = M.gerar_casos(self.m, self.fatores(), self.fixas(), self.ck_subst.isChecked(),
                                         self.ck_aco.isChecked())
        except ValueError as e:
            self.lb_erro.setText(str(e))
            return
        self.accept()


class DialogoAnalise(QDialog):
    """Rodar: lista das combinações com caixa de marcar (várias de uma vez), análise e motor."""

    def __init__(self, pai, proj, analises: dict, analise: str, motor: str, atual: str = ""):
        super().__init__(pai)
        self.proj, self.escolhidas, self.criados = proj, [], []
        self.setWindowTitle("Análise — escolher as combinações")
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Marque as combinações (ou casos) a rodar:"))
        self.lista = QListWidget()
        v.addWidget(self.lista)
        h = QHBoxLayout()
        for txt, fn in (("Marcar todas", lambda: self._marcar(True)), ("Nenhuma", lambda: self._marcar(False))):
            b = QPushButton(txt)
            b.clicked.connect(fn)
            h.addWidget(b)
        self.bt_casos = QPushButton("Criar casos L1, L2, L3…")
        self.bt_casos.setToolTip("Gera as combinações das cargas criadas (cada carga com seu fator)")
        self.bt_casos.clicked.connect(self.gerar_casos)
        h.addWidget(self.bt_casos)
        v.addLayout(h)
        f = QFormLayout()
        self.cb_analise = QComboBox()
        for k, t in analises.items():
            self.cb_analise.addItem(t, k)
        self.cb_analise.setCurrentIndex(max(0, self.cb_analise.findData(analise)))
        from interface.dicas_analise import aplicar as _dicas
        _dicas(self.cb_analise)                                  # o que é cada análise e quando usar
        self.cb_motor = QComboBox()
        from nucleo.casca_config import modelo as _modelo, motores as _motores
        for k, nome in _motores(_modelo(proj.sap), motores_instalados()).items():   # Cascas: só o interno
            self.cb_motor.addItem(nome, k)
        self.cb_motor.setCurrentIndex(max(0, self.cb_motor.findData(motor)))
        _dicas(self.cb_motor, motor=True)                       # o que é cada motor e quando usar
        f.addRow("Análise", self.cb_analise)
        f.addRow("Motor", self.cb_motor)
        v.addLayout(f)
        self.lb_erro = QLabel()
        self.lb_erro.setStyleSheet("color: #c62828;")
        v.addWidget(self.lb_erro)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Analisar")
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.resize(460, 520)
        self.carregar({atual} if atual else set())

    def nomes(self) -> list[str]:
        m = self.proj.sap
        return combos_analisaveis(m) or list(m.padroes)

    def carregar(self, marcadas: set):
        m = self.proj.sap
        self.lista.clear()
        for nome in self.nomes():
            txt = nome + (f"   = {M.formula_combinacao(m.combos[nome]['casos'])}" if nome in m.combos else "   (padrão)")
            it = QListWidgetItem(txt)
            it.setData(Qt.UserRole, nome)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if nome in marcadas else Qt.Unchecked)
            self.lista.addItem(it)

    def marcadas(self) -> list[str]:
        return [self.lista.item(i).data(Qt.UserRole) for i in range(self.lista.count())
                if self.lista.item(i).checkState() == Qt.Checked]

    def marcar(self, nomes):
        for i in range(self.lista.count()):
            it = self.lista.item(i)
            it.setCheckState(Qt.Checked if it.data(Qt.UserRole) in set(nomes) else Qt.Unchecked)

    def _marcar(self, sim: bool):
        self.marcar(self.nomes() if sim else [])

    def gerar_casos(self, preencher=None):
        """Abre Criar casos; os criados entram na lista já marcados. preencher(diálogo) → bool: testes."""
        d = DialogoGerarCasos(self, self.proj.sap)
        ok = preencher(d) if preencher is not None else d.exec() == QDialog.Accepted
        if not ok:
            return []
        self.carregar(set(self.marcadas()) | set(d.criados))
        self.criados += d.criados
        return d.criados

    def _ok(self):
        self.escolhidas = self.marcadas()
        if not self.escolhidas:
            self.lb_erro.setText("marque ao menos uma combinação")
            return
        motor, analise = self.cb_motor.currentData(), self.cb_analise.currentData()
        if analise not in ANALISES_MOTOR[motor]:
            self.lb_erro.setText(f"{MOTORES[motor]} não faz {self.cb_analise.currentText()} — escolha outro motor")
            return
        if not motor_disponivel(motor):
            self.lb_erro.setText(f"{MOTORES[motor]} não está instalado nesta máquina (Arquivo › Configurar…)")
            return
        self.accept()
