"""Janela Referência (aba 6): tópicos à esquerda (como o programa calcula, combinações, cada norma) e o texto com as
equações e o passo a passo à direita. Atualiza com o modelo e a verificação mais recentes ao trocar de tópico."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QListWidget, QPushButton, QSplitter, QTextBrowser,
                               QVBoxLayout)

from nucleo.referencia import html_topico, topicos


class JanelaReferencia(QDialog):
    def __init__(self, pai, fonte_dados):
        """fonte_dados() → (proj, aisc): lido a cada troca de tópico (o modelo e a verificação podem ter mudado)."""
        super().__init__(pai)
        self.setWindowTitle("Referência — normas, fatores de carga e passo a passo")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        self.resize(1000, 720)
        self.fonte_dados = fonte_dados
        self.lista = QListWidget()
        self.lista.addItems(topicos())
        self.texto = QTextBrowser()
        self.texto.setOpenExternalLinks(False)
        sp = QSplitter()
        sp.addWidget(self.lista)
        sp.addWidget(self.texto)
        sp.setSizes([220, 780])
        bt_salvar = QPushButton("Salvar HTML…")
        bt_salvar.clicked.connect(self.salvar)
        bt_fechar = QPushButton("Fechar")
        bt_fechar.clicked.connect(self.close)
        lin = QHBoxLayout()
        lin.addStretch(1)
        lin.addWidget(bt_salvar)
        lin.addWidget(bt_fechar)
        lay = QVBoxLayout(self)
        lay.addWidget(sp, 1)
        lay.addLayout(lin)
        self.lista.currentTextChanged.connect(self._mostrar)

    def mostrar(self, topico: str):
        k = topicos().index(topico) if topico in topicos() else 0
        if self.lista.currentRow() == k:
            self._mostrar(topico)
        else:
            self.lista.setCurrentRow(k)

    def _mostrar(self, topico: str):
        if not topico:
            return
        proj, aisc = self.fonte_dados()
        self.html = html_topico(topico, proj, aisc)
        self.texto.setHtml(self.html)

    def salvar(self, arq: str | None = None):
        if not arq:
            arq, _ = QFileDialog.getSaveFileName(self, "Salvar referência", self.lista.currentItem().text() + ".html",
                                                 "HTML (*.html)")
        if arq:
            with open(arq, "w", encoding="utf-8") as fh:
                fh.write(self.html)
        return arq


class JanelaBarra(QDialog):
    """Passo a passo da verificação de uma barra (como o Steel Stress Check Information do SAP2000)."""

    def __init__(self, pai):
        super().__init__(pai)
        self.setWindowTitle("Passo a passo da verificação")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        self.resize(900, 760)
        self.texto = QTextBrowser()
        bt_salvar = QPushButton("Salvar HTML…")
        bt_salvar.clicked.connect(lambda: self.salvar())
        bt_fechar = QPushButton("Fechar")
        bt_fechar.clicked.connect(self.close)
        lin = QHBoxLayout()
        lin.addStretch(1)
        lin.addWidget(bt_salvar)
        lin.addWidget(bt_fechar)
        lay = QVBoxLayout(self)
        lay.addWidget(self.texto, 1)
        lay.addLayout(lin)
        self.html = ""
        self.barra = None

    def mostrar(self, proj, f: int, r: dict):
        from nucleo.referencia import html_barra
        self.barra = f
        self.setWindowTitle(f"Passo a passo da verificação — barra {f}")
        self.html = html_barra(proj, f, r)
        self.texto.setHtml(self.html)

    def salvar(self, arq: str | None = None):
        if not arq:
            arq, _ = QFileDialog.getSaveFileName(self, "Salvar passo a passo", f"barra_{self.barra}.html",
                                                 "HTML (*.html)")
        if arq:
            with open(arq, "w", encoding="utf-8") as fh:
                fh.write(self.html)
        return arq
