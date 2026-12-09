"""Botão Relatório (aba 4): Word, SMath e PowerPoint com imagens da análise (pedido de 09/dez)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QGroupBox, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout)

from nucleo.relatorio_analise import FORMATOS

VISTAS_PADRAO = ["Deformada", "Esforço M3", "Tensão normal", "Tensão de von Mises"]


def _lista(itens, marcados) -> QListWidget:
    w = QListWidget()
    for t in itens:
        it = QListWidgetItem(t)
        it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
        it.setCheckState(Qt.Checked if t in marcados else Qt.Unchecked)
        w.addItem(it)
    return w


def _marcados(w: QListWidget) -> list[str]:
    return [w.item(k).text() for k in range(w.count()) if w.item(k).checkState() == Qt.Checked]


class DialogoRelatorio(QDialog):
    def __init__(self, pai, combos: list[str], vistas: list[str], pasta: Path, nome: str,
                 formatos=("word", "smath", "pptx")):
        super().__init__(pai)
        self.setWindowTitle("Relatório da análise")
        v = QVBoxLayout(self)
        g = QGroupBox("Gerar")
        hb = QHBoxLayout(g)
        self.ck = {}
        for k, t in FORMATOS.items():
            self.ck[k] = QCheckBox(t)
            self.ck[k].setChecked(k in formatos)
            hb.addWidget(self.ck[k])
        v.addWidget(g)
        h = QHBoxLayout()
        c1 = QVBoxLayout()
        c1.addWidget(QLabel("Combinações (com análise rodada):"))
        self.lst_combos = _lista(combos, combos)
        c1.addWidget(self.lst_combos)
        c2 = QVBoxLayout()
        c2.addWidget(QLabel("Imagens (Word e PowerPoint), uma por combinação:"))
        self.lst_vistas = _lista(vistas, [x for x in VISTAS_PADRAO if x in vistas])
        c2.addWidget(self.lst_vistas)
        h.addLayout(c1)
        h.addLayout(c2)
        v.addLayout(h)
        hp = QHBoxLayout()
        hp.addWidget(QLabel("Pasta:"))
        self.ed_pasta = QLineEdit(str(pasta))
        hp.addWidget(self.ed_pasta, 1)
        bt = QPushButton("…")
        bt.clicked.connect(self._escolher)
        hp.addWidget(bt)
        hp.addWidget(QLabel("Nome:"))
        self.ed_nome = QLineEdit(nome)
        hp.addWidget(self.ed_nome)
        v.addLayout(hp)
        self.lb_erro = QLabel("")
        self.lb_erro.setStyleSheet("color: #c62828;")
        v.addWidget(self.lb_erro)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Gerar")
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def _escolher(self):
        p = QFileDialog.getExistingDirectory(self, "Pasta do relatório", self.ed_pasta.text())
        if p:
            self.ed_pasta.setText(p)

    def formatos(self) -> list[str]:
        return [k for k, c in self.ck.items() if c.isChecked()]

    def combos(self) -> list[str]:
        return _marcados(self.lst_combos)

    def vistas(self) -> list[str]:
        return _marcados(self.lst_vistas)

    def saidas(self) -> dict:
        base = Path(self.ed_pasta.text()) / (self.ed_nome.text().strip() or "relatorio")
        ext = {"word": ".docx", "smath": ".sm", "pptx": ".pptx"}
        return {k: base.with_suffix(ext[k]) for k in self.formatos()}

    def _ok(self):
        if not self.formatos():
            self.lb_erro.setText("Escolha ao menos um formato.")
        elif not self.combos():
            self.lb_erro.setText("Escolha ao menos uma combinação.")
        elif not self.ed_nome.text().strip():
            self.lb_erro.setText("Dê um nome ao arquivo.")
        else:
            self.accept()
