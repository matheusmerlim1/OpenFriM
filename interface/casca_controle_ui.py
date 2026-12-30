"""Grupo "Controle de malha" de Configurar cascas… (casca-4, 29/dez — como o Controle de malha do SOLIDWORKS
Simulation): lista dos controles (nós, barras ou furos das áreas) com o tamanho do elemento ali e a razão de
transição; adicionar pela seleção (nós/barras da vista ou do PropertyManager, ou as cascas marcadas na lista),
editar e excluir — com desfazer. A malha usa nucleo.casca_controle; "Ver malha" mostra as regiões em laranja."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QPushButton, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout)

from nucleo import casca_controle as CTL

NOMES = {"nos": "Nós", "barras": "Barras", "furos": "Furos"}


def _spin(v, lo, hi, suf, dec) -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(dec)
    s.setSuffix(suf)
    s.setValue(v)
    return s


class GrupoControle(QGroupBox):
    def __init__(self, dlg):
        super().__init__("Controle de malha (refinar na região)")
        self.dlg = dlg
        v = QVBoxLayout(self)
        self.lista = QTreeWidget()
        self.lista.setHeaderLabels(["Controle", "Itens", "Tamanho", "Razão"])
        self.lista.setRootIsDecorated(False)
        self.lista.setMaximumHeight(110)
        self.lista.itemSelectionChanged.connect(self._escolhido)
        v.addWidget(self.lista)
        f = QFormLayout()
        self.sp_tam = _spin(10.0, 0.01, 1e5, " mm", 2)
        self.sp_razao = _spin(1.5, CTL.RAZAO_MIN, 5.0, "", 2)
        self.sp_razao.setSingleStep(0.1)
        f.addRow("Tamanho no controle", self.sp_tam)
        f.addRow("Razão de transição", self.sp_razao)
        v.addLayout(f)
        h = QHBoxLayout()
        self.botoes = {}
        for txt, fn in (("+ Nós selecionados", lambda: self.adicionar("nos")),
                        ("+ Barras selecionadas", lambda: self.adicionar("barras")),
                        ("+ Furos das áreas", lambda: self.adicionar("furos")),
                        ("Atualizar controle", self.editar), ("Excluir controle", self.excluir)):
            b = QPushButton(txt)
            b.clicked.connect(lambda _=False, fn=fn: fn())
            self.botoes[txt] = b
            h.addWidget(b)
        v.addLayout(h)

    # ---- dados ----------------------------------------------------------------------------------------------
    def recarregar(self):
        m = self.dlg.j.proj.sap
        self.lista.clear()
        for k, c in enumerate(CTL.listar(m)):
            nomes = [str(m.nome_barra(i)) if c["tipo"] == "barras" else str(i) for i in c["ids"]]
            it = QTreeWidgetItem([NOMES[c["tipo"]], ", ".join(nomes[:8]) + ("…" if len(nomes) > 8 else ""),
                                  f"{c['tam']:g} mm", f"{c['razao']:g}"])
            it.setData(0, Qt.UserRole, k)
            self.lista.addTopLevelItem(it)

    def _escolhido(self):
        k = self._atual()
        if k is not None:
            c = CTL.listar(self.dlg.j.proj.sap)[k]
            self.sp_tam.setValue(c["tam"])
            self.sp_razao.setValue(c["razao"])

    def _atual(self):
        its = self.lista.selectedItems()
        return its[0].data(0, Qt.UserRole) if its else None

    def _ids(self, tipo: str) -> list:
        """Nós: os do PropertyManager ou as pontas das barras selecionadas; barras: as marcadas na lista de cascas
        ou as selecionadas na vista; furos: as áreas marcadas na lista."""
        j, m = self.dlg.j, self.dlg.j.proj.sap
        marcadas = self.dlg._escolhidos()
        if tipo == "furos":
            return [k for t, k in marcadas if t == "area" and (m.areas.get(k) or {}).get("furos")]
        barras = [k for t, k in marcadas if t == "barra"] or sorted(j.barras_realcadas())
        if tipo == "barras":
            return barras
        nos = j._nos_escolhidos() if hasattr(j, "_nos_escolhidos") else []
        return nos or sorted({m.barras[f][e] for f in barras for e in ("i", "j")})

    # ---- ações ----------------------------------------------------------------------------------------------
    def adicionar(self, tipo: str) -> int | None:
        ids = self._ids(tipo)
        if not ids:
            self.dlg.lb_info.setText({"nos": "Selecione nós (ou barras) na vista.",
                                      "barras": "Marque barras na lista ou selecione na vista.",
                                      "furos": "Marque áreas com furo na lista."}[tipo])
            return None
        self.dlg._marco()
        k = CTL.adicionar(self.dlg.j.proj.sap, tipo, ids, self.sp_tam.value(), self.sp_razao.value())
        self.dlg._mudou(f"controle de malha em {len(ids)} item(ns)")
        return k

    def editar(self) -> bool:
        k = self._atual()
        if k is None:
            return False
        self.dlg._marco()
        CTL.editar(self.dlg.j.proj.sap, k, tam=self.sp_tam.value(), razao=self.sp_razao.value())
        self.dlg._mudou("controle de malha atualizado")
        return True

    def excluir(self) -> bool:
        k = self._atual()
        if k is None:
            return False
        self.dlg._marco()
        CTL.remover(self.dlg.j.proj.sap, k)
        self.dlg._mudou("controle de malha excluído")
        return True
