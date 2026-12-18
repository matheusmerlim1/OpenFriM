"""Editar as cargas nos nós de um padrão (pedido de 15/dez: botão direito em "Forças nos nós — 676" → editar a carga
aplicada). Tabela com todas as cargas nodais do padrão (kN e kN·m), editável, e "multiplicar todas por"."""
from __future__ import annotations

import numpy as np

from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QDoubleSpinBox, QHBoxLayout, QLabel, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout)

COLUNAS = ["Nó", "Fx (kN)", "Fy (kN)", "Fz (kN)", "Mx (kN·m)", "My (kN·m)", "Mz (kN·m)"]
ESCALA = (1e3, 1e3, 1e3, 1e6, 1e6, 1e6)          # N e N·mm (modelo) → kN e kN·m (tela)


class DialogoCargasNos(QDialog):
    """Tabela das cargas nodais do padrão; valores() devolve [(nó, F6 em N e N·mm)]."""

    def __init__(self, parent, padrao: str, nos: list):
        super().__init__(parent)
        self.setWindowTitle(f"Cargas nos nós — {padrao}")
        self.resize(720, 480)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(f"{len(nos)} carga(s) nodal(is) do padrão {padrao}. Edite os valores (zero em tudo "
                             "remove a carga do nó)."))
        self.tab = QTableWidget(len(nos), len(COLUNAS))
        self.tab.setHorizontalHeaderLabels(COLUNAS)
        for r, (j, F) in enumerate(nos):
            it = QTableWidgetItem(str(j))
            it.setFlags(it.flags() & ~it.flags().ItemIsEditable)
            self.tab.setItem(r, 0, it)
            for c, (v, e) in enumerate(zip(F, ESCALA)):
                self.tab.setItem(r, c + 1, QTableWidgetItem(f"{v / e:.6g}"))
        lay.addWidget(self.tab)
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Multiplicar todas por"))
        self.sp_fator = QDoubleSpinBox()
        self.sp_fator.setRange(-1e6, 1e6)
        self.sp_fator.setDecimals(4)
        self.sp_fator.setValue(1.0)
        linha.addWidget(self.sp_fator)
        bt = QPushButton("Aplicar fator")
        bt.clicked.connect(lambda: self.multiplicar(self.sp_fator.value()))
        linha.addWidget(bt)
        linha.addStretch()
        lay.addLayout(linha)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def multiplicar(self, f: float):
        for r in range(self.tab.rowCount()):
            for c in range(1, len(COLUNAS)):
                self.tab.item(r, c).setText(f"{self._num(r, c) * f:.6g}")

    def _num(self, r: int, c: int) -> float:
        try:
            return float(self.tab.item(r, c).text().replace(",", "."))
        except ValueError:
            return 0.0

    def valores(self) -> list:
        out = []
        for r in range(self.tab.rowCount()):
            F = np.array([self._num(r, c + 1) * e for c, e in enumerate(ESCALA)], float)   # vetor: a análise multiplica
            if any(abs(v) > 1e-12 for v in F):
                out.append((int(self.tab.item(r, 0).text()), F))
        return out


def editar(janela, p: str):
    """Abre o diálogo das cargas nodais do padrão p e aplica (com desfazer). janela.dialogo_cargas_hook(dlg) → bool
    substitui o exec (testes)."""
    if not janela.proj or p not in janela.proj.sap.padroes:
        return None
    pad = janela.proj.sap.padroes[p]
    if not pad.nos:
        janela.log(f"Padrão {p}: sem cargas nos nós para editar.")
        return None
    dlg = DialogoCargasNos(janela, p, list(pad.nos))
    gancho = getattr(janela, "dialogo_cargas_hook", None)
    ok = gancho(dlg) if gancho else dlg.exec() == QDialog.Accepted
    if not ok:
        return None
    novos = dlg.valores()
    janela.marco()
    pad.nos = novos
    janela.log(f"Padrão {p}: {len(novos)} carga(s) nos nós (editadas; antes {dlg.tab.rowCount()}).")
    janela._modelo_mudou(desenhar=False)
    janela.desenhar()
    return novos
