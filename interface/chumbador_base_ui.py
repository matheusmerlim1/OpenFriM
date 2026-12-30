"""Placa de base na janela do chumbador (29/dez, detalhamento item 8 — coordenador: "placa de base com 16 mm fixos"):
espessura tp, placa B × L (0 = automático: a grade + 50 mm de cada lado) e "Base sobre" (nada / bloco / sapata /
laje, nucleo/chumbadores_base). Só na ligação "placa". Bloco: os campos B × L × H e a laje do ressalto valem para o
bloco (a borda e ha saem da geometria e somem); laje: só a espessura da laje (ha = laje). O mesmo dado vai para a
verificação (nucleo/chumbadores.normalizar) e para o desenho (nucleo/detalhe/bases_desenho, lista_base)."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QFormLayout

from interface.esboco.paineis import _spin
from nucleo import chumbadores_base as BS

ROTULOS_BLOCO = {"sp_bx": ("Bloco B (em X):", "Ressalto B (em X):"), "sp_by": ("Bloco L (em Y):", "Ressalto L (em Y):"),
                 "sp_hp": ("Altura do bloco H:", "Altura do ressalto H:")}


class BaseChumbadorMixin:
    """Linhas da placa de base (parte do DialogoChumbador)."""

    def _linhas_base(self, f2: QFormLayout, d: dict):
        self.cb_base = QComboBox()
        for k, txt in BS.BASES.items():
            self.cb_base.addItem(txt, k)
        self.cb_base.setCurrentIndex(max(0, self.cb_base.findData(d.get("base_sobre") or "nada")))
        self.sp_tp = _spin(1, 200, " mm", 1, float(d.get("tp") or BS.TP_PADRAO))
        self.sp_pbx = _spin(0, 1e5, " mm", 0, float(d.get("placa_bx") or 0.0))
        self.sp_pby = _spin(0, 1e5, " mm", 0, float(d.get("placa_by") or 0.0))
        for w in (self.sp_pbx, self.sp_pby):
            w.setSpecialValueText("automático (grade + 50)")
        f2.insertRow(0, "Base sobre:", self.cb_base)
        f2.insertRow(1, "Espessura da placa de base tp:", self.sp_tp)
        f2.insertRow(2, "Placa de base B (em X):", self.sp_pbx)
        f2.insertRow(3, "Placa de base L (em Y):", self.sp_pby)
        self.cb_base.currentIndexChanged.connect(lambda *_: self._ligacao(False))
        for w in (self.sp_tp, self.sp_pbx, self.sp_pby):
            w.valueChanged.connect(lambda *_: self._atualizar())

    def _base_visivel(self, lig: str):
        """Depois de _ligacao: campos da placa só na placa; o bloco reaproveita B × L × H e a laje do ressalto."""
        f2, placa = self.f2, lig == "placa"
        for w in (self.cb_base, self.sp_tp, self.sp_pbx, self.sp_pby):
            f2.setRowVisible(w, placa)
        if not placa:
            sob = None
        else:
            sob = self.cb_base.currentData()
            bloco = sob == "bloco"
            for w in (self.sp_bx, self.sp_by, self.sp_hp):
                f2.setRowVisible(w, bloco)
            f2.setRowVisible(self.sp_laje, sob in ("bloco", "laje"))
            f2.setRowVisible(self.sp_borda, not bloco)
            f2.setRowVisible(self.sp_ha, sob in ("nada", "sapata"))
        for nome, (rb, rr) in ROTULOS_BLOCO.items():
            rot = f2.labelForField(getattr(self, nome))
            if rot is not None:
                rot.setText(rb if sob == "bloco" else rr)
        rot = f2.labelForField(self.sp_laje)
        if rot is not None and sob is not None:
            rot.setText("Laje sob o bloco:" if sob == "bloco" else "Espessura da laje:")

    def valores_base(self) -> dict:
        return {"tp": self.sp_tp.value(), "placa_bx": self.sp_pbx.value() or None,
                "placa_by": self.sp_pby.value() or None, "base_sobre": self.cb_base.currentData()}
