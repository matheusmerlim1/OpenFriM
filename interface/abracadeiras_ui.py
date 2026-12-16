"""Diálogo das abraçadeiras do andaime (EN 12811-1:2003 com a errata do CEN, 10.3.3.5 e Anexo C; tubos pela equação (9)
do 10.3.3.2): combinações características, classe da abraçadeira (Tabela C.1) e coeficientes parciais γF e γM."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QLabel,
                               QListWidget, QListWidgetItem, QVBoxLayout)

from nucleo import abracadeiras as AB


def _coef(v: float) -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setRange(1.0, 3.0)
    s.setDecimals(2)
    s.setSingleStep(0.05)
    s.setValue(v)
    return s


class DialogoAbracadeiras(QDialog):
    def __init__(self, pai, combos: list[str], n_abracadeiras: int, modo: str = "todas"):
        super().__init__(pai)
        self.setWindowTitle("Abraçadeiras — " + AB.NORMA)
        self.resize(460, 480)
        v = QVBoxLayout(self)
        ajuda = QLabel(
            f"{n_abracadeiras} abraçadeira(s) nos cruzamentos dos tubos (Andaime / Contraventamento): ortogonal (RA) "
            "nas travessas e longarinas, giratória (SW) nas diagonais. Cada uma é verificada ao escorregamento ao "
            "longo dos dois tubos, arrancamento, momento cruciforme e de rotação (Tabela C.1) e, na ortogonal, pela "
            "interação (10) do item 10.3.3.5 (com a errata do CEN: 2·MB,d). Os tubos são verificados junto pela "
            "equação (9) do 10.3.3.2 (seção; a flambagem fica com a AISC E3). Marque as combinações de cargas "
            "CARACTERÍSTICAS (sem fatores): o programa multiplica por γF.")
        ajuda.setWordWrap(True)
        v.addWidget(ajuda)
        v.addWidget(QLabel("Combinações (cargas características):"))
        self.lista = QListWidget()
        for c in combos:
            it = QListWidgetItem(c)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked)
            self.lista.addItem(it)
        v.addWidget(self.lista, 1)
        f = QFormLayout()
        self.cb_classe = QComboBox()
        for k, t in AB.CLASSES.items():
            self.cb_classe.addItem(t, k)
        self.sp_gf = _coef(AB.GAMA_F)
        self.sp_gf.setToolTip("10.3.2.1: 1,5 para cargas permanentes e variáveis no ELU (use 1,0 se as combinações "
                              "marcadas já estiverem majoradas)")
        self.sp_gm = _coef(AB.GAMA_M)
        self.sp_gm.setToolTip("10.3.2.2: 1,1 para componentes de aço ou alumínio")
        from interface.janela.abracadeiras import MODOS_ABRAC
        self.cb_mostrar = QComboBox()
        for k, t in MODOS_ABRAC.items():
            if k != "nenhum":
                self.cb_mostrar.addItem(t, k)
        self.cb_mostrar.setCurrentIndex(max(0, self.cb_mostrar.findData(modo)))
        self.cb_mostrar.setToolTip("O que aparece na vista depois de verificar (dá para trocar na seta do botão)")
        f.addRow("Mostrar", self.cb_mostrar)
        f.addRow("Classe da abraçadeira", self.cb_classe)
        f.addRow("γF (ações)", self.sp_gf)
        f.addRow("γM (resistência)", self.sp_gm)
        v.addLayout(f)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Verificar")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def combos(self) -> list[str]:
        return [self.lista.item(i).text() for i in range(self.lista.count())
                if self.lista.item(i).checkState() == Qt.Checked]

    def marcar(self, nomes: list[str]):
        for i in range(self.lista.count()):
            it = self.lista.item(i)
            it.setCheckState(Qt.Checked if it.text() in nomes else Qt.Unchecked)

    def parametros(self) -> dict:
        return {"combos": self.combos(), "classe": self.cb_classe.currentData(), "gama_f": self.sp_gf.value(),
                "gama_m": self.sp_gm.value(), "mostrar": self.cb_mostrar.currentData()}
