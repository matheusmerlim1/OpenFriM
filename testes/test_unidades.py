"""Seletor de unidades dos resultados (14/dez): caixa no canto inferior direito (sistemas prontos, como o SAP2000)
que vale para a vista, as tabelas de nós e barras, a barra selecionada e as Tabelas de resultados."""
import pytest
from PySide6.QtCore import Qt

from testes.test_simulacoes import analisar, app, j  # noqa: F401
from nucleo.grafico import SISTEMAS, UNIDADES, EstiloResultado, OpcoesGrafico
from nucleo.unidades import coluna, converter_tabela, grandeza_coluna

PADRAO = next(iter(SISTEMAS))


def test_coluna_reconhece_a_grandeza_pela_unidade_e_pelo_nome():
    assert grandeza_coluna("F1 (kN)") == ("F1", "forca")
    assert grandeza_coluna("M3 (kN·m)") == ("M3", "momento")
    assert grandeza_coluna("U3 (mm)") == ("U3", "desloc")
    assert grandeza_coluna("Deflection (mm)") == ("Deflection", "desloc")
    assert grandeza_coluna("Station (mm)") == ("Station", "comprimento")
    assert grandeza_coluna("fa (MPa)") == ("fa", "tensao")
    assert grandeza_coluna("R1 (rad)") is None and grandeza_coluna("Ratio") is None
    o = OpcoesGrafico().com_sistema("kip, ft, ksi")
    assert coluna("M3 (kN·m)", o) == ("M3 (kip·ft)", pytest.approx(0.737562, rel=1e-5))
    assert coluna("L (mm)", o) == ("L (ft)", pytest.approx(1 / 304.8))
    assert coluna("U1 (mm)", o)[0] == "U1 (in)"


def test_converter_tabela_so_mexe_nos_numeros_das_colunas_com_unidade():
    o = OpcoesGrafico().com_sistema("kgf, cm")
    nome, cols, lin = converter_tabela(("Joint Reactions", ["Joint", "OutputCase", "F3 (kN)", "M2 (kN·m)"],
                                        [[7, "C1", 9.80665, 1.0]]), o)
    assert cols == ["Joint", "OutputCase", "F3 (kgf)", "M2 (kgf·cm)"]
    assert lin[0][:2] == [7, "C1"]
    assert lin[0][2] == pytest.approx(1000.0) and lin[0][3] == pytest.approx(1e5 / 9.80665)
    assert converter_tabela(("t", ["F (kN)"], [[2.0]]), OpcoesGrafico()) == ("t", ["F (kN)"], [[2.0]])


def test_sistemas_prontos_e_configuracao_antiga():
    for nome, d in SISTEMAS.items():
        o = OpcoesGrafico().com_sistema(nome)
        o.validar()
        assert o.sistema() == nome and all(u in UNIDADES[g] for g, u in d.items())
    assert OpcoesGrafico().sistema() == PADRAO                       # o padrão do programa = o de antes
    assert OpcoesGrafico.de_texto('{"un_forca": "tf"}').un_comprimento == "mm"   # configuração gravada antes


def test_ok_das_opcoes_do_grafico_mantem_os_estilos(j):
    """14/dez: o OK do diálogo Opções do gráfico voltava estilos de cada resultado e a flecha admissível ao padrão."""
    from interface.grafico_ui import DialogoGrafico
    o = OpcoesGrafico(flecha_div=500.0).com_estilo("Deformada", EstiloResultado(modo="limite", pct=50.0))
    d = DialogoGrafico(j, o)
    d.cb_un["comprimento"].setCurrentText("m")
    d._ok()
    assert d.opc.flecha_div == 500.0 and d.opc.estilo("Deformada").modo == "limite"
    assert d.opc.un_comprimento == "m"


def test_caixa_de_unidades_converte_tabelas_e_barra_selecionada(j):
    j.novo("portico")
    c = next(iter(j.proj.sap.combos))
    analisar(j, [c])
    assert j.cb_unidades.currentText() == PADRAO
    p = j.res_painel
    cols = [p.t_nos.horizontalHeaderItem(k).text() for k in range(p.t_nos.columnCount())]
    k = cols.index("F3 (kN)")
    antes = [p.t_nos.item(i, k).data(Qt.DisplayRole) for i in range(p.t_nos.rowCount())]
    f = next(iter(j.proj.sap.barras))
    j.selecionar(f)
    try:
        j.escolher_unidades("kgf, cm")
        assert j.cb_unidades.currentText() == "kgf, cm" and j.grafico.un_momento == "kgf·cm"
        cols = [p.t_nos.horizontalHeaderItem(k).text() for k in range(p.t_nos.columnCount())]
        assert "F3 (kgf)" in cols and "U3 (cm)" in cols and "M2 (kgf·cm)" in cols
        depois = [p.t_nos.item(i, k).data(Qt.DisplayRole) for i in range(p.t_nos.rowCount())]
        for a, b in zip(antes, depois):
            if a != "":
                assert b == pytest.approx(a * 1e3 / 9.80665, rel=1e-5)
        cb = [p.t_barras.horizontalHeaderItem(k).text() for k in range(p.t_barras.columnCount())]
        assert "L (cm)" in cb and "M3 (kgf·cm)" in cb
        assert j.tb_est.horizontalHeaderItem(0).text() == "Estação (cm)"
        assert " cm" in j.lb_barra.text()
        tabs = {n: cols for n, cols, _ in j.tabelas_resultados()}
        assert "F1 (kgf)" in tabs["Joint Reactions"] and "Station (cm)" in tabs["Element Forces - Frames"]
        assert "kgf" in p.lb.text()
    finally:
        j.escolher_unidades(PADRAO)                  # configuração dos testes é da sessão inteira
    assert j.cb_unidades.currentText() == PADRAO
