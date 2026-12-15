"""Filtro do resultado como no SOLIDWORKS (09/dez: "mostrar colorido apenas onde tiver uma tensão acima de tal valor
ou apenas uma região analisada")."""
import os

import numpy as np
import pytest

from interface.filtro_resultado import mascara

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_mascara_limite_barras_faixa():
    v = np.array([10.0, 50.0, 90.0, 30.0])
    barra = [1, 1, 2, 2]
    meios = np.array([[0, 0, 0], [0, 0, 1000], [0, 0, 2000], [0, 0, 3000]], float)
    assert mascara(v, barra, meios) is None
    assert mascara(v, barra, meios, limite=40).tolist() == [False, True, True, False]
    assert mascara(v, barra, meios, limite=40, modo="<=").tolist() == [True, False, False, True]
    assert mascara(v, barra, meios, barras={2}).tolist() == [False, False, True, True]
    assert mascara(v, barra, meios, eixo=2, faixa=(2500, 500)).tolist() == [False, True, True, False]
    assert mascara(v, barra, meios, limite=40, barras={2}).tolist() == [False, False, True, False]


@pytest.fixture()
def j(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from testes.test_resultados_tensao import _balanco
    pj, rod = _balanco(tmp_path)
    j = Janela(fora_da_tela=True)
    j._carregar(pj)
    j.ac_diagrama.setChecked(False)          # vem das configurações salvas do usuário: o filtro não age no diagrama
    j.cb_combo.setCurrentText("C1")
    j._rodou(rod)
    yield j
    j.modificado = False
    j.close()


def _desenho(j, vista="Tensão normal"):
    import pyvista as pv
    pl = pv.Plotter(off_screen=True)
    cab = j._desenhar(pl, vista, "C1", j.rodada(), -1)
    return pl, cab


@pytest.mark.parametrize("perfis", [False, True])
def test_filtro_de_tensao_pinta_de_cinza_o_que_fica_abaixo(j, perfis):
    j.ck_perfis.setChecked(perfis)
    sig = j.proj.tensao_elementos(j.rodada(), "normal")              # balanço: maior no engaste
    pl, cab = _desenho(j)
    assert "filtro" not in cab and "filtro_fora" not in pl.actors
    j.filtro.setChecked(True)
    j.filtro.ck_lim.setChecked(True)
    j.filtro.sp_lim.setValue(float(np.median(sig)))
    pl, cab = _desenho(j)
    assert "filtro: ≥" in cab and "MPa" in cab
    assert "filtro_fora" in pl.actors
    assert j._filtro_msk.tolist() == (sig >= np.median(sig)).tolist()
    j.filtro.sp_lim.setValue(float(sig.max()) * 10)                    # nada passa: não cai
    pl, cab = _desenho(j)
    assert "nenhum trecho" in cab
    j.filtro.setChecked(False)
    pl, cab = _desenho(j)
    assert "filtro" not in cab


def test_filtro_por_regiao_barras_e_faixa(j):
    j.ck_perfis.setChecked(False)
    j.filtro.setChecked(True)
    j.filtro.cb_regiao.setCurrentText("Faixa de coordenadas")
    j.filtro.cb_eixo.setCurrentText("X")
    j.filtro.sp_min.setValue(0)
    j.filtro.sp_max.setValue(1000)                                    # metade da viga (L = 2000)
    pl, cab = _desenho(j, "Esforço M3")
    assert "X de 0 a 1000 mm" in cab
    assert 0 < j._filtro_msk.sum() < len(j._filtro_msk)
    j.filtro.cb_regiao.setCurrentText("Barras escolhidas")
    j.barra_sel = 1
    j.filtro.usar_selecao()
    assert j.filtro.barras == {1} and "1 barra" in j.filtro.lb_barras.text()
    pl, cab = _desenho(j, "Esforço M3")
    assert j._filtro_msk.all()
