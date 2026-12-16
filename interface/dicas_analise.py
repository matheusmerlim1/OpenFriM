"""Dica de cada análise no combo (item da lista e o próprio combo mostram o que é e quando usar)."""
from __future__ import annotations

from PySide6.QtCore import Qt

from nucleo.analises_info import dica, dica_motor


def aplicar(cb, motor: bool = False):
    """Põe a dica em cada item (chave em itemData) e mantém a do combo igual à da análise (ou do motor, com
    motor=True) escolhida."""
    f, padrao = (dica_motor, "Motor de cálculo") if motor else (dica, "Tipo de análise")
    for i in range(cb.count()):
        cb.setItemData(i, f(cb.itemData(i)), Qt.ToolTipRole)

    def _atual(_=None):
        cb.setToolTip(f(cb.currentData()) or padrao)
    cb.currentIndexChanged.connect(_atual)
    _atual()
    return cb
