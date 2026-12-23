"""Janela Diagnóstico da análise (pedido de 18/dez): depois de rodar (F5) e verificar (F6), o botão "Diagnóstico"
(aba 7 Resultados) mostra em português claro o maior esforço e onde, o que falha e por qual verificação, os apoios
com as maiores reações e o que fazer (nucleo.diagnostico). A tabela lista cada item que não passa; clicar numa
linha seleciona a barra na vista 3D e "Detalhes da verificação…" abre as parcelas da razão dela
(interface.janela.detalhes_verif); "Corrigir…" (ou o duplo clique na linha) abre o Membro estrutural da barra para
trocar o perfil (interface/janela/ir_para_correcao.py, 23/dez)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton,
                               QSplitter, QTableWidget, QTableWidgetItem, QTextBrowser, QVBoxLayout)

from nucleo import diagnostico as DG
from nucleo import diagnostico_texto as DT

COLUNAS = ["Tipo", "Onde", "Razão", "Combinação", "Por que falha", "O que fazer", "Corrigir"]


class DialogoDiagnostico(QDialog):
    """Texto do diagnóstico (em cima) e a tabela dos itens que falham (embaixo)."""

    def __init__(self, pai):
        super().__init__(pai)
        self.setWindowTitle("Diagnóstico da análise — o que falha e o que fazer")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        self.resize(1000, 760)
        self.janela, self.diag = pai, None
        v = QVBoxLayout(self)
        self.lb = QLabel()
        self.lb.setWordWrap(True)
        self.txt = QTextBrowser()
        self.txt.setOpenExternalLinks(False)
        self.tab = QTableWidget(0, len(COLUNAS))
        self.tab.setHorizontalHeaderLabels(COLUNAS)
        self.tab.verticalHeader().setVisible(False)
        self.tab.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tab.setSelectionBehavior(QTableWidget.SelectRows)
        self.tab.setSelectionMode(QTableWidget.SingleSelection)
        self.tab.currentCellChanged.connect(lambda lin, *_: self._selecionar(lin))
        self.tab.cellDoubleClicked.connect(lambda lin, _c: self.corrigir(lin))
        sp = QSplitter(Qt.Vertical)
        sp.addWidget(self.txt)
        sp.addWidget(self.tab)
        sp.setSizes([430, 260])
        self.bt_det = QPushButton("Detalhes da verificação…")
        self.bt_det.setToolTip("Parcelas da razão da barra escolhida na tabela (força normal, flexão M33 e M22)")
        self.bt_det.clicked.connect(self.detalhes)
        self.bt_copiar = QPushButton("Copiar texto")
        self.bt_copiar.clicked.connect(lambda: QApplication.clipboard().setText(DT.texto(self.diag) if self.diag else ""))
        bt = QPushButton("Fechar")
        bt.clicked.connect(self.close)
        lin = QHBoxLayout()
        for b in (self.bt_det, self.bt_copiar):
            lin.addWidget(b)
        lin.addStretch(1)
        lin.addWidget(bt)
        v.addWidget(self.lb)
        v.addWidget(sp, 1)
        v.addLayout(lin)

    def mostrar(self, diag: dict):
        """Preenche a janela com o resultado de nucleo.diagnostico.diagnosticar."""
        self.diag = diag
        n = diag["norma"] or "sem verificação pela norma"
        self.lb.setText(f"{diag['n_barras']} barras no modelo, {diag['n_verificadas']} verificadas ({n}); "
                        f"flecha limitada a L/{diag['limite_flecha']:g}.")
        self.txt.setHtml(DT.html(diag))
        fs = diag["falhas"]
        self.tab.setRowCount(len(fs))
        for i, x in enumerate(fs):
            sug = "; ".join(s["texto"] for s in x.get("sugestoes", []))
            vals = [DT.TIPOS[x["tipo"]], DT.onde(x), f"{x['razao']:.2f}".replace(".", ","), str(x["combo"]),
                    x["verificacao"], sug]
            for c, t in enumerate(vals):
                it = QTableWidgetItem(t)
                it.setToolTip(t)
                if c == 2:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    it.setForeground(QColor("#c62828"))
                self.tab.setItem(i, c, it)
            self.tab.setCellWidget(i, len(COLUNAS) - 1, self._botao_corrigir(i, x))
        self.tab.resizeColumnsToContents()
        for c in (4, 5):                                 # textos longos: largura limitada, o resto no tooltip
            self.tab.setColumnWidth(c, min(self.tab.columnWidth(c), 380))
        self.tab.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)   # a última é o botão Corrigir…
        self.tab.setVisible(bool(fs))
        self._habilitar()
        return diag

    def _item(self, lin: int | None = None) -> dict | None:
        lin = self.tab.currentRow() if lin is None else lin
        fs = (self.diag or {}).get("falhas", [])
        return fs[lin] if 0 <= lin < len(fs) else None

    def _habilitar(self):
        x = self._item()
        from interface.janela.detalhes_verif import tem_detalhes
        self.bt_det.setEnabled(bool(x and "barra" in x and tem_detalhes(self.janela, x["barra"])))

    def _selecionar(self, lin: int):
        """Clique numa linha: seleciona a barra na vista 3D (se for barra)."""
        x = self._item(lin)
        if x and "barra" in x and hasattr(self.janela, "selecionar"):
            self.janela.selecionar(x["barra"])
        self._habilitar()

    def _botao_corrigir(self, lin: int, x: dict) -> QPushButton:
        from interface.janela import ir_para_correcao as IR
        b = QPushButton("Corrigir…")
        onde = IR.destino(x)
        b.setEnabled(bool(onde))
        b.setToolTip(f"Ir para: {onde}" if onde else "")
        b.clicked.connect(lambda _=False, lin=lin: self.corrigir(lin))
        return b

    def corrigir(self, lin: int, preencher=None) -> str | None:
        """Leva à correção da falha da linha (Membro estrutural da barra; abraçadeira: a análise dela)."""
        x = self._item(lin)
        if x is None:
            return None
        from interface.janela import ir_para_correcao as IR
        self.tab.setCurrentCell(lin, 0)
        return IR.ir_para(self.janela, x, preencher)

    def detalhes(self):
        x = self._item()
        if x and "barra" in x:
            from interface.janela.detalhes_verif import abrir_detalhes
            return abrir_detalhes(self.janela, x["barra"])
        return None


def calcular(j) -> dict | None:
    """Diagnóstico das rodadas da análise mostrada na janela j (None sem projeto/sem rodada)."""
    proj = getattr(j, "proj", None)
    if proj is None or not proj.rodadas:
        return None
    analise = j.cb_analise.currentData() if hasattr(j, "cb_analise") else "1a"
    if not any(a == analise for (_, a) in proj.rodadas):
        analise = next(iter(proj.rodadas))[1]
    lim = float((j._dados_relatorio() if hasattr(j, "_dados_relatorio") else {}).get("limite_flecha", 360.0) or 360.0)
    QApplication.setOverrideCursor(Qt.WaitCursor)
    try:
        return DG.diagnosticar(proj, getattr(j, "aisc", None), getattr(j, "abrac_res", None), analise, lim)
    finally:
        QApplication.restoreOverrideCursor()


def abrir_diagnostico(j):
    """Botão Diagnóstico: calcula e mostra (ou atualiza) a janela. Sem análise: avisa."""
    diag = calcular(j)
    if diag is None:
        QMessageBox.information(j, "Diagnóstico", "Rode a análise primeiro (F5) e, para o diagnóstico das barras, "
                                "Verificar norma (F6).")
        return None
    if getattr(j, "dlg_diagnostico", None) is None:
        j.dlg_diagnostico = DialogoDiagnostico(j)
    j.dlg_diagnostico.mostrar(diag)
    j.dlg_diagnostico.show()
    j.dlg_diagnostico.raise_()
    if hasattr(j, "log"):
        j.log("Diagnóstico: " + DT.veredito(diag))
    return j.dlg_diagnostico


def acao_diagnostico(j, c) -> QAction:
    """Ação do botão da aba 7 Resultados (c = criador de ações do CommandManager: c(ícone, nome, função, dica))."""
    j.ac_diagnostico = c("diagnostico", "Diagnóstico", lambda: abrir_diagnostico(j),
                         "O que falha e o que fazer: maior esforço e onde, barras acima de 1,0 e por qual "
                         "verificação, flechas, reações e sugestões (próximo perfil que passa, travamento, "
                         "contraventamento)")
    return j.ac_diagnostico
