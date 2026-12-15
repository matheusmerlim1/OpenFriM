"""Caixa numérica em mm que entende unidade digitada ("2m" → 2000 mm) — nucleo.unidades_texto."""
from __future__ import annotations

from PySide6.QtGui import QValidator
from PySide6.QtWidgets import QDoubleSpinBox

from nucleo.unidades_texto import comprimento_mm


class SpinComprimento(QDoubleSpinBox):
    """QDoubleSpinBox com sufixo " mm" que aceita "2m", "250cm", "1m+250", "6in"…"""

    def _limpo(self, t: str) -> str:
        t = t.strip()
        pre, suf = self.prefix().strip(), self.suffix().strip()
        if pre and t.startswith(pre):
            t = t[len(pre):].strip()
        if suf and t.endswith(suf):
            resto = t[: -len(suf)].strip()
            try:                                  # "2m mm" → "2m"; "2 mm" → "2"
                comprimento_mm(resto)
                t = resto
            except ValueError:
                pass
        return t

    def validate(self, texto, pos):
        try:
            v = comprimento_mm(self._limpo(texto))
            ok = self.minimum() <= v <= self.maximum()
            return (QValidator.Acceptable if ok else QValidator.Intermediate), texto, pos
        except ValueError:
            return QValidator.Intermediate, texto, pos

    def valueFromText(self, texto: str) -> float:
        try:
            return comprimento_mm(self._limpo(texto))
        except ValueError:
            return self.value()
