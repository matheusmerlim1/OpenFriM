"""Dica de cada análise no combo (item da lista e o próprio combo mostram o que é e quando usar)."""
from __future__ import annotations

from PySide6.QtCore import Qt

from nucleo.analises_info import dica


def aplicar(cb):
    """Põe a dica em cada item (chave em itemData) e mantém a do combo igual à da análise escolhida."""
    for i in range(cb.count()):
        cb.setItemData(i, dica(cb.itemData(i)), Qt.ToolTipRole)

    def _atual(_=None):
        cb.setToolTip(dica(cb.currentData()) or "Tipo de análise")
    cb.currentIndexChanged.connect(_atual)
    _atual()
    return cb
