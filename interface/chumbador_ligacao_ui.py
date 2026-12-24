"""Campos da ligação na janela do chumbador (interface/chumbador_ui): placa de base (quantidade, arranjo
linhas × colunas, sx, sy) e ressalto de concreto ou laje (quantidade em circunferência ou automática, raio).
Separado para o chumbador_ui.py caber em 400 linhas (rodada 18)."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLabel, QSpinBox, QWidget

from interface.esboco.paineis import _spin
from nucleo import chumbadores_geom as G

GRADES = {2: (1, 2), 4: (2, 2), 6: (2, 3), 8: (2, 4), 9: (3, 3), 12: (3, 4)}   # quantidade → linhas × colunas


def _inteiro(v: int) -> QSpinBox:
    w = QSpinBox()
    w.setRange(1, 10)
    w.setValue(int(v))
    return w


class LigacaoChumbadorMixin:
    """Linhas da placa de base e do ressalto no formulário (parte do DialogoChumbador)."""

    def _linhas_placa(self, f1: QFormLayout, d: dict):
        """Placa de base: quantidade (atalho para a grade), arranjo linhas × colunas com o total, sx e sy."""
        self.cb_qtd = QComboBox()
        self.cb_qtd.addItem("outra (linhas × colunas abaixo)", 0)
        for q, (li, co) in GRADES.items():
            self.cb_qtd.addItem(f"{q} chumbadores ({li} × {co})", q)
        q = int(d["linhas"]) * int(d["colunas"])
        self.cb_qtd.setCurrentIndex(max(0, self.cb_qtd.findData(q) if GRADES.get(q) == (d["linhas"], d["colunas"])
                                        else 0))
        f1.addRow("Quantidade:", self.cb_qtd)
        self.sp_linhas, self.sp_colunas = _inteiro(d["linhas"]), _inteiro(d["colunas"])
        lc = QHBoxLayout()
        lc.addWidget(self.sp_linhas)
        lc.addWidget(QLabel("linhas (em Y) ×"))
        lc.addWidget(self.sp_colunas)
        lc.addWidget(QLabel("colunas (em X)"))
        self.lb_total = QLabel("")
        self.lb_total.setMinimumWidth(self.lb_total.fontMetrics().horizontalAdvance("= 100 chumbadores") + 4)
        lc.addWidget(self.lb_total)
        lc.addStretch(1)
        self.w_arranjo = QWidget()
        self.w_arranjo.setLayout(lc)
        lc.setContentsMargins(0, 0, 0, 0)
        f1.addRow("Arranjo:", self.w_arranjo)
        self.sp_sx = _spin(0, 1e5, " mm", 1, d["sx"])
        self.sp_sy = _spin(0, 1e5, " mm", 1, d["sy"])
        f1.addRow("Espaçamento em X (sx):", self.sp_sx)
        f1.addRow("Espaçamento em Y (sy):", self.sp_sy)

    def _linhas_ressalto(self, f1: QFormLayout, d: dict):
        """Ressalto: quantidade em circunferência (ou automática) e o raio (automático = meia seção + d/2)."""
        self.cb_n = QComboBox()
        self.cb_n.addItem("1 chumbador (no eixo da barra)", 1)
        for q in G.QTDS:
            self.cb_n.addItem(f"{q} chumbadores em volta da barra", q)
        self.cb_n.setCurrentIndex(max(0, self.cb_n.findData(int(d["n"]))))
        f1.addRow("Quantidade:", self.cb_n)
        self.ck_nauto = QCheckBox("Quantidade automática (a menor que passa)")
        self.ck_nauto.setToolTip(f"Testa {', '.join(map(str, G.QTDS))} chumbadores, do menor para o maior")
        self.ck_nauto.setChecked(d["n_auto"])
        f1.addRow(self.ck_nauto)
        self.sp_raio = _spin(0, 1e4, " mm", 1, d["raio"] or 0.0)
        self.sp_raio.setSpecialValueText("automático (barra/2 + d/2)")
        self.sp_raio.setToolTip("Raio da circunferência dos centros dos chumbadores. Automático: meia seção da barra "
                                "que chega no apoio (tubo: Ø/2) + metade do diâmetro do chumbador — chumbador "
                                "encostado na parede, soldado nela")
        f1.addRow("Raio dos chumbadores:", self.sp_raio)
        self.sp_ang0 = _spin(-1, 359.9, "°", 1, -1.0 if d.get("ang0") is None else d["ang0"])
        self.sp_ang0.setSpecialValueText("automático (180°/n: 4 nas diagonais)")
        self.sp_ang0.setToolTip("Ângulo do 1º chumbador a partir do eixo +X, anti-horário; os outros a cada 360°/n "
                                "(0° com 4 chumbadores: 0°, 90°, 180°, 270°)")
        f1.addRow("Ângulo do 1º chumbador:", self.sp_ang0)

    def _grade(self):
        q = self.cb_qtd.currentData()
        if q:
            for sp, v in zip((self.sp_linhas, self.sp_colunas), GRADES[q]):
                sp.blockSignals(True)
                sp.setValue(v)
                sp.blockSignals(False)
        self._atualizar()
