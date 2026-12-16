"""Botão "Valores das cargas" na barra de cima (pedido de 16/dez): liga/desliga os números das cargas junto das
setas, à parte do "Mostrar valores" dos resultados, e fica lembrado."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6 import QtWidgets  # noqa: E402

import pytest  # noqa: E402

from nucleo import modelador as M  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_botao_valores_das_cargas_na_barra_de_cima(app, tmp_path):
    from interface.app import Janela
    from testes.test_estudo import _portico
    j = Janela(fora_da_tela=True)
    try:
        a = j.ac_valores_cargas
        assert a in j.tb_principal.actions() and a.isCheckable() and a.text() == "Valores das cargas"
        m = _portico(j, tmp_path)
        viga = next(f for f, b in m.barras.items() if abs(m.juntas[b["i"]][2] - m.juntas[b["j"]][2]) < 1)
        M.carga_distribuida(m, "DEAD", viga, "Gravity", 1.5, 1.5)
        textos = []
        orig = j._rotulos
        j._rotulos = lambda pl, pts, txt, **k: (textos.extend(txt), orig(pl, pts, txt, **k))[1]
        j.cb_vista.setCurrentText("Cargas")
        j.ck_valores.setChecked(False)                 # resultados sem valores: as cargas seguem o botão próprio
        a.setChecked(True)
        textos.clear()
        j.desenhar()
        assert any("1,5 kN/m" in t for t in textos)
        a.setChecked(False)
        textos.clear()
        j.desenhar()
        assert not any("kN/m" in t for t in textos)
        assert j.cfg.value("vista/valores_cargas") == "0"
        a.setChecked(True)
        assert j.cfg.value("vista/valores_cargas") == "1"
        w = j.tb_principal.widgetForAction(a)
        assert w is None or w.sizeHint().width() >= w.fontMetrics().horizontalAdvance("Valores das cargas") * 0.5
    finally:
        j.modificado = False
        j.close()
