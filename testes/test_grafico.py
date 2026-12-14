"""Opções do gráfico de resultados (pedido de 09/dez: "alterar a unidade de medida e a escala de quantas casas decimais
deseja mostrar, alterar a escala o tamanho, até que valor vai. igual no solidworks simulation")."""
import os

import numpy as np
import pytest

from nucleo.grafico import OpcoesGrafico, UNIDADES, grandeza_do_componente

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_conversao_de_unidades():
    o = OpcoesGrafico(un_desloc="cm", un_forca="tf", un_momento="kgf·m")
    assert o.converter(25.0, "desloc") == pytest.approx(2.5)
    assert o.converter(9.80665, "forca") == pytest.approx(1.0)
    assert o.converter(1.0, "momento") == pytest.approx(101.97, rel=1e-3)
    assert OpcoesGrafico(un_forca="kip").converter(4.4482216, "forca") == pytest.approx(1.0)
    for g, u in UNIDADES.items():
        assert list(u.values())[0] > 0


def test_casas_decimais_formato_e_virgula():
    assert OpcoesGrafico(decimais=3).texto(12.34567) == "12,346"
    assert OpcoesGrafico(decimais=0).texto(12.6) == "13"
    assert OpcoesGrafico(decimais=2, cientifico=True).texto(12345.0) == "1,23e+04"
    assert OpcoesGrafico(decimais=2).texto(-0.001) == "0"
    assert OpcoesGrafico(decimais=4).fmt_printf() == "%.4f"


def test_faixa_automatica_ou_definida_e_validacao():
    v = np.array([1.0, 5.0, 3.0])
    assert OpcoesGrafico().faixa(v) == (1.0, 5.0)
    assert OpcoesGrafico(auto=False, vmin=0, vmax=10).faixa(v) == (0.0, 10.0)
    with pytest.raises(ValueError):
        OpcoesGrafico(auto=False, vmin=5, vmax=5).validar()
    with pytest.raises(ValueError):
        OpcoesGrafico(decimais=12).validar()
    with pytest.raises(ValueError):
        OpcoesGrafico(un_desloc="pé").validar()


def test_escala_da_deformada_automatica():
    assert OpcoesGrafico(escala_auto=True).fator_deformada(10.0, 4000.0) == pytest.approx(20.0)
    assert OpcoesGrafico(escala=30).fator_deformada(10.0, 4000.0) == 30


def test_gravar_e_ler_opcoes():
    o = OpcoesGrafico(un_desloc="m", decimais=4, auto=False, vmin=-1, vmax=2, n_cores=8, legenda="Grande")
    assert OpcoesGrafico.de_texto(o.para_texto()) == o
    assert OpcoesGrafico.de_texto("lixo") == OpcoesGrafico()
    assert OpcoesGrafico.de_texto('{"decimais": 99}') == OpcoesGrafico()                  # inválida → padrão
    assert grandeza_do_componente("M3") == "momento" and grandeza_do_componente("V2") == "forca"


@pytest.fixture()
def j(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.projeto import Projeto
    from testes.test_projeto import S2K
    arq = tmp_path / "p.$2k"
    arq.write_text(S2K, encoding="utf-8")
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    j.cb_combo.setCurrentText("C1")
    j.cb_motor.setCurrentIndex(1)
    j._rodou(j.proj.rodar("C1", "1a", "interno"))
    yield j
    j.modificado = False
    j.close()


def _barra_de_cores(j):
    from vtkmodules.vtkRenderingAnnotation import vtkScalarBarActor
    return [a for a in j.vista.renderer.GetViewProps() if isinstance(a, vtkScalarBarActor)]


def test_vista_usa_unidade_decimais_e_faixa(j):
    j.cb_vista.setCurrentText("Deformada")
    j.desenhar()
    lo_mm, hi_mm, tit = j._faixa_atual
    assert tit == "|δ| (mm)"
    j.opcoes_grafico(OpcoesGrafico(un_desloc="cm", decimais=3, auto=False, vmin=0.0, vmax=5.0, n_cores=6))
    lo, hi, tit = j._faixa_atual
    assert tit == "|δ| (cm)" and hi == pytest.approx(hi_mm / 10)
    (sb,) = _barra_de_cores(j)
    assert sb.GetLabelFormat() == "%.3f" and sb.GetLookupTable().GetRange() == pytest.approx((0.0, 5.0))
    assert sb.GetLookupTable().GetNumberOfTableValues() == 6
    j.ac_diagrama.setChecked(False)              # mapa de cores (com o diagrama ligado o título é outro)
    j.cb_vista.setCurrentText("Esforço M3")
    j.opcoes_grafico(OpcoesGrafico(un_momento="N·m", decimais=1))
    lo, hi, tit = j._faixa_atual
    assert tit == "|M3| (N·m)" and hi > 100                                     # kN·m → N·m


def test_opcoes_ficam_gravadas_e_escala_sincroniza(j):
    j.opcoes_grafico(OpcoesGrafico(escala=12.0, legenda="Grande"))
    assert j.sp_escala.value() == 12.0
    assert OpcoesGrafico.de_texto(j.cfg.value("grafico/opcoes")).legenda == "Grande"
    j.sp_escala.setValue(80)
    j._escala_mudou()
    assert j.grafico.escala == 80
    j.opcoes_grafico(OpcoesGrafico(escala_auto=True))
    assert not j.sp_escala.isEnabled()
    j.cb_vista.setCurrentText("Deformada")
    j.desenhar()                                                               # escala automática: sem erro


def test_dialogo_de_opcoes(j):
    from interface.grafico_ui import DialogoGrafico
    d = DialogoGrafico(j, OpcoesGrafico(), (0.5, 12.0), "mm")
    d.cb_un["desloc"].setCurrentText("m")
    d.sp_dec.setValue(4)
    assert d.lb_exemplo.text() == "12,3456"
    assert not d.sp_min.isEnabled()
    d.rb_def.setChecked(True)
    assert d.sp_min.isEnabled()
    d.sp_min.setValue(3)
    d.sp_max.setValue(1)
    d._ok()
    assert d.result() == 0 and "máximo" in d.lb_erro.text()                    # faixa invertida: não fecha
    d.sp_max.setValue(9)
    d._ok()
    assert d.opc.un_desloc == "m" and d.opc.decimais == 4 and (d.opc.vmin, d.opc.vmax) == (3, 9)
    d.padrao()
    assert d.opcoes() == OpcoesGrafico()


def test_acesso_pela_exibicao_menu_e_command_manager(j):
    assert j.bt_grafico.text().startswith("Opções do gráfico")
    assert any(a.text().startswith("Opções do gráfico") for a in j.menu_vista.actions())
    assert "Opções do gráfico" in j.cm.paginas["4 Análise e ajustes"].botoes
