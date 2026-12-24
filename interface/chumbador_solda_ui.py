"""Campos da janela do chumbador (interface/chumbador_ui) de 21/dez: solda barra–membro do ressalto (perna, comprimento,
eletrodo e nº de filetes por chumbador; nucleo/chumbadores_solda) e a opção dos mínimos da Petrobras N-0134
(nucleo/chumbadores_minimos). Separado para o chumbador_ui.py caber em 400 linhas."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QComboBox, QFormLayout, QSpinBox

from interface.esboco.paineis import _spin
from nucleo import chumbadores_solda as S


def criar(dlg, f1: QFormLayout, f2: QFormLayout, d: dict) -> None:
    """Põe na janela dlg: ck_n0134 (em f1) e sp_sb, sp_lw, cb_eletrodo, sp_filetes (em f2)."""
    dlg.ck_n0134 = QCheckBox("Aplicar mínimos da N-0134 (Petrobras)")
    dlg.ck_n0134.setChecked(bool(d.get("n0134")))
    dlg.ck_n0134.setToolTip("Desligado: mínimos de espaçamento e borda do ACI 318-19 17.9 (pré-concretado 4d e "
                            "6d com porca apertada; pós-instalado 6d). Ligado: também espaçamento ≥ 3d e 100 mm, "
                            "borda ≥ 4d e 100 mm e embutimento do pós-instalado ≥ 5d (vale o mais exigente)")
    f1.addRow(dlg.ck_n0134)
    dlg.sp_sb = _spin(1, 50, " mm", 1, d["solda_b"])
    dlg.sp_sb.setToolTip("Perna b do filete chumbador–barra (garganta efetiva 0,707·b)")
    dlg.sp_lw = _spin(10, 2000, " mm", 1, d["solda_lw"])
    dlg.sp_lw.setToolTip("Comprimento Lw de cada filete, ao longo do chumbador")
    dlg.cb_eletrodo = QComboBox()
    for k, (t, _) in S.ELETRODOS.items():
        dlg.cb_eletrodo.addItem(t, k)
    dlg.cb_eletrodo.setCurrentIndex(max(0, dlg.cb_eletrodo.findData(d["solda_eletrodo"])))
    dlg.sp_filetes = QSpinBox()
    dlg.sp_filetes.setRange(1, 4)
    dlg.sp_filetes.setValue(int(d["solda_linhas"]))
    dlg.sp_filetes.setToolTip("Filetes por chumbador: em geral 2, um de cada lado da linha de contato com a barra")
    f2.addRow("Solda: perna b:", dlg.sp_sb)
    f2.addRow("Solda: comprimento Lw:", dlg.sp_lw)
    f2.addRow("Solda: eletrodo:", dlg.cb_eletrodo)
    f2.addRow("Solda: filetes por chumbador:", dlg.sp_filetes)


def widgets(dlg) -> tuple:
    """Campos da solda (visíveis só no ressalto e na laje)."""
    return dlg.sp_sb, dlg.sp_lw, dlg.cb_eletrodo, dlg.sp_filetes


def conectar(dlg, func) -> None:
    dlg.ck_n0134.toggled.connect(lambda *_: func())
    for w in (dlg.sp_sb, dlg.sp_lw, dlg.sp_filetes):
        w.valueChanged.connect(lambda *_: func())
    dlg.cb_eletrodo.currentIndexChanged.connect(lambda *_: func())


def valores(dlg) -> dict:
    return {"n0134": dlg.ck_n0134.isChecked(), "solda_b": dlg.sp_sb.value(), "solda_lw": dlg.sp_lw.value(),
            "solda_eletrodo": dlg.cb_eletrodo.currentData(), "solda_linhas": dlg.sp_filetes.value()}
