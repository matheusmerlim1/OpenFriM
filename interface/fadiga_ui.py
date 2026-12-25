"""Diálogo da fadiga (AISC 360 Apêndice 3): espectro em blocos (combinação A ↔ B, nº de ciclos), categoria de
detalhe padrão e categorias por barra."""
from __future__ import annotations

import re

from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget, QVBoxLayout)

from interface.numero_tela import sig
from nucleo import fadiga as F

SEM_B = "— (a carga entra e sai)"


def _num(t: str) -> float:
    """'2.000.000', '2 000 000', '2e6' ou '1,5e5' → float."""
    t = t.strip().replace(" ", "")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", t):
        t = t.replace(".", "")
    return float(t.replace(",", "."))


class DialogoFadiga(QDialog):
    def __init__(self, pai, m):
        super().__init__(pai)
        self.m = m
        self.setWindowTitle("Fadiga — " + F.NORMA)
        self.resize(720, 560)
        from nucleo.conversor_sap import combos_analisaveis
        self.opcoes = combos_analisaveis(m) + [p for p in m.padroes if p not in m.combos]
        cfg = F.config(m)
        v = QVBoxLayout(self)
        v.addWidget(QLabel(
            "Faixa de tensão Δσ = |σ(A) − σ(B)| nos cantos da seção (P/A ± M3/S33 ± M2/S22), com combinações de "
            "<b>serviço</b> (sem majoração). Vários blocos: faixa equivalente (média cúbica, Miner). "
            "F_SR = 6 900·(Cf/N)^0,333 ≥ F_TH (eq. A-3-1M). Obrigatória acima de 20 000 ciclos (3.1).", wordWrap=True))
        g = QGroupBox("Espectro (blocos de carga)")
        gv = QVBoxLayout(g)
        self.tb = QTableWidget(0, 3)
        self.tb.setHorizontalHeaderLabels(["Combinação A", "Combinação B", "Ciclos na vida útil"])
        self.tb.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        gv.addWidget(self.tb)
        h = QHBoxLayout()
        for txt, fn in (("+ Bloco", lambda: self._bloco()), ("− Bloco", lambda: self.tb.removeRow(self.tb.currentRow()))):
            b = QPushButton(txt)
            b.clicked.connect(fn)
            h.addWidget(b)
        h.addStretch()
        gv.addLayout(h)
        v.addWidget(g)
        f = QFormLayout()
        self.cb_cat = QComboBox()
        for c in F.CATEGORIAS:
            cf, fth = F.CATEGORIAS[c]
            self.cb_cat.addItem(f"{c} — Cf = {sig(cf)}, F_TH = {sig(fth)} MPa", c)   # separador do idioma (UX A12)
        self.cb_cat.setCurrentIndex(list(F.CATEGORIAS).index(cfg["categoria"]))
        self.lb_ex = QLabel(wordWrap=True)
        self.cb_cat.currentIndexChanged.connect(self._exemplo)
        f.addRow("Categoria de detalhe (Tab. A-3.1):", self.cb_cat)
        f.addRow("", self.lb_ex)
        self.ed_barras = QLineEdit(self._texto_barras(cfg["barras"]))
        self.ed_barras.setPlaceholderText("ex.: 12=B; 13=C; 20=E′  (barra=categoria)")
        self.ed_barras.setToolTip("Barras com outra categoria (ligação soldada, enrijecedor, olhal…)")
        f.addRow("Outras categorias por barra:", self.ed_barras)
        v.addLayout(f)
        self.lb_erro = QLabel(styleSheet="color:#c62828", wordWrap=True)
        v.addWidget(self.lb_erro)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Verificar fadiga")
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        for a, b, n in cfg["blocos"] or [(self.opcoes[0] if self.opcoes else "", "", 2e6)]:
            self._bloco(a, b, n)
        self._exemplo()

    def _exemplo(self):
        self.lb_ex.setText("<i>Exemplos: " + F.EXEMPLOS[self.cb_cat.currentData()] + "</i>")

    def _bloco(self, a: str = "", b: str = "", n: float = 2e6):
        r = self.tb.rowCount()
        self.tb.insertRow(r)
        ca, cb = QComboBox(), QComboBox()
        ca.addItems(self.opcoes)
        cb.addItems([SEM_B] + self.opcoes)
        if a in self.opcoes:
            ca.setCurrentText(a)
        cb.setCurrentText(b if b in self.opcoes else SEM_B)
        self.tb.setCellWidget(r, 0, ca)
        self.tb.setCellWidget(r, 1, cb)
        self.tb.setCellWidget(r, 2, QLineEdit(f"{n:,.0f}".replace(",", ".")))

    def _texto_barras(self, d: dict) -> str:
        return "; ".join(f"{self.m.nome_barra(f)}={c}" for f, c in sorted(d.items()))

    def config(self) -> dict:
        """Configuração lida do diálogo (ValueError com a explicação se algo estiver errado)."""
        blocos = []
        for r in range(self.tb.rowCount()):
            a = self.tb.cellWidget(r, 0).currentText()
            b = self.tb.cellWidget(r, 1).currentText()
            try:
                n = _num(self.tb.cellWidget(r, 2).text())
            except ValueError:
                raise ValueError(f"bloco {r + 1}: nº de ciclos inválido") from None
            blocos.append((a, "" if b == SEM_B else b, n))
        nomes = {self.m.nome_barra(f): f for f in self.m.barras}
        barras = {}
        for item in self.ed_barras.text().replace(",", ";").split(";"):
            if not item.strip():
                continue
            nm, _, cat = item.partition("=")
            cat = cat.strip().upper()
            for ap in ("'", "’", "´", "`"):                   # E', E’ (Word), E´ → E′
                cat = cat.replace(ap, "′")
            if nm.strip() not in nomes or cat not in F.CATEGORIAS:
                raise ValueError(f"'{item.strip()}': use barra=categoria (categorias {', '.join(F.CATEGORIAS)})")
            barras[nomes[nm.strip()]] = cat
        cfg = {"blocos": blocos, "categoria": self.cb_cat.currentData(), "barras": barras}
        err = F.validar_blocos(self.m, blocos)
        if err:
            raise ValueError("; ".join(err))
        return cfg

    def _ok(self):
        try:
            self.cfg = self.config()
        except ValueError as e:
            self.lb_erro.setText(str(e))
            return
        self.accept()
