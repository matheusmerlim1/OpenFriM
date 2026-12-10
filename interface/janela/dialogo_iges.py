"""Diálogo de importação de IGES: grupos de linhas → perfis."""
from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QLabel,
    QListWidget, QListWidgetItem, QVBoxLayout)


class DialogoIGES(QDialog):
    """Esboços do IGES (marcar os membros estruturais), perfil e tolerância de ligação."""

    def __init__(self, pai, nome, grupos, linhas, perfis, perfil_atual):
        super().__init__(pai)
        self.setWindowTitle(f"Importar linhas — {nome}")
        self.resize(560, 520)
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Esboços do arquivo, na ordem da árvore do SOLIDWORKS. Marque os que são eixos de "
                           "barras (membros estruturais); guarda-corpo, gradeado, chapas e arestas ficam de fora."))
        self.lista = QListWidget()
        for k, g in enumerate(grupos or [{"nome": f"Todas as linhas — {len(linhas)}", "linhas": []}]):
            it = QListWidgetItem(g["nome"])
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if (k == 0 or not grupos) else Qt.Unchecked)
            self.lista.addItem(it)
        v.addWidget(self.lista)
        f = QFormLayout()
        self.cb_perfil = QComboBox()
        self.cb_perfil.setEditable(True)
        self.cb_perfil.addItems(perfis)
        self.cb_perfil.completer().setFilterMode(Qt.MatchContains)
        self.cb_perfil.setCurrentText(perfil_atual or "W150X29.8")
        self.sp_tol = QDoubleSpinBox()
        self.sp_tol.setRange(0.1, 500)
        self.sp_tol.setValue(30)
        self.sp_tol.setSuffix(" mm")
        self.sp_tol.setToolTip("Pontas mais próximas que isto viram o mesmo nó; ponta a esta distância do vão de outra "
                               "barra a parte (ligação em T). Desenhos com perfis por face/topo precisam de mais.")
        f.addRow("Perfil das barras", self.cb_perfil)
        f.addRow("Tolerância de ligação", self.sp_tol)
        v.addLayout(f)
        from interface.pt import botoes
        bt = botoes(QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel))
        bt.accepted.connect(self.accept)
        bt.rejected.connect(self.reject)
        v.addWidget(bt)

    def resultado(self):
        marcados = [k for k in range(self.lista.count()) if self.lista.item(k).checkState() == Qt.Checked]
        return marcados, self.cb_perfil.currentText().strip(), self.sp_tol.value()
