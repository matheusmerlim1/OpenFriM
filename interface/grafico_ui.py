"""Diálogo Opções do gráfico (como o do SOLIDWORKS Simulation): unidades, números, legenda e escala da deformada."""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QGroupBox, QHBoxLayout, QLabel, QRadioButton, QSpinBox, QVBoxLayout)

from nucleo.grafico import LEGENDA, NOME_GRANDEZA, UNIDADES, OpcoesGrafico


class DialogoGrafico(QDialog):
    def __init__(self, pai, opc: OpcoesGrafico, faixa_atual: tuple[float, float] | None = None, unidade_atual=""):
        super().__init__(pai)
        self.setWindowTitle("Opções do gráfico")
        self.opc = replace(opc)
        v = QVBoxLayout(self)
        # unidades
        g = QGroupBox("Unidades")
        f = QFormLayout(g)
        self.cb_un = {}
        for gr in UNIDADES:
            cb = QComboBox()
            cb.addItems(list(UNIDADES[gr]))
            cb.setCurrentText(opc.unidade(gr))
            self.cb_un[gr] = cb
            f.addRow(NOME_GRANDEZA[gr], cb)
        v.addWidget(g)
        # números
        g = QGroupBox("Números")
        f = QFormLayout(g)
        self.sp_dec = QSpinBox()
        self.sp_dec.setRange(0, 8)
        self.sp_dec.setValue(int(opc.decimais))
        self.cb_formato = QComboBox()
        self.cb_formato.addItems(["Fixo (12,35)", "Científico (1,24e+01)"])
        self.cb_formato.setCurrentIndex(1 if opc.cientifico else 0)
        self.lb_exemplo = QLabel()
        f.addRow("Casas decimais", self.sp_dec)
        f.addRow("Formato", self.cb_formato)
        f.addRow("Exemplo", self.lb_exemplo)
        v.addWidget(g)
        # legenda
        g = QGroupBox("Legenda (escala de cores)")
        gl = QVBoxLayout(g)
        self.rb_auto = QRadioButton("Automática (do menor ao maior valor do resultado)")
        self.rb_def = QRadioButton("Definida:")
        (self.rb_auto if opc.auto else self.rb_def).setChecked(True)
        gl.addWidget(self.rb_auto)
        h = QHBoxLayout()
        h.addWidget(self.rb_def)
        self.sp_min, self.sp_max = QDoubleSpinBox(), QDoubleSpinBox()
        for s, val in ((self.sp_min, opc.vmin), (self.sp_max, opc.vmax)):
            s.setRange(-1e12, 1e12)
            s.setDecimals(4)
            s.setValue(val)
        h.addWidget(QLabel("de"))
        h.addWidget(self.sp_min, 1)
        h.addWidget(QLabel("até"))
        h.addWidget(self.sp_max, 1)
        gl.addLayout(h)
        if faixa_atual:
            lb = QLabel(f"Resultado na tela: de {opc.texto(faixa_atual[0])} até {opc.texto(faixa_atual[1])} "
                        f"{unidade_atual}".strip())
            lb.setStyleSheet("color:#666")
            gl.addWidget(lb)
        fl = QFormLayout()
        self.cb_cores = QComboBox()
        self.cb_cores.addItem("Contínuas", 0)
        for n in (4, 6, 8, 10, 12, 16, 20):
            self.cb_cores.addItem(f"{n} faixas", n)
        i = self.cb_cores.findData(int(opc.n_cores))
        self.cb_cores.setCurrentIndex(max(i, 0))
        self.cb_leg = QComboBox()
        self.cb_leg.addItems(list(LEGENDA))
        self.cb_leg.setCurrentText(opc.legenda)
        fl.addRow("Cores", self.cb_cores)
        fl.addRow("Tamanho da legenda", self.cb_leg)
        from nucleo.grafico import ESPESSURA_MAX, ESPESSURA_MIN
        self.sp_esp = QSpinBox()
        self.sp_esp.setRange(ESPESSURA_MIN, ESPESSURA_MAX)
        self.sp_esp.setSingleStep(25)
        self.sp_esp.setSuffix(" %")
        self.sp_esp.setValue(int(opc.espessura))
        self.sp_esp.setToolTip("Barra de cores da legenda: menos = mais magra, mais = mais gorda (100 % = padrão). "
                               "Vale para todos os resultados")
        fl.addRow("Espessura da barra de cores", self.sp_esp)
        gl.addLayout(fl)
        v.addWidget(g)
        # deformada
        g = QGroupBox("Forma deformada")
        h = QHBoxLayout(g)
        self.ck_esc_auto = QCheckBox("Escala automática")
        self.ck_esc_auto.setChecked(opc.escala_auto)
        self.sp_escala = QDoubleSpinBox()
        self.sp_escala.setRange(0, 1e6)
        self.sp_escala.setDecimals(1)
        self.sp_escala.setSuffix(" ×")
        self.sp_escala.setValue(opc.escala)
        h.addWidget(self.ck_esc_auto)
        h.addWidget(QLabel("Escala"))
        h.addWidget(self.sp_escala, 1)
        v.addWidget(g)
        self.lb_erro = QLabel()
        self.lb_erro.setStyleSheet("color:#c62828")
        v.addWidget(self.lb_erro)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel | QDialogButtonBox.RestoreDefaults)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        bb.button(QDialogButtonBox.RestoreDefaults).setText("Padrão")
        bb.button(QDialogButtonBox.RestoreDefaults).clicked.connect(self.padrao)
        v.addWidget(bb)
        for w in (self.sp_dec, self.cb_formato):
            (w.valueChanged if isinstance(w, QSpinBox) else w.currentIndexChanged).connect(lambda *_: self._atualizar())
        self.rb_auto.toggled.connect(lambda *_: self._atualizar())
        self.ck_esc_auto.toggled.connect(lambda *_: self._atualizar())
        self._atualizar()

    def opcoes(self) -> OpcoesGrafico:
        """As do diálogo sobre as originais (mantém estilos de cada resultado e flecha admissível — 14/dez: o OK
        voltava tudo isso ao padrão)."""
        esp = self.sp_esp.value() if hasattr(self, "sp_esp") else int(self.opc.espessura)
        estilos = {k: replace(self.opc.estilo(k), espessura=esp) for k in self.opc.estilos}
        return replace(self.opc, espessura=esp, estilos=estilos, un_desloc=self.cb_un["desloc"].currentText(), un_forca=self.cb_un["forca"].currentText(),
                             un_momento=self.cb_un["momento"].currentText(),
                             un_tensao=self.cb_un["tensao"].currentText(),
                             un_comprimento=self.cb_un["comprimento"].currentText(), decimais=self.sp_dec.value(),
                             cientifico=self.cb_formato.currentIndex() == 1, auto=self.rb_auto.isChecked(),
                             vmin=self.sp_min.value(), vmax=self.sp_max.value(),
                             n_cores=int(self.cb_cores.currentData()), legenda=self.cb_leg.currentText(),
                             escala_auto=self.ck_esc_auto.isChecked(), escala=self.sp_escala.value())

    def _atualizar(self):
        o = self.opcoes()
        self.lb_exemplo.setText(o.texto(12.3456))
        for s in (self.sp_min, self.sp_max):
            s.setEnabled(not o.auto)
        self.sp_escala.setEnabled(not o.escala_auto)

    def padrao(self):
        d = OpcoesGrafico()
        for gr, cb in self.cb_un.items():
            cb.setCurrentText(d.unidade(gr))
        self.sp_dec.setValue(d.decimais)
        self.cb_formato.setCurrentIndex(0)
        self.rb_auto.setChecked(True)
        self.sp_min.setValue(d.vmin)
        self.sp_max.setValue(d.vmax)
        self.cb_cores.setCurrentIndex(0)
        self.cb_leg.setCurrentText(d.legenda)
        self.ck_esc_auto.setChecked(d.escala_auto)
        self.sp_escala.setValue(d.escala)

    def _ok(self):
        o = self.opcoes()
        try:
            o.validar()
        except ValueError as ex:
            self.lb_erro.setText(str(ex))
            return
        self.opc = o
        self.accept()
