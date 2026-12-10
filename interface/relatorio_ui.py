"""Botão Relatório (aba 4): Word, SMath e PowerPoint com imagens da análise (pedido de 09/dez)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
                               QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit,
                               QPushButton, QVBoxLayout)

from nucleo.memoria_mc import PADRAO_DADOS
from nucleo.relatorio_analise import FORMATOS

CAMPOS_CAPA = [("numero", "Nº do documento"), ("titulo", "Título"), ("cliente", "Cliente"), ("projeto", "Projeto"),
               ("elaborado", "Elaborado"), ("verificado", "Verificado"), ("aprovado", "Aprovado"), ("revisao", "Revisão")]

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
                 formatos=("word", "smath", "pptx"), dados: dict | None = None):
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
        # memória de cálculo (Word): capa, documentos de referência, limite de flecha e verificação pela norma
        dados = {**PADRAO_DADOS, "verificar": True, **(dados or {})}
        self.gb_mc = QGroupBox("Memória de cálculo (Word) — capa e critérios")
        fm = QFormLayout(self.gb_mc)
        self.ed = {}
        for k, t in CAMPOS_CAPA:
            self.ed[k] = QLineEdit(str(dados.get(k, "")))
            fm.addRow(t + ":", self.ed[k])
        self.sp_flecha = QDoubleSpinBox()
        self.sp_flecha.setRange(50, 2000)
        self.sp_flecha.setDecimals(0)
        self.sp_flecha.setPrefix("L / ")
        self.sp_flecha.setValue(float(dados.get("limite_flecha") or 360))
        fm.addRow("Flecha admissível:", self.sp_flecha)
        self.ed_docs = QPlainTextEdit(str(dados.get("documentos", "")))
        self.ed_docs.setPlaceholderText("Documentos de referência (um por linha): desenhos, especificações…")
        self.ed_docs.setFixedHeight(60)
        fm.addRow("Documentos:", self.ed_docs)
        self.ed_intro = QPlainTextEdit(str(dados.get("introducao", "")))
        self.ed_intro.setPlaceholderText("Objetivo da memória (vazio = texto automático)")
        self.ed_intro.setFixedHeight(50)
        fm.addRow("Introdução:", self.ed_intro)
        self.ck_verificar = QCheckBox("Verificar as barras pela norma do modelo, se ainda não verificou (passo a "
                                      "passo no Word, no PowerPoint e no SMath)")
        self.ck_verificar.setChecked(bool(dados.get("verificar", True)))
        v.addWidget(self.gb_mc)
        # passo a passo da verificação (Word, PowerPoint e SMath): pior caso ou cada elemento, como no SAP2000
        from nucleo.passo_a_passo import PASSO_MODOS
        hp2 = QHBoxLayout()
        hp2.addWidget(QLabel("Passo a passo da verificação:"))
        self.cb_passo = QComboBox()
        for k, t in PASSO_MODOS.items():
            self.cb_passo.addItem(t, k)
        self.cb_passo.setCurrentIndex(max(0, self.cb_passo.findData(dados.get("passo", "pior"))))
        self.cb_passo.setToolTip("Pior caso: uma barra por seção (a de maior razão). Cada elemento: o relatório de "
                                 "todas as barras verificadas, como o relatório por elemento do SAP2000.")
        hp2.addWidget(self.cb_passo, 1)
        v.addLayout(hp2)
        v.addWidget(self.ck_verificar)
        self.ck["word"].toggled.connect(self.gb_mc.setEnabled)
        self.gb_mc.setEnabled(self.ck["word"].isChecked())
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

    def dados(self) -> dict:
        d = {k: e.text().strip() for k, e in self.ed.items()}
        d.update(limite_flecha=self.sp_flecha.value(), documentos=self.ed_docs.toPlainText().strip(),
                 introducao=self.ed_intro.toPlainText().strip(), verificar=self.ck_verificar.isChecked(),
                 passo=self.cb_passo.currentData())
        return d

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
