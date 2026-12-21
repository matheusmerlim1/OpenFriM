"""Janela "Chumbador (base em concreto)" (19/dez): aberta pelo botão do painel de fixação (Cargas e fixações › Apoio);
os dados valem para todos os nós de apoio selecionados. Tipo (pós-instalado em furo no concreto existente ou
pré-concretado), arranjo linhas × colunas e espaçamentos, diâmetro, material, embutimento hef, concreto (f'c,
fissurado, borda, espessura), Np do fabricante (pós-instalado), automático, graute e fator das reações. A verificação
(ACI 318-19 Cap. 17) sai depois da análise: tabela Chumbadores (Ctrl+T), log e rótulo na vista (nucleo/chumbadores)."""
from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QGroupBox, QHBoxLayout, QLabel, QSpinBox, QVBoxLayout)

from interface.esboco.paineis import _spin, estreitar
from nucleo import chumbadores as CH
from nucleo import chumbadores_dados as D

TITULO = "Chumbador (base em concreto)"


def _combo(itens: dict, atual) -> QComboBox:
    w = QComboBox()
    for k, t in itens.items():
        w.addItem(t, k)
    w.setCurrentIndex(max(0, w.findData(atual)))
    return w


def _inteiro(v: int) -> QSpinBox:
    w = QSpinBox()
    w.setRange(1, 10)
    w.setValue(int(v))
    return w


