"""Diálogos do esboço: plano novo e cota (comprimento/ângulo)."""
from __future__ import annotations

import numpy as np
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel,
    QLineEdit, QRadioButton, QVBoxLayout)
from nucleo import esboco as S
from interface.esboco.paineis import _spin
from interface.tema import ajuda as ajuda_tema


# ---- diálogos e painéis -------------------------------------------------------------------------------------------
class DialogoPlano(QDialog):
    """Plano novo: paralelo a XY/XZ/YZ numa cota, deslocado do plano atual, ou por 3 nós."""

    def __init__(self, pai, atual: S.Plano):
        super().__init__(pai)
        self.setWindowTitle("Plano")
        self.atual = atual
        v = QVBoxLayout(self)
        self.rb = [QRadioButton(t) for t in ("Paralelo a um plano base", f"Deslocado do plano atual ({atual.nome})",
                                            "Por 3 nós do modelo")]
        self.cb_base = QComboBox()
        self.cb_base.addItems(["XY (planta)", "XZ (elevação)", "YZ (elevação lateral)"])
        self.sp_cota = self._spin()
        self.sp_desl = self._spin()
        self.e_nos = QLineEdit()
        self.e_nos.setPlaceholderText("ex.: 1, 5, 9")
        self.e_nome = QLineEdit()
        self.e_nome.setPlaceholderText("opcional")
        f = QFormLayout()
        f.addRow(self.rb[0])
        f.addRow("   Base", self.cb_base)
        f.addRow("   Cota (Z, Y ou X)", self.sp_cota)
        f.addRow(self.rb[1])
        f.addRow("   Distância", self.sp_desl)
        f.addRow(self.rb[2])
        f.addRow("   Nós", self.e_nos)
        f.addRow("Nome", self.e_nome)
        v.addLayout(f)
        self.rb[0].setChecked(True)
        from interface.pt import botoes
        bb = botoes(QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    @staticmethod
    def _spin():
        from interface.spin_unidades import SpinComprimento
        s = SpinComprimento()
        s.setRange(-1e7, 1e7)
        s.setDecimals(1)
        s.setSuffix(" mm")
        return s

    def plano(self, m) -> S.Plano:
        nome = self.e_nome.text().strip() or None
        if self.rb[0].isChecked():
            p = S.plano_base(["XY", "XZ", "YZ"][self.cb_base.currentIndex()], self.sp_cota.value())
            if nome:
                p.nome = nome
            return p
        if self.rb[1].isChecked():
            return S.plano_deslocado(self.atual, self.sp_desl.value(), nome)
        try:
            ids = [int(x) for x in self.e_nos.text().replace(";", ",").split(",") if x.strip()]
        except ValueError:
            raise ValueError("Nós: escreva 3 números separados por vírgula.") from None
        if len(ids) != 3 or any(i not in m.juntas for i in ids):
            raise ValueError("Escolha 3 nós que existem no modelo.")
        return S.plano_3_pontos(*(m.juntas[i] for i in ids), nome=nome or f"Plano pelos nós {ids[0]}-{ids[1]}-{ids[2]}")


class DialogoCota(QDialog):
    """Cota inteligente de uma linha: comprimento e ângulo (a partir do eixo u do plano ou em relação a outra linha).
    Desenha-se a linha à mão e depois se dá a medida, como no SOLIDWORKS."""

    def __init__(self, pai, m, plano: S.Plano, k: int, outras: list[int]):
        super().__init__(pai)
        self.m, self.plano, self.k = m, plano, k
        self.setWindowTitle(f"Cota inteligente — L{k + 1}")
        ln = S.esboco_do_modelo(m)["linhas"][k]
        fixa = S.ponta_fixa(m, k)
        livre = "b" if fixa == "a" else "a"
        self._abs = S.angulo_linha(plano, ln[fixa], ln[livre])
        v = QVBoxLayout(self)
        f = QFormLayout()
        self.sp_L = _spin(1.0, 1e7, " mm", 1, float(np.linalg.norm(ln["b"] - ln["a"])))
        self.ck_ang = QCheckBox("Ângulo")
        self.sp_ang = _spin(-360, 360, "°", 2, self._abs)
        self.cb_ref = QComboBox()
        self.cb_ref.addItem("eixo u do plano (horizontal do esboço)", None)
        for i in outras:
            self.cb_ref.addItem(f"linha L{i + 1}", i)
        f.addRow("Comprimento", self.sp_L)
        f.addRow(self.ck_ang, self.sp_ang)
        f.addRow("   medido a partir de", self.cb_ref)
        v.addLayout(f)
        dica = QLabel(f"A ponta ligada a outras linhas fica parada ({'início' if fixa == 'a' else 'fim'} da linha); "
                      "a outra anda e leva junto as linhas presas nela.")
        dica.setWordWrap(True)
        ajuda_tema(dica, "font-size: 8pt;")
        v.addWidget(dica)
        self.sp_ang.valueChanged.connect(lambda _: self.ck_ang.setChecked(True))
        self.cb_ref.currentIndexChanged.connect(self._ref_mudou)
        from interface.pt import botoes
        bb = botoes(QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.sp_L.setFocus()
        self.sp_L.selectAll()

    def _ref_mudou(self, _):
        r = self.cb_ref.currentData()
        self.sp_ang.blockSignals(True)
        self.sp_ang.setValue(self._abs if r is None else S.angulo_entre(self.m, self.plano, self.k, r))
        self.sp_ang.blockSignals(False)

    def valores(self) -> dict:
        return {"comprimento": self.sp_L.value(), "angulo": self.sp_ang.value() if self.ck_ang.isChecked() else None,
                "ref": self.cb_ref.currentData() if self.ck_ang.isChecked() else None}
