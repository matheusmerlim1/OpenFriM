"""Tempo r57: versão do modelo na janela (interface/janela/versao_modelo). As contas da vista que só dependem do
modelo (_geo_sap, símbolos dos apoios, _tam) ficam guardadas também fora do lote do relatório, mas só nas trocas
só de vista (combinação, vista, modo, passo, seleção); toda edição (modificado, marco, desfazer/refazer, desenho
comum) avança a versão e as refaz. A figura com os guardados é a mesma, pixel a pixel."""
import numpy as np
import pytest

from interface.janela import versao_modelo as VM


@pytest.fixture
def j(tmp_path, monkeypatch):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    monkeypatch.setenv("OPENFRIM_CONFIG", str(tmp_path / "cfg.ini"))
    from interface.app import Janela
    from nucleo import modelador as M
    from nucleo.projeto import Projeto
    from testes.modelos_grandes import andaime_grande
    arq = M.escrever_s2k(andaime_grande(3, 1, 2, 1), tmp_path / "a.$2k")
    w = Janela(fora_da_tela=True)
    w._carregar(Projeto.novo(tmp_path / "p0"))
    w.vista.ren_win.SetSize(800, 600)
    w.abrir(str(arq))
    yield w
    w.modificado = False
    w.close()


def _contar(j, monkeypatch):
    n = {"geo": 0, "tam": 0}
    geo, tam = type(j)._geo_sap_calc, type(j)._tam_calc

    def g(self):
        n["geo"] += 1
        return geo(self)

    def t(self):
        n["tam"] += 1
        return tam(self)
    monkeypatch.setattr(type(j), "_geo_sap_calc", g)
    monkeypatch.setattr(type(j), "_tam_calc", t)
    return n


def test_so_vista_usa_o_guardado_e_a_edicao_refaz(j, monkeypatch):
    n = _contar(j, monkeypatch)
    j.desenhar()
    assert n["geo"] >= 1 and n["tam"] >= 1
    antes = dict(n)
    j.desenhar_so_vista()
    f = sorted(j.proj.sap.barras)[0]
    j.selecionar(f)                                         # seleção: só de vista
    assert n == antes
    for editar in (lambda: setattr(j, "modificado", True), j.marco, j.desenhar):
        editar()
        j.desenhar_so_vista()
        assert n["geo"] > antes["geo"]
        antes = dict(n)
    v = VM.versao(j)
    j.desfazer()
    assert VM.versao(j) > v


def test_edicao_aparece_no_desenho_so_de_vista(j):
    j.desenhar()
    m = j.proj.sap
    no = sorted(m.juntas)[0]
    pts0 = j._geo_sap()[0].copy()
    m.juntas[no] = np.asarray(m.juntas[no], float) + [0.0, 0.0, 777.0]
    j.modificado = True                                     # toda edição marca o projeto
    j.selecionar(sorted(m.barras)[0])
    pts1 = j._geo_sap()[0]
    k = sorted(m.juntas).index(no)
    assert pts1[k, 2] == pts0[k, 2] + 777.0


def test_figura_igual_com_os_guardados(j):
    import pyvista as pv
    j.barra_sel = sorted(j.proj.sap.barras)[1]
    fotos = []
    for so in (False, True):
        off = pv.Plotter(off_screen=True, window_size=(500, 400))
        try:
            if so:
                with VM.so_vista(j):
                    j.desenhar(pl=off)
            else:
                j.desenhar(pl=off)
            off.view_isometric()
            off.render()
            fotos.append(np.asarray(off.screenshot(return_img=True)).copy())
        finally:
            off.close()
    assert np.array_equal(fotos[0], fotos[1])


def test_versao_fora_da_chave_das_figuras():
    from interface.janela.cache_figuras import VOLATEIS
    assert {"_modificado", "_versao_modelo", "_memo_versao", "_so_vista"} <= VOLATEIS


def test_limite_da_deformada_com_o_comprimento_guardado(j):
    from nucleo.grafico import limite_resultado
    m = j.proj.sap
    og = j.grafico
    v = np.linspace(0.0, 3.0, len(m.barras))
    fs = np.array(sorted(m.barras))
    a = limite_resultado(m, "Deformada", v, fs, og)
    b = limite_resultado(m, "Deformada", v, fs, og, j._comp_max)
    assert a == b and j._comp_max() == j._comp_max()


def test_lingas_por_versao(j):
    from interface import lingas_ui as LU
    import pyvista as pv
    m = j.proj.sap
    off = pv.Plotter(off_screen=True, window_size=(200, 200))
    try:
        assert LU.desenhar(j, off) == 0
        f = sorted(m.barras)[0]
        m.barras[f]["linga"] = {"tipo": "cabo"}
        j.modificado = True                                 # a edição marca o projeto: a linga aparece
        with VM.so_vista(j):
            assert LU.desenhar(j, off) == 1
    finally:
        off.close()
