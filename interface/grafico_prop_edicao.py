"""Edição do painel Propriedades do gráfico (interface/grafico_prop.PainelGrafico): modo da escala, deformada,
habilitar campos, painel estreito, cores, estilo da tela, prévia a cada mudança e "Aplicar a todos" (rodada 54 de
organização: saiu de grafico_prop.py, que chegava a 363 linhas — mesmo texto)."""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractSpinBox, QCheckBox, QColorDialog, QFormLayout, QLabel, QPushButton,
                               QSizePolicy)


class PainelGraficoEdicaoMixin:
    """Métodos de edição do PainelGrafico (usa os campos montados no __init__ dele)."""

    # ---- edição --------------------------------------------------------------------------------------------
    def _modo(self) -> str:
        return next(k for k, r in self.rb.items() if r.isChecked())

    def _def_escolhida(self, _=None):
        k = self.cb_def.currentData()
        if isinstance(k, float) and not self._carregando:
            self.sp_def.blockSignals(True)
            self.sp_def.setValue(k)
            self.sp_def.blockSignals(False)
        self._editou()

    def _habilitar(self):
        m = self._modo()
        for s in (self.sp_min, self.sp_max):
            s.setEnabled(m == "definida")
        self.sp_pct.setEnabled(m == "limite")
        defo = self.vista == "Deformada"
        self.sp_div.setEnabled(m in ("limite", "fator") and defo)
        self.sp_L.setEnabled(m in ("limite", "fator") and defo)
        self.sp_def.setEnabled(self.cb_def.currentData() == "def")
        self.lb_limite.setText(self.ref_limite(self.vista, self.opc.estilo(self.vista))
                               if m in ("limite", "fator") else "")

    def _compactar(self):
        """Painel estreito (como o PropertyManager): nada força largura — antes o texto da direita ficava cortado."""
        from PySide6.QtWidgets import QComboBox as _C
        for w in self.findChildren(_C):
            w.setSizeAdjustPolicy(_C.AdjustToMinimumContentsLengthWithIcon)
            w.setMinimumContentsLength(6)
            w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        for w in self.findChildren(QAbstractSpinBox):      # faixa ±1e12 dava 250 px de largura mínima
            w.setMinimumWidth(50)
            w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        for w in self.findChildren(QLabel):
            if w is not self.lb_titulo:
                w.setWordWrap(True)
        for w in self.findChildren(QPushButton):
            w.setMinimumWidth(40)
            w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        for r in self.rb.values():
            r.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        for c in self.findChildren(QCheckBox):                # texto longo não força a largura do painel
            c.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            c.setMinimumWidth(40)
        for f in self.findChildren(QFormLayout):
            f.setRowWrapPolicy(QFormLayout.WrapAllRows)        # rótulo em cima do campo (PropertyManager)
            f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.lb_titulo.setWordWrap(True)
        self.lb_titulo.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(0)

    def _cor(self, qual: str, cor: str, emitir=True):
        self._cores_sel[qual] = cor
        b = self.bt_cor[qual]
        b.setText(cor or "(tema)")
        b.setStyleSheet(f"background:{cor}; color:{'white' if cor and QColor(cor).lightness() < 128 else 'black'}"
                        if cor else "")
        if emitir:
            self._editou()

    def _escolher_cor(self, qual: str = "texto"):
        c = QColorDialog.getColor(QColor(self._cores_sel[qual] or "#000000"), self,
                                  "Cor dos valores" if qual == "texto" else "Cor da legenda")
        if c.isValid():
            self._cor(qual, c.name())

    def estilo_tela(self):
        e = self.opc.estilo(self.vista)
        return replace(e, modo=self._modo(), vmin=self.sp_min.value(), vmax=self.sp_max.value(),
                       pct=self.sp_pct.value(), fonte=self.cb_fonte.currentText(), tam_fonte=self.sp_tam.value(),
                       cor_texto=self._cores_sel["texto"], cor_legenda=self._cores_sel["legenda"],
                       mapa=self.cb_mapa.currentData(), n_cores=int(self.cb_cores.currentData()),
                       legenda=self.cb_leg.currentText(), maxmin=self.ck_maxmin.isChecked(),
                       rotulos_fora=self.ck_fora.isChecked(), espessura=self.sp_esp.value())

    def _editou(self, *_):
        if self._carregando:
            return
        d = self.cb_def.currentData()
        try:
            o = replace(self.opc, escala_auto=d == "auto",
                        escala=self.sp_def.value() if d in ("def", "auto") else float(d),
                        flecha_div=self.sp_div.value(), flecha_L=self.sp_L.value())
            o = o.com_estilo(self.vista, self.estilo_tela())
            o.validar()
        except ValueError as ex:
            self.lb_erro.setText(str(ex))
            return
        self.lb_erro.setText("")
        self.opc = o
        self.mudou.emit(o)                      # redesenha antes: o texto do limite vem do desenho
        self._habilitar()

    def aplicar_a_todos(self):
        self._editou()
        self.opc = self.opc.aplicar_a_todos(self.vista, self.vistas)
        self.lb_erro.setText("")
        self.lb_titulo.setText(f"<b>{self.vista}</b> — aplicado a {len(self.vistas)} resultado(s)")
        self.mudou.emit(self.opc)
