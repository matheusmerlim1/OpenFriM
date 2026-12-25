"""Laje de concreto (aba 4 Concreto): diálogo para criar a laje sobre as barras selecionadas (contornos fechados),
sobre um esboço (ex. retângulo desenhado na aba Esboço) ou transformar uma chapa existente; espessura, concreto,
casca fina/espessa, malha, cobrimento, uso (espessura mínima) e a armadura por direção e face (Ø c/ s). E a janela de
resultados (Verificar lajes) com a barra de razão de cada laje enchendo animada (vermelha acima de 1)."""
from __future__ import annotations

import copy
import math

from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QVBoxLayout,
                               QWidget)

from interface.concreto_avisos import BarraRazao, PainelAvisos
from interface.concreto_campos import bitola, numero
from interface.numero_tela import num
from nucleo.concreto import armadura as AR, lajes as LJ, materiais as MA
from nucleo.concreto.normas import nbr6118


class DialogoLaje(QDialog):
    def __init__(self, pai, m, barras=(), chapa: dict | None = None):
        super().__init__(pai)
        self.m, self.barras, self.chapa = m, list(barras), chapa
        self.setWindowTitle("Laje de concreto")
        lj = copy.deepcopy((chapa or {}).get("laje") or LJ.padrao())
        v = QVBoxLayout(self)
        f = QFormLayout()
        v.addLayout(f)
        self.cb_origem = QComboBox()
        if chapa is not None:
            self.cb_origem.addItem(f"Chapa existente: {chapa['nome']}", ("chapa", chapa["nome"]))
        else:
            if self.barras:
                self.cb_origem.addItem(f"Barras selecionadas ({len(self.barras)})", ("barras", None))
            from nucleo.esboco_modelo import esbocos as ES
            for nome in ES.nomes(getattr(m, "esboco", None) or {}):
                self.cb_origem.addItem(f"Esboço {nome}", ("esboco", nome))
        f.addRow("Contorno", self.cb_origem)
        self.sp_h = numero((chapa or {}).get("espessura", 120), 50, 1000)
        f.addRow("Espessura h", self.sp_h)
        self.cb_conc = QComboBox()
        self.cb_conc.addItems(MA.concretos(m))
        if chapa and chapa.get("material") in MA.concretos(m):
            self.cb_conc.setCurrentText(chapa["material"])
        f.addRow("Concreto", self.cb_conc)
        self.cb_tipo = QComboBox()
        self.cb_tipo.addItems(["Espessa (Shell-Thick)", "Fina (Shell-Thin)"])
        self.cb_tipo.setCurrentIndex(1 if lj.get("fina") else 0)
        f.addRow("Tipo de casca", self.cb_tipo)
        self.sp_malha = numero((chapa or {}).get("malha", 0) or 0, 0, 5000, passo=50)
        f.addRow("Tamanho da malha", self.sp_malha)
        self.sp_cob = numero(lj.get("cobrimento", 25), 10, 100)
        f.addRow("Cobrimento inferior", self.sp_cob)
        self.cb_uso = QComboBox()
        self.cb_uso.addItems(list(nbr6118.LAJE_MIN))
        self.cb_uso.setCurrentText(lj.get("uso", "Piso (sem balanço)"))
        f.addRow("Uso (espessura mínima)", self.cb_uso)
        self.cb_aco = QComboBox()
        self.cb_aco.addItems(list(MA.ACOS))
        self.cb_aco.setCurrentText(lj.get("aco", "CA-50"))
        f.addRow("Aço das barras", self.cb_aco)
        self.arm = {}
        for k, rot, _ in LJ.CHAVES:
            d, s = (lj.get("armadura") or {}).get(k, [0, 0])
            lin = QWidget()
            h = QHBoxLayout(lin)
            h.setContentsMargins(0, 0, 0, 0)
            cd, cs = bitola(d, vazio=True), numero(s or 150, 50, 500, passo=10)
            h.addWidget(cd)
            h.addWidget(QLabel("c/"))
            h.addWidget(cs)
            self.arm[k] = (cd, cs)
            f.addRow(rot, lin)
            cd.currentIndexChanged.connect(self.atualizar)
            cs.valueChanged.connect(self.atualizar)
        for w in (self.sp_h, self.sp_cob):
            w.valueChanged.connect(self.atualizar)
        for w in (self.cb_conc, self.cb_uso, self.cb_aco):
            w.currentIndexChanged.connect(self.atualizar)
        self.lb = QLabel()
        self.lb.setWordWrap(True)
        v.addWidget(self.lb)
        self.avisos = PainelAvisos()
        v.addWidget(self.avisos)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        from interface.dica_campos import instalar
        instalar(self)
        self.atualizar()

    def laje(self) -> dict:
        return {"armadura": {k: [float(cd.currentData()), float(cs.value())] for k, (cd, cs) in self.arm.items()},
                "cobrimento": self.sp_cob.value(), "uso": self.cb_uso.currentText(),
                "fina": self.cb_tipo.currentIndex() == 1, "aco": self.cb_aco.currentText()}

    def atualizar(self, *_):
        if not hasattr(self, "avisos") or not self.cb_conc.currentText():
            return
        c = {"espessura": self.sp_h.value(), "material": self.cb_conc.currentText(), "laje": self.laje()}
        self.lb.setText(f"{LJ.legenda(c['laje'])} — peso próprio {num(25 * self.sp_h.value() / 1000, 2)} kN/m²")
        self.avisos.definir(LJ.avisos(self.m, c))

    def aplicar(self) -> dict:
        """Cria (ou atualiza) a laje no modelo e devolve a chapa."""
        tipo, nome = self.cb_origem.currentData() or (None, None)
        lj, mat = self.laje(), self.cb_conc.currentText()
        MA.garantir_armadura(self.m, lj["aco"])
        if tipo == "chapa":
            from nucleo import chapas as CH
            c = next(c for c in CH.lista(self.m.esboco) if c["nome"] == nome)
            c.update(espessura=self.sp_h.value(), material=mat, tipo="casca", malha=self.sp_malha.value(), laje=lj)
            CH.reconstruir(self.m, c["nome"])
            LJ.marcar_tipo(self.m, c)
            return c
        if tipo is None:
            raise ValueError("selecione as barras do contorno ou desenhe um esboço antes de criar a laje")
        return LJ.criar(self.m, self.sp_h.value(), mat, lj, barras=self.barras if tipo == "barras" else None,
                        esboco=nome if tipo == "esboco" else None, malha=self.sp_malha.value())


