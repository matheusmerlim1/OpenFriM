"""Cota com unidade digitada (pedido de 15/dez): "2m" na caixa Modificar = 2000 mm."""
import os

import pytest

from nucleo.unidades_texto import comprimento_mm

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.mark.parametrize("txt, mm", [("2m", 2000), ("2 m", 2000), ("2,5m", 2500), ("2.5 M", 2500), ("250cm", 2500),
                                     ("1500", 1500), ("1500mm", 1500), ("1m+250", 1250), ("1m 30cm", 1300),
                                     ("2m-10", 1990), ("6in", 152.4), ('6"', 152.4), ("2ft", 609.6),
                                     ("1ft 6in", 457.2), ("-0,5m", -500)])
def test_comprimento_com_unidade(txt, mm):
    assert comprimento_mm(txt) == pytest.approx(mm)


@pytest.mark.parametrize("txt", ["", "abc", "2x", "m", "2m3"])
def test_texto_que_nao_e_comprimento(txt):
    with pytest.raises(ValueError):
        comprimento_mm(txt)


def test_caixa_modificar_entende_2m():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from interface.esboco_dialogos import DialogoModificar
    d = DialogoModificar(None, "Comprimento", 1800.0)
    le = d.sp.lineEdit()
    le.selectAll()
    le.insert("2m")                                          # o usuário digita por cima do valor
    d.sp.interpretText()
    assert d.valor() == pytest.approx(2000)
    le.selectAll()
    le.insert("2,5 m")
    d.sp.interpretText()
    assert d.valor() == pytest.approx(2500)
    d.close()
