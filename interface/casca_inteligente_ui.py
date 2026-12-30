"""Grupo "Análise inteligente" de Configurar cascas… (casca-5, 29/dez): como fazer a análise mista (nucleo/
casca_inteligente) — Automático (barras; ligações e trechos mais tensionados em casca), Tudo casca, Tudo barra ou
Escolher partes (barras e ligações selecionadas na vista ou marcadas na lista; as partes ficam casca ou ficam barra)
— e a geometria das ligações em casca (nucleo/casca_ligacoes). "Mostrar o que vira casca" realça na vista, antes
de rodar, as barras e os nós que viram casca (o resto fica barra). Mesmo padrão dos grupos da janela."""
from __future__ import annotations

from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout)

from nucleo import casca_int_ligacoes as CIL
from nucleo import casca_inteligente as CI
from nucleo import casca_ligacoes as CL

PARTES = {"casca": "Ficam casca (o resto barra)", "barra": "Ficam barra (o resto casca)"}
GEOMETRIA = {"real": "Real (aparar / estender, soldada)", "rigida": "Corpo rígido no nó"}


def _spin(lo, hi, suf, dec, esp="") -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(dec)
    s.setSuffix(suf)
    if esp:
        s.setSpecialValueText(esp)
    return s


class GrupoInteligente(QGroupBox):
    def __init__(self, dlg):
        super().__init__("Análise inteligente (barras + cascas)")
        self.dlg = dlg
        v = QVBoxLayout(self)
        v.setSpacing(4)
        f = QGridLayout()                                  # casca-6: rótulo/campo em 2 colunas (a aba ficava com
        f.setVerticalSpacing(3)                            # 300 px e a janela com 670 px de altura mínima)
        self.cb_modo, self.cb_partes, self.cb_regra, self.cb_geo = QComboBox(), QComboBox(), QComboBox(), QComboBox()
        for cb, itens in ((self.cb_modo, CI.MODOS), (self.cb_partes, PARTES), (self.cb_regra, CL.REGRAS),
                          (self.cb_geo, GEOMETRIA)):
            for k, t in itens.items():
                cb.addItem(t, k)
        self.sp_lim = _spin(0.05, 5.0, "", 2)
        self.sp_lim.setSingleStep(0.05)
        self.sp_trecho = _spin(0.0, 1e5, " mm", 0, "automático")
        self.sp_iter = _spin(1, 5, "", 0)
        self.sp_maxlig = _spin(0, 1e5, "", 0, "todas")     # casca-6: teto de ligações em casca no automático
        linhas = ((("Modo da análise inteligente", self.cb_modo),),
                  (("Limite da razão de tensão", self.sp_lim), ("Passadas", self.sp_iter)),
                  (("Trecho da ligação em casca", self.sp_trecho), ("Máx. ligações em casca", self.sp_maxlig)),
                  (("Regra da ligação", self.cb_regra), ("Geometria da ligação", self.cb_geo)),
                  (("Partes escolhidas", self.cb_partes),))
        self.rotulos = {}
        for r, par in enumerate(linhas):
            for c, (txt, w) in enumerate(par):
                lb = QLabel(txt)
                lb.setBuddy(w)
                self.rotulos[txt] = lb
                f.addWidget(lb, r, 2 * c)
                f.addWidget(w, r, 2 * c + 1, 1, 3 if len(par) == 1 else 1)
        f.setColumnStretch(1, 1)
        f.setColumnStretch(3, 1)
        v.addLayout(f)
        h = QHBoxLayout()
        self.botoes = {}
        for txt, fn in (("+ Barras escolhidas", lambda: self.escolher("barras")),
                        ("+ Ligações escolhidas", lambda: self.escolher("juntas")),
                        ("Limpar partes", self.limpar), ("Mostrar o que vira casca", self.mostrar)):
            b = QPushButton(txt)
            b.clicked.connect(lambda _=False, fn=fn: fn())
            self.botoes[txt] = b
            h.addWidget(b)
        v.addLayout(h)

    # ---- dados ----------------------------------------------------------------------------------------------
    def recarregar(self):
        m = self.dlg.j.proj.sap
        c = CI.config(m)
        self.cb_modo.setCurrentIndex(max(0, self.cb_modo.findData(c["modo"])))
        self.sp_lim.setValue(c["limite"])
        self.sp_trecho.setValue(c["trecho"])
        self.sp_iter.setValue(c["iter"])
        self.sp_maxlig.setValue(CIL.maximo(m))
        self.cb_partes.setCurrentIndex(1 if c["partes"].get("inverso") else 0)
        self.cb_regra.setCurrentIndex(max(0, self.cb_regra.findData(CL._regra(m))))
        self.cb_geo.setCurrentIndex(0 if CL.ativo(m) else 1)

    def aplicar(self, m) -> None:
        """Grava o grupo (chamado pelo ✓ Aplicar da janela)."""
        partes = dict(CI.config(m)["partes"])
        if partes:
            partes["inverso"] = self.cb_partes.currentData() == "barra"
        CI.definir(m, modo=self.cb_modo.currentData(), limite=self.sp_lim.value(), trecho=self.sp_trecho.value(),
                   iteracoes=int(self.sp_iter.value()), partes=partes)
        CIL.definir_maximo(m, int(self.sp_maxlig.value()))
        CL.definir(m, real=self.cb_geo.currentData() == "real", regra=self.cb_regra.currentData())

    # ---- ações ----------------------------------------------------------------------------------------------
    def escolher(self, tipo: str) -> int:
        """Barras (marcadas na lista ou selecionadas na vista) ou ligações (nós selecionados) → partes escolhidas."""
        m = self.dlg.j.proj.sap
        ids = self.dlg.ctrl._ids("barras" if tipo == "barras" else "nos")
        if not ids:
            self.dlg.lb_info.setText("Selecione barras ou nós na vista (ou marque barras na lista).")
            return 0
        self.dlg._marco()
        partes = dict(CI.config(m)["partes"])
        if tipo == "barras":
            b = dict(partes.get("barras") or {})
            b.update({str(f): [[0, None]] for f in ids})
            partes["barras"] = b
        else:
            partes["juntas"] = sorted(set(partes.get("juntas") or []) | {int(x) for x in ids})
        partes["inverso"] = self.cb_partes.currentData() == "barra"
        CI.definir(m, modo="manual", partes=partes)
        self.dlg._mudou(f"análise inteligente: {len(ids)} item(ns) escolhido(s)")
        return len(ids)

    def limpar(self):
        self.dlg._marco()
        CI.definir(self.dlg.j.proj.sap, partes={})
        self.dlg._mudou("análise inteligente: partes escolhidas apagadas")

    def mostrar(self) -> tuple:
        """Realça na vista as barras com trecho em casca e os nós de ligação (antes de rodar)."""
        j, m = self.dlg.j, self.dlg.j.proj.sap
        barras, nos = CI.previa(m, j.proj.combos_aco())
        j.destaque = ("conferir", tuple(sorted(nos)), tuple(sorted(barras)))
        self.dlg.lb_info.setText(f"Viram casca: {len(barras)} barra(s) (trechos) e {len(nos)} ligação(ões); o resto "
                                 "fica barra (realçado na vista).")
        if hasattr(j, "desenhar"):
            j.desenhar()
        return barras, nos