class DialogoChumbador(QDialog):
    """Dados do chumbador; valores() devolve o dicionário de nucleo/chumbadores (campos de D.PADRAO)."""

    def __init__(self, pai=None, dados: dict | None = None):
        super().__init__(pai)
        self.setWindowTitle(TITULO)
        d = CH.normalizar(dados)
        v = QVBoxLayout(self)
        ajuda = QLabel("Os dados valem para todos os nós de apoio selecionados. A verificação (ACI 318-19, Capítulo 17) "
                       "sai depois da análise: tabela Chumbadores (Ctrl+T), log e rótulo no apoio na vista 3D.")
        ajuda.setWordWrap(True)
        self.setMinimumWidth(860)
        v.addWidget(ajuda)
        h = QHBoxLayout()
        v.addLayout(h)
        g1 = QGroupBox("Chumbadores")
        f1 = QFormLayout(g1)
        f1.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.cb_tipo = _combo(D.TIPOS, d["tipo"])
        f1.addRow("Tipo:", self.cb_tipo)
        self.sp_linhas, self.sp_colunas = _inteiro(d["linhas"]), _inteiro(d["colunas"])
        lc = QHBoxLayout()
        lc.addWidget(self.sp_linhas)
        lc.addWidget(QLabel("linhas (em Y) ×"))
        lc.addWidget(self.sp_colunas)
        lc.addWidget(QLabel("colunas (em X)"))
        lc.addStretch(1)
        f1.addRow("Arranjo:", lc)
        self.sp_sx = _spin(0, 1e5, " mm", 1, d["sx"])
        self.sp_sy = _spin(0, 1e5, " mm", 1, d["sy"])
        f1.addRow("Espaçamento em X (sx):", self.sp_sx)
        f1.addRow("Espaçamento em Y (sy):", self.sp_sy)
        self.cb_d = _combo({k: D.texto_diametro(k) for k in D.DIAMETROS}, d["d"])
        f1.addRow("Diâmetro:", self.cb_d)
        self.cb_mat = _combo({k: t[0] for k, t in D.MATERIAIS.items()}, d["material"])
        f1.addRow("Material:", self.cb_mat)
        self.sp_hef = _spin(1, 5000, " mm", 1, d["hef"])
        f1.addRow("Embutimento efetivo hef:", self.sp_hef)
        self.ck_auto = QCheckBox("Automático: menor diâmetro e hef que passam")
        self.ck_auto.setToolTip("Testa os diâmetros da mesma família (métrica ou polegada), do menor para o maior, e "
                                "em cada um a hef a partir da digitada (pós-instalado: a partir de 5d)")
        self.ck_auto.setChecked(d["auto"])
        f1.addRow(self.ck_auto)
        self.ck_graute = QCheckBox("Graute sob a placa de base (corte do aço × 0,8)")
        self.ck_graute.setChecked(d["graute"])
        f1.addRow(self.ck_graute)
        h.addWidget(g1)
        g2 = QGroupBox("Concreto e cálculo")
        f2 = QFormLayout(g2)
        f2.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.sp_fc = _spin(10, 120, " MPa", 1, d["fc"])
        f2.addRow("f'c (fck) do concreto:", self.sp_fc)
        self.ck_fiss = QCheckBox("Concreto fissurado (a favor da segurança)")
        self.ck_fiss.setChecked(d["fissurado"])
        f2.addRow(self.ck_fiss)
        self.sp_borda = _spin(0, 1e5, " mm", 1, d["borda"] or 0.0)
        self.sp_borda.setSpecialValueText("longe de bordas")
        f2.addRow("Distância à borda ca,min:", self.sp_borda)
        self.sp_ha = _spin(0, 1e5, " mm", 1, d["ha"] or 0.0)
        self.sp_ha.setSpecialValueText("não informada")
        f2.addRow("Espessura do concreto ha:", self.sp_ha)
        self.sp_np = QDoubleSpinBox()
        self.sp_np.setRange(0, 1e4)
        self.sp_np.setDecimals(2)
        self.sp_np.setSuffix(" kN")
        self.sp_np.setSpecialValueText("não informado")
        self.sp_np.setValue(d["np"] or 0.0)
        self.sp_np.setToolTip("Resistência ao arrancamento (pullout) Np de UM chumbador, do documento do fabricante "
                              "(ETA/ESR), na condição de fissuração escolhida. Sem ele o arrancamento não é verificado.")
        f2.addRow("Np do fabricante (pós-instalado):", self.sp_np)
        self.sp_fator = QDoubleSpinBox()
        self.sp_fator.setRange(0, 3)
        self.sp_fator.setDecimals(2)
        self.sp_fator.setSpecialValueText("automático")
        self.sp_fator.setValue(d["fator"] or 0.0)
        self.sp_fator.setToolTip("Fator que leva a reação ao valor de cálculo do ACI 318. Automático: 1,6 nas "
                                 "combinações de serviço (ASD) e 1,0 nas já majoradas.")
        f2.addRow("Fator das reações:", self.sp_fator)
        h.addWidget(g2)
        for cb in (self.cb_tipo, self.cb_d, self.cb_mat):
            estreitar(cb)
        nota = QLabel(D.NOTA)
        nota.setWordWrap(True)
        nota.setStyleSheet("color: #888;")
        v.addWidget(nota)
        self.lb_aviso = QLabel("")
        self.lb_aviso.setWordWrap(True)
        self.lb_aviso.setStyleSheet("color: #b35900;")
        v.addWidget(self.lb_aviso)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        for w in (self.cb_tipo, self.cb_d, self.cb_mat):
            w.currentIndexChanged.connect(lambda *_: self._atualizar())
        for w in (self.sp_linhas, self.sp_colunas, self.sp_sx, self.sp_sy, self.sp_hef, self.sp_fc, self.sp_borda,
                  self.sp_ha, self.sp_np):
            w.valueChanged.connect(lambda *_: self._atualizar())
        self._atualizar()

    def valores(self) -> dict:
        return {"tipo": self.cb_tipo.currentData(), "linhas": self.sp_linhas.value(),
                "colunas": self.sp_colunas.value(), "sx": self.sp_sx.value(), "sy": self.sp_sy.value(),
                "d": self.cb_d.currentData(), "material": self.cb_mat.currentData(), "hef": self.sp_hef.value(),
                "fc": self.sp_fc.value(), "fissurado": self.ck_fiss.isChecked(),
                "borda": self.sp_borda.value() or None, "ha": self.sp_ha.value() or None,
                "np": self.sp_np.value() or None, "auto": self.ck_auto.isChecked(),
                "graute": self.ck_graute.isChecked(), "fator": self.sp_fator.value() or None}

    def _atualizar(self):
        """Liga o Np só no pós-instalado e mostra os avisos de geometria (mínimos da N-0134, ACI 17.9.4)."""
        self.sp_np.setEnabled(self.cb_tipo.currentData() == "pos")
        self.sp_sx.setEnabled(self.sp_colunas.value() > 1)
        self.sp_sy.setEnabled(self.sp_linhas.value() > 1)
        try:
            av = CH.avisos_geometria(CH.normalizar(self.valores()))
        except ValueError as e:
            av = [str(e)]
        self.lb_aviso.setText(("Atenção: " + "; ".join(av)) if av else "")
