"""Diálogo "Cores das linhas": mesma cor por perfil, por material ou uma cor só; clique na cor de um grupo para
trocar (QColorDialog). As cores ficam gravadas no modelo (nucleo/cores_modelo.py)."""
from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QButtonGroup, QColorDialog, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPushButton,
                               QRadioButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

from nucleo import cores_modelo as CM


class DialogoCores(QDialog):
    def __init__(self, pai, m, escolher_cor=None):
        """escolher_cor(cor_atual) → '#rrggbb' | None: testes (sem abrir o QColorDialog)."""
        super().__init__(pai)
        self.m = m
        self.escolher_cor = escolher_cor
        c = CM.cores(m)
        self.copia = {"modo": c["modo"], "perfil": dict(c["perfil"]), "material": dict(c["material"]),
                      "unica": c["unica"]}
        self.setWindowTitle("Cores das linhas e perfis")
        self.resize(460, 480)
        v = QVBoxLayout(self)
        self.rb = {}
        grp = QButtonGroup(self)
        for k, t in CM.MODOS.items():
            r = QRadioButton(t)
            grp.addButton(r)
            r.toggled.connect(lambda on, k=k: on and self._modo(k))
            v.addWidget(r)
            self.rb[k] = r
        v.addWidget(QLabel("Clique na cor para trocar:"))
        self.tab = QTableWidget(0, 3)
        self.tab.setHorizontalHeaderLabels(["Grupo", "Barras", "Cor"])
        self.tab.verticalHeader().setVisible(False)
        self.tab.horizontalHeader().setStretchLastSection(True)
        v.addWidget(self.tab, 1)
        h = QHBoxLayout()
        b = QPushButton("Restaurar cores padrão")
        b.clicked.connect(self.restaurar)
        h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.aplicar)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.rb[CM.modo(m)].setChecked(True)
        self._modo(CM.modo(m))

    # ---- estado (sobre a cópia; só grava no OK) ------------------------------------------------------------------
    def modo(self) -> str:
        return self.copia["modo"]

    def mapa(self) -> dict:
        md = self.modo()
        if md == "unica":
            return {"Todas as barras": self.copia["unica"]}
        return {g: self.copia[md].get(g) or CM.cor_padrao(k) for k, g in enumerate(CM.grupos(self.m, md))}

    def _modo(self, md: str):
        self.copia["modo"] = md
        self._tabela()

    def _tabela(self):
        md = self.modo()
        mp = self.mapa()
        cont = {}
        for f in self.m.barras:
            g = CM.grupo_da_barra(self.m, f, md)
            cont[g] = cont.get(g, 0) + 1
        self.tab.setRowCount(len(mp))
        self.botoes = {}
        for i, (g, cor) in enumerate(mp.items()):
            self.tab.setItem(i, 0, QTableWidgetItem(g))
            self.tab.setItem(i, 1, QTableWidgetItem(str(cont.get(g, 0))))
            bt = QPushButton(cor)
            bt.setStyleSheet(f"background:{cor}; color:{'#000' if sum(CM.rgb(cor)) > 1.6 else '#fff'};")
            bt.clicked.connect(lambda *_, g=g: self.trocar(g))
            self.tab.setCellWidget(i, 2, bt)
            self.botoes[g] = bt
        self.tab.resizeColumnsToContents()

    def trocar(self, grupo: str, cor: str | None = None):
        atual = self.mapa()[grupo]
        if cor is None:
            if self.escolher_cor is not None:
                cor = self.escolher_cor(atual)
            else:
                q = QColorDialog.getColor(QColor(atual), self, f"Cor — {grupo}")
                cor = q.name() if q.isValid() else None
        if not cor:
            return
        md = self.modo()
        if md == "unica":
            self.copia["unica"] = cor.lower()
        else:
            self.copia[md][grupo] = cor.lower()
        self._tabela()

    def restaurar(self):
        md = self.modo()
        if md == "unica":
            self.copia["unica"] = CM.COR_UNICA
        else:
            self.copia[md] = {}
        self._tabela()

    def aplicar(self):
        c = CM.cores(self.m)
        c.update({"modo": self.copia["modo"], "perfil": self.copia["perfil"], "material": self.copia["material"],
                  "unica": self.copia["unica"]})
        self.accept()
