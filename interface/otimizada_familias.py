"""Famílias permitidas de uma variável de perfil da Análise otimizada (pedido de 29/dez: "trocar o perfil de W para
um tubo quadrado, circular…"). Lista das famílias do catálogo e das paramétricas (nucleo/otimizacao/familias),
agrupadas pelo tipo — perfil I/W/H, tubo quadrado, tubo retangular, tubo circular, cantoneira, U, T, barras —
com caixa de marcar e o nº de perfis; filtro por nome. A família do perfil atual vem marcada. OK → a faixa da
linha passa a ser a dos perfis de todas as marcadas, pela massa por metro (ou pela altura d)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QLabel, QLineEdit, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout)

from nucleo.otimizacao import familias as FM


class DialogoFamilias(QDialog):
    def __init__(self, parent, perfil: str, marcadas):
        super().__init__(parent)
        self.setWindowTitle("Famílias de perfil permitidas")
        self.resize(560, 560)
        v = QVBoxLayout(self)
        lb = QLabel(f"Perfil atual: {perfil}. Marque as famílias que podem entrar no lugar dele — os perfis de "
                    "todas as marcadas entram juntos na faixa, pela massa por metro (o atual fica no meio).")
        lb.setWordWrap(True)
        v.addWidget(lb)
        self.filtro = QLineEdit()
        self.filtro.setPlaceholderText("Filtrar (ex.: W, tubo, SHS, cantoneira)")
        self.filtro.setToolTip("Mostra só as famílias cujo nome ou tipo contém o texto")
        self.filtro.textChanged.connect(self._filtrar)
        v.addWidget(self.filtro)
        self.arvore = QTreeWidget()
        self.arvore.setHeaderLabels(["Família", "Perfis"])
        self.arvore.setColumnWidth(0, 420)
        v.addWidget(self.arvore, 1)
        marcadas = set(marcadas or ())
        self.itens: dict = {}
        grupos: dict = {}
        for f in FM.disponiveis():
            g = grupos.get(f["tipo"])
            if g is None:
                g = grupos[f["tipo"]] = QTreeWidgetItem([FM.TIPOS.get(f["tipo"], f["tipo"]), ""])
                g.setFlags(g.flags() | Qt.ItemIsAutoTristate | Qt.ItemIsUserCheckable)
                self.arvore.addTopLevelItem(g)
            it = QTreeWidgetItem([f["rotulo"], str(f["n"])])
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(0, Qt.Checked if f["chave"] in marcadas else Qt.Unchecked)
            it.setData(0, Qt.UserRole, f["chave"])
            g.addChild(it)
            self.itens[f["chave"]] = it
        for k in range(self.arvore.topLevelItemCount()):        # abre os grupos que têm marcadas
            g = self.arvore.topLevelItem(k)
            g.setExpanded(any(g.child(i).checkState(0) == Qt.Checked for i in range(g.childCount())))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        self.bb = bb
        v.addWidget(bb)

    def marcar(self, chave: str, sim: bool = True):
        self.itens[chave].setCheckState(0, Qt.Checked if sim else Qt.Unchecked)

    def escolhidas(self) -> list[str]:
        return [ch for ch, it in self.itens.items() if it.checkState(0) == Qt.Checked]

    def _filtrar(self, txt: str):
        t = txt.strip().lower()
        for k in range(self.arvore.topLevelItemCount()):
            g = self.arvore.topLevelItem(k)
            algum = False
            for i in range(g.childCount()):
                it = g.child(i)
                ok = not t or t in it.text(0).lower() or t in g.text(0).lower()
                it.setHidden(not ok)
                algum |= ok
            g.setHidden(not algum)
            g.setExpanded(bool(t) and algum)