class DialogoResultadoLajes(QDialog):
    """Razão Md/MRd de cada laje (pior camada e combinação) com barra animada e os avisos de detalhamento."""

    def __init__(self, pai, res: dict):
        super().__init__(pai)
        self.setWindowTitle("Verificação das lajes (Wood–Armer)")
        v = QVBoxLayout(self)
        self.barras: dict = {}
        if not res:
            v.addWidget(QLabel("Nenhuma laje no modelo (aba 4 Concreto › Laje)."))
        for nome, r in res.items():
            cam = dict((k, rot) for k, rot, _ in LJ.CHAVES).get(r["camada"], "—")
            v.addWidget(QLabel(f"<b>{nome}</b> — {r['norma']} · pior: {cam}, combinação {r['combo'] or '—'} · "
                               f"Md = {num(r['Md'] / 1e3, 2)} kN·m/m, MRd = {num(r['MRd'] / 1e3, 2)} kN·m/m"))
            b = BarraRazao()
            b.definir(r["razao"], "∞ — sem armadura" if math.isinf(r["razao"]) else num(r["razao"]))
            self.barras[nome] = b
            v.addWidget(b)
            av = PainelAvisos()
            av.definir(r["avisos"])
            v.addWidget(av)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.resize(640, 120 + 90 * max(len(res), 1))


def descricao(c: dict) -> str:
    return f"{c['nome']}: laje h = {AR.fmt(float(c['espessura']))} mm, {c['material']} — {LJ.legenda(c['laje'])}"
