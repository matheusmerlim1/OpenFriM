"""Espessura da barra de cores da legenda (15/dez): mais magra ou mais gorda, nas propriedades e nas opções."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from nucleo.grafico import EstiloResultado, OpcoesGrafico  # noqa: E402


def test_espessura_valida_e_vira_razao_da_barra():
    assert EstiloResultado().razao_barra() == pytest.approx(0.25)
    assert EstiloResultado(espessura=50).razao_barra() == pytest.approx(0.125)
    assert EstiloResultado(espessura=300).razao_barra() <= 0.85
    with pytest.raises(ValueError):
        EstiloResultado(espessura=10).validar()
    o = OpcoesGrafico(espessura=200)
    assert o.estilo("Deformada").espessura == 200                       # sem estilo próprio: a geral
    assert OpcoesGrafico.de_texto(o.para_texto()).espessura == 200


@pytest.fixture()
def j(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from testes.test_resultados_tensao import _balanco
    pj, rod = _balanco(tmp_path)
    w = Janela(fora_da_tela=True)
    w._carregar(pj)
    w.cb_combo.setCurrentText("C1")
    w._rodou(rod)
    yield w
    w.modificado = False
    w.close()


def _razao(j, vista="Deformada"):
    import pyvista as pv
    pl = pv.Plotter(off_screen=True)
    j.ck_legenda.setChecked(True)
    j._desenhar(pl, vista, "C1", j.rodada(), -1)
    barras = list(pl.scalar_bars.values())
    return barras[0].GetBarRatio() if barras else None


def test_opcoes_e_propriedades_mudam_a_barra_desenhada(j):
    from interface.grafico_ui import DialogoGrafico
    j.grafico = j.grafico.com_estilo("Deformada", EstiloResultado(espessura=50))
    assert _razao(j) == pytest.approx(0.125)                              # propriedades do resultado: mais magra
    d = DialogoGrafico(j, j.grafico)
    d.sp_esp.setValue(200)                                                # opções: vale para todos
    o = d.opcoes()
    assert o.espessura == 200 and o.estilo("Deformada").espessura == 200
    j.grafico = o
    assert _razao(j) == pytest.approx(0.5)
    from interface.grafico_prop import PainelGrafico
    pg = PainelGrafico()
    assert pg.sp_esp.minimum() == 25 and pg.sp_esp.maximum() == 300
