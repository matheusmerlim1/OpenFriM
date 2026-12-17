"""Resultados: tensão (além de deformação e esforços) e resultado no perfil 3D (09/dez: "permita ver a análise tanto com
linha quanto com a imagem do perfil"; "mostrar análises que mostram a tensão e a força, não só a deformação")."""
import os

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.grafico import OpcoesGrafico
from nucleo.projeto import Projeto
from nucleo.projeto_rodadas import _props_tensao

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

L, P = 2000.0, 10_000.0
SEC = "W150X29.8"


def _balanco(tmp_path, carga=(0, 0, -P), axial=0.0):
    m = M.novo_modelo()
    m.padroes["DEAD"].peso_proprio = 0.0
    m.secoes[SEC] = M.secao_catalogo(SEC, "A36")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, L, 0, 0)
    M.adicionar_barra(m, a, b, SEC)
    M.definir_apoio(m, a, M.APOIOS["Engaste"])
    m.padroes["P"] = M.Padrao("P")
    M.carga_nodal(m, "P", b, [axial, carga[1], carga[2], 0, 0, 0])
    m.combos["C1"] = {"tipo": "Linear Add", "aco": None, "casos": [("P", 1.0)]}
    arq = M.escrever_s2k(m, tmp_path / "b.$2k")
    pj = Projeto.abrir(arq, tmp_path / "trab")
    return pj, pj.rodar("C1", "1a", "interno")


def test_tensao_de_flexao_no_engaste_e_M_sobre_S(tmp_path):
    pj, rod = _balanco(tmp_path)
    s = pj.sap.secoes[SEC]
    S33 = min(s["S33Top"], s["S33Bot"])
    sig = pj.tensao_elementos(rod, "normal")
    assert sig.max() == pytest.approx(P * L / S33, rel=1e-3)                   # M = P·L no engaste
    assert pj.tensao_elementos(rod, "flexao").max() == pytest.approx(sig.max(), rel=1e-9)
    assert pj.tensao_elementos(rod, "axial").max() == pytest.approx(0.0, abs=1e-6)
    vm = pj.tensao_elementos(rod, "von_mises")
    assert np.all(vm >= sig - 1e-9)                                            # corte só aumenta


def test_tensao_axial_e_P_sobre_A(tmp_path):
    pj, rod = _balanco(tmp_path, carga=(0, 0, 0), axial=50_000.0)
    s = pj.sap.secoes[SEC]
    assert pj.tensao_elementos(rod, "axial") == pytest.approx(np.full(4, 50_000.0 / s["Area"]), rel=1e-6)
    with pytest.raises(ValueError):
        pj.tensao_elementos(rod, "nada")


def test_props_tensao_sem_modulo_usa_I_sobre_c():
    A, S33, S22, *_ = _props_tensao({"Area": 100.0, "I33": 1000.0, "I22": 400.0, "t3": 10.0, "t2": 8.0})
    assert (A, S33, S22) == (100.0, 200.0, 100.0)


def test_unidade_de_tensao():
    assert OpcoesGrafico(un_tensao="kgf/cm²").converter(1.0, "tensao") == pytest.approx(10.1972, rel=1e-4)
    assert OpcoesGrafico(un_tensao="ksi").converter(6.894757, "tensao") == pytest.approx(1.0, rel=1e-6)
    with pytest.raises(ValueError):
        OpcoesGrafico(un_tensao="bar").validar()


@pytest.fixture()
def j(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    pj, rod = _balanco(tmp_path)
    j = Janela(fora_da_tela=True)
    j._carregar(pj)
    j.cb_combo.setCurrentText("C1")
    j._rodou(rod)
    yield j
    j.modificado = False
    j.close()


@pytest.mark.parametrize("vista", ["Tensão normal", "Tensão axial", "Tensão de flexão", "Tensão de von Mises",
                                   "Esforço M3", "Deformada"])
@pytest.mark.parametrize("perfis", [False, True])
def test_vistas_de_resultado_em_linha_e_no_perfil(j, vista, perfis):
    import pyvista as pv
    j.ck_perfis.setChecked(perfis)
    j.cb_vista.setCurrentText(vista)
    pl = pv.Plotter(off_screen=True)
    cab = j._desenhar(pl, vista, "C1", j.rodada(), -1)
    assert "C1" in cab
    if vista.startswith("Tensão"):
        assert "MPa" in cab and (j._faixa_atual[1] > 0 or vista == "Tensão axial")   # balanço sem axial
    pl.close()


def test_perfil_segue_a_deformada_e_leva_o_valor_de_cada_trecho(j):
    g = j.proj.geometria("C1")
    rod = j.rodada()
    d = j.proj.deslocamentos_sap(rod)[:, :3]
    pts = g["pontos"] + d * 50
    esc = j.proj.tensao_elementos(rod, "normal")
    sol = j.solidos_deformados("C1", pts, esc)
    assert sol is not None and sol.n_points
    v = sol.point_data["resultado"]
    assert v.max() == pytest.approx(esc.max()) and v.min() == pytest.approx(esc.min())
    ponta = sol.points[np.argmax(sol.points[:, 0])]
    assert ponta[2] < -0.5 * 50 * abs(d[:, 2]).max()                          # a ponta do perfil desceu com a barra
