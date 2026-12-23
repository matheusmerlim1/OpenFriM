"""Árvore › botão direito no esboço › Referências… (SOLIDWORKS: List External References): todas as referências
externas do esboço — o plano dele (se feito por referências) e cada linha convertida — com Revelar (realça a
origem na vista), Quebrar (a linha fica, comum, sem o vínculo) e Quebrar todas."""
from __future__ import annotations

from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout

from nucleo.esboco_modelo import regenerar as RG


class DialogoReferencias(QDialog):
    def __init__(self, j, esboco: str):
        super().__init__(j)
        self.j, self.esboco = j, esboco
        self.setWindowTitle(f"Referências externas — {esboco}")
        v = QVBoxLayout(self)
        self.lb = QLabel()
        self.lb.setWordWrap(True)
        v.addWidget(self.lb)
        self.lista = QListWidget()
        self.lista.setMinimumWidth(420)
        v.addWidget(self.lista, 1)
        h = QHBoxLayout()
        self.bt_revelar = QPushButton("Revelar")
        self.bt_quebrar = QPushButton("Quebrar referência")
        self.bt_todas = QPushButton("Quebrar todas")
        fechar = QPushButton("Fechar")
        for b in (self.bt_revelar, self.bt_quebrar, self.bt_todas):
            h.addWidget(b)
        h.addStretch(1)
        h.addWidget(fechar)
        v.addLayout(h)
        self.bt_revelar.clicked.connect(self.revelar)
        self.bt_quebrar.clicked.connect(lambda: self.quebrar(False))
        self.bt_todas.clicked.connect(lambda: self.quebrar(True))
        fechar.clicked.connect(self.accept)
        self.lista.currentRowChanged.connect(lambda _: self._botoes())
        self.carregar()

    def carregar(self):
        self.refs = RG.referencias_do_esboco(self.j.proj.sap, self.esboco)
        self.lista.clear()
        for r in self.refs:
            it = QListWidgetItem(("" if r["ok"] else "⚠ ") + r["texto"])
            self.lista.addItem(it)
        self.lb.setText(f"{len(self.refs)} referência(s) externa(s)." if self.refs else
                        "Este esboço não tem referências externas.")
        if self.refs:
            self.lista.setCurrentRow(0)
        self._botoes()

    def _atual(self) -> dict | None:
        k = self.lista.currentRow()
        return self.refs[k] if 0 <= k < len(self.refs) else None

    def _botoes(self):
        r = self._atual()
        self.bt_revelar.setEnabled(bool(r and (r["tipo"] == "plano" or r["ok"])))
        self.bt_quebrar.setEnabled(r is not None)
        self.bt_todas.setEnabled(bool(self.refs))

    def revelar(self):
        r = self._atual()
        if r is None:
            return None
        esb = self.j.esb
        if r["tipo"] == "convertida":
            esb.revelar(r["origem"])
            self.j.log(f"Referência: L{r['id']} vem de L{r['origem']} (realçada na vista).")
            return r["origem"]
        self.j.destaque = ("plano", r["nome"])                    # plano: destaque da árvore/vista
        self.j.desenhar()
        return r["nome"]

    def quebrar(self, todas: bool) -> int:
        m = self.j.proj.sap
        alvo = self.refs if todas else [x for x in (self._atual(),) if x]
        if not alvo:
            return 0
        self.j.esb.marco()
        n = RG.quebrar(m, [r["id"] for r in alvo if r["tipo"] == "convertida"])
        for r in alvo:
            if r["tipo"] == "plano":
                p = next((q for q in RG._e(m)["planos"] if q.nome == r["nome"]), None)
                if p is not None and p.refs:
                    p.refs = None
                    n += 1
        self.j.esb.revelar(None)
        self.j.modificado = True
        self.j.arvore.carregar(m)
        self.j.desenhar()
        self.carregar()
        return n


def abrir(j, esboco: str, modal: bool = True) -> DialogoReferencias:
    d = DialogoReferencias(j, esboco)
    if modal:
        d.exec()
        j.esb.revelar(None)
    return d
