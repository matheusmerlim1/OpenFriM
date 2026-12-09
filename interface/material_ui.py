"""Diálogo Material (como o do SOLIDWORKS): árvore biblioteca › classe › material à esquerda, propriedades à
direita, OK aplica. Usado no Membro estrutural e no "Editar material…" da árvore do modelo."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                               QSplitter, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from nucleo import materiais as MT


def _fmt(v, dec=0, unid=""):
    if v is None:
        return "—"
    return f"{v:,.{dec}f}".replace(",", " ").replace(".", ",") + (f" {unid}" if unid else "")


class DialogoMaterial(QDialog):
    def __init__(self, pai=None, atual: str | None = None, titulo: str = "Material", bibliotecas=None):
        super().__init__(pai)
        self.setWindowTitle(titulo)
        self.resize(820, 560)
        self.escolhido: MT.Material | None = None
        self._bibs = bibliotecas if bibliotecas is not None else MT.bibliotecas()
        v = QVBoxLayout(self)
        sp = QSplitter(Qt.Horizontal)
        esq = QWidget()
        ve = QVBoxLayout(esq)
        ve.setContentsMargins(0, 0, 0, 0)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Buscar material (ex.: A572, S355, 304)")
        self.busca.textChanged.connect(self._filtrar)
        ve.addWidget(self.busca)
        self.arvore = QTreeWidget()
        self.arvore.setHeaderHidden(True)
        self.arvore.currentItemChanged.connect(lambda it, _p: self._mostrar(it))
        self.arvore.itemDoubleClicked.connect(lambda it, _c: self._ok() if self._mat(it) else None)
        ve.addWidget(self.arvore, 1)
        sp.addWidget(esq)
        dir_ = QWidget()
        vd = QVBoxLayout(dir_)
        vd.setContentsMargins(6, 0, 0, 0)
        g = QGroupBox("Propriedades")
        f = QFormLayout(g)
        self.campos = {}
        for k, rot in (("nome", "Nome"), ("classe", "Classe"), ("biblioteca", "Biblioteca"), ("norma", "Norma / descrição"),
                       ("E", "Módulo de elasticidade E"), ("nu", "Coeficiente de Poisson ν"),
                       ("gama", "Peso específico γ"), ("Fy", "Tensão de escoamento Fy"), ("Fu", "Resistência à tração Fu"),
                       ("modelo", "Nome no modelo")):
            lb = QLabel("—")
            lb.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lb.setWordWrap(True)
            f.addRow(rot, lb)
            self.campos[k] = lb
        vd.addWidget(g)
        self.lb_aviso = QLabel()
        self.lb_aviso.setWordWrap(True)
        self.lb_aviso.setStyleSheet("color: #e65100;")
        vd.addWidget(self.lb_aviso)
        vd.addStretch(1)
        sp.addWidget(dir_)
        sp.setSizes([360, 460])
        v.addWidget(sp, 1)
        self.bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        from interface.pt import botoes
        botoes(self.bb)
        self.bb.accepted.connect(self._ok)
        self.bb.rejected.connect(self.reject)
        v.addWidget(self.bb)
        self._montar()
        self.selecionar(atual)

    # ---- árvore ----------------------------------------------------------------------------------------------
    def _montar(self):
        self.arvore.clear()
        self._itens = []
        for bib, mats in self._bibs.items():
            ib = QTreeWidgetItem(self.arvore, [bib])
            classes = {}
            for mt in mats:
                ic = classes.get(mt.classe)
                if ic is None:
                    ic = classes[mt.classe] = QTreeWidgetItem(ib, [mt.classe])
                it = QTreeWidgetItem(ic, [mt.nome])
                it.setData(0, Qt.UserRole, mt)
                if not mt.estrutural:
                    it.setForeground(0, Qt.gray)
                    it.setToolTip(0, "Sem E, Fy ou Fu: não serve para a análise")
                self._itens.append(it)
            ib.setExpanded(bib == MT.PROPRIA)
            for ic in classes.values():
                ic.setExpanded(bib == MT.PROPRIA)

    @staticmethod
    def _mat(it) -> MT.Material | None:
        return it.data(0, Qt.UserRole) if it is not None else None

    def selecionar(self, nome_modelo: str | None):
        alvo = next((it for it in self._itens if nome_modelo and self._mat(it).nome_modelo == nome_modelo), None)
        if alvo is None:
            alvo = self._itens[0] if self._itens else None
        if alvo is not None:
            p = alvo.parent()
            while p is not None:
                p.setExpanded(True)
                p = p.parent()
            self.arvore.setCurrentItem(alvo)
            self.arvore.scrollToItem(alvo)

    def _filtrar(self, txt):
        txt = txt.strip().lower()
        for it in self._itens:
            mt = self._mat(it)
            alvo = f"{mt.nome} {mt.classe} {mt.norma} {mt.nome_modelo}".lower()
            it.setHidden(bool(txt) and txt not in alvo)
        for i in range(self.arvore.topLevelItemCount()):
            ib = self.arvore.topLevelItem(i)
            vis_b = False
            for j in range(ib.childCount()):
                ic = ib.child(j)
                vis = any(not ic.child(k).isHidden() for k in range(ic.childCount()))
                ic.setHidden(not vis)
                ic.setExpanded(bool(txt) and vis)
                vis_b |= vis
            ib.setHidden(not vis_b)
            ib.setExpanded(bool(txt) and vis_b or (not txt and ib.text(0) == MT.PROPRIA))

    # ---- propriedades ----------------------------------------------------------------------------------------
    def _mostrar(self, it):
        mt = self._mat(it)
        ok = mt is not None and mt.estrutural
        self.bb.button(QDialogButtonBox.Ok).setEnabled(ok)
        if mt is None:
            for lb in self.campos.values():
                lb.setText("—")
            self.lb_aviso.setText("Escolha um material na árvore.")
            return
        c = self.campos
        c["nome"].setText(f"<b>{mt.nome}</b>")
        c["classe"].setText(mt.classe)
        c["biblioteca"].setText(mt.biblioteca)
        c["norma"].setText(mt.norma or "—")
        c["E"].setText(_fmt(mt.E, 0, "MPa"))
        c["nu"].setText(_fmt(mt.nu, 2))
        c["gama"].setText(_fmt(mt.gama * 1e6 if mt.gama else None, 2, "kN/m³"))
        c["Fy"].setText(_fmt(mt.Fy, 0, "MPa"))
        c["Fu"].setText(_fmt(mt.Fu, 0, "MPa"))
        c["modelo"].setText(mt.nome_modelo)
        if not ok:
            self.lb_aviso.setText("Este material não tem E, Fy e Fu na biblioteca: não serve para a análise.")
        elif mt.biblioteca != MT.PROPRIA:
            self.lb_aviso.setText("Valores da biblioteca do SOLIDWORKS desta máquina — confira com a norma do aço.")
        else:
            self.lb_aviso.setText("")

    def _ok(self):
        mt = self._mat(self.arvore.currentItem())
        if mt is None or not mt.estrutural:
            return
        self.escolhido = mt
        self.accept()


def escolher_material(pai, atual: str | None = None, titulo: str = "Material") -> MT.Material | None:
    d = DialogoMaterial(pai, atual, titulo)
    return d.escolhido if d.exec() == QDialog.Accepted else None
