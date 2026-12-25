"""Diálogos curtos da aba 4 Concreto: Material concreto (classe fck e agregado → Eci, Ecs pela NBR 6118 8.2.8, com
a prévia dos valores) e Norma de concreto (NBR 6118:2023, ACI 318-19 — gravada no modelo e no .$2k)."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit

from interface.numero_tela import milhar, num, sig
from nucleo.concreto import materiais as MA
from nucleo.concreto.normas import NORMAS, norma_do_modelo


def _botoes(d: QDialog, f: QFormLayout):
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.accepted.connect(d.accept)
    bb.rejected.connect(d.reject)
    f.addRow(bb)
    from interface.dica_campos import instalar
    instalar(d)


class DialogoMaterialConcreto(QDialog):
    def __init__(self, pai, m, nome: str | None = None):
        super().__init__(pai)
        self.m = m
        self.setWindowTitle("Material concreto")
        f = QFormLayout(self)
        atual = m.materiais.get(nome or "") or {}
        self.cb_fck = QComboBox()
        for c in MA.CLASSES:
            self.cb_fck.addItem(f"C{c} (fck = {c} MPa)", float(c))
        k = self.cb_fck.findData(float(atual.get("fck", 30)))
        self.cb_fck.setCurrentIndex(k if k >= 0 else 2)
        f.addRow("Classe (fck)", self.cb_fck)
        self.cb_ag = QComboBox()
        for rot, a in MA.AGREGADOS.items():
            self.cb_ag.addItem(f"{rot} (αE = {sig(a)})", a)
        k = self.cb_ag.findData(float(atual.get("alfaE", 1.0)))
        self.cb_ag.setCurrentIndex(k if k >= 0 else 1)
        f.addRow("Agregado (αE)", self.cb_ag)
        self.ed_nome = QLineEdit(nome or "")
        self.ed_nome.setPlaceholderText("automático (C30, C40…)")
        f.addRow("Nome do material", self.ed_nome)
        self.lb = QLabel()
        self.lb.setWordWrap(True)
        f.addRow(self.lb)
        self.cb_fck.currentIndexChanged.connect(self._previa)
        self.cb_ag.currentIndexChanged.connect(self._previa)
        _botoes(self, f)
        self._previa()

    def fck(self) -> float:
        return float(self.cb_fck.currentData())

    def _previa(self):
        fck, a = self.fck(), float(self.cb_ag.currentData())
        # separador do idioma; o de milhar trocado por espaço apagava também a vírgula de ν (UX A12)
        self.lb.setText(f"Eci = {milhar(MA.eci(fck, a))} MPa · Ecs = {milhar(MA.ecs(fck, a))} MPa "
                        f"(módulo da análise) · fctm = {num(MA.fctm(fck), 2)} MPa · γ = 25 kN/m³ · "
                        "ν = 0,2")

    def aplicar(self) -> str:
        nome = MA.garantir_concreto(self.m, self.fck(), float(self.cb_ag.currentData()),
                                    self.ed_nome.text().strip() or None)
        for aco in MA.ACOS:
            MA.garantir_armadura(self.m, aco)
        return nome


class DialogoNormaConcreto(QDialog):
    def __init__(self, pai, m):
        super().__init__(pai)
        self.setWindowTitle("Norma de concreto")
        f = QFormLayout(self)
        self.cb = QComboBox()
        self.cb.addItems(list(NORMAS))
        self.cb.setCurrentText(norma_do_modelo(m))
        f.addRow("Norma de concreto", self.cb)
        lb = QLabel("Pilares (flexão composta oblíqua), vigas (flexão e cortante) e lajes (Wood–Armer) seguem a "
                    "norma escolhida. Fica gravada no modelo e no arquivo .$2k.")
        lb.setWordWrap(True)
        f.addRow(lb)
        _botoes(self, f)

    def norma(self) -> str:
        return self.cb.currentText()
