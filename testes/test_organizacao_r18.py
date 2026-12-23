"""Organização r18: arquivos perto de 400 linhas divididos sem mudar o que a janela faz — os painéis laterais saem de
ribbon.py (PaineisMixin, base do RibbonMixin) e o desenho do modelo sem resultado sai de desenho.py
(DesenhoModeloMixin, base do DesenhoMixin); os métodos continuam na Janela com os mesmos nomes."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_paineis_laterais_fora_do_ribbon_mesmos_nomes():
    pytest.importorskip("PySide6")
    from interface.janela import paineis_laterais, ribbon
    assert issubclass(ribbon.RibbonMixin, paineis_laterais.PaineisMixin)
    for n in ("_paineis", "_dock"):
        assert getattr(ribbon.RibbonMixin, n) is getattr(paineis_laterais.PaineisMixin, n)
        assert n not in ribbon.RibbonMixin.__dict__
    assert "_command_manager" in ribbon.RibbonMixin.__dict__


def test_desenho_do_modelo_fora_do_desenho_mesmos_nomes():
    pytest.importorskip("pyvista")
    pytest.importorskip("PySide6")
    from interface.janela import desenho, desenho_modelo
    assert issubclass(desenho.DesenhoMixin, desenho_modelo.DesenhoModeloMixin)
    assert desenho.DesenhoMixin._desenhar_modelo is desenho_modelo.DesenhoModeloMixin._desenhar_modelo


def test_janela_tem_os_paineis_e_desenha_o_modelo(tmp_path):
    """A janela monta os mesmos painéis e a vista Modelo/Cargas devolve o cabeçalho de antes."""
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    import pyvista as pv

    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo import modelador as M
    from nucleo.projeto import Projeto
    from testes.modelos_grandes import portico
    arq = M.escrever_s2k(portico(1), tmp_path / "p.$2k")
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
        assert {"Exibição", "Estudo", "Modelo", "Barra selecionada", "Mensagens"} <= set(j._docks)
        assert j._docks["Estudo"].windowTitle() == "Árvore do modelo"
        for vista, ini in (("Modelo (seções)", "Modelo"), ("Cargas", "Cargas"), ("Cargas (todas)", "Cargas")):
            j.cb_vista.setCurrentText(vista)
            off = pv.Plotter(off_screen=True, window_size=(200, 150))
            try:
                cab = j._desenhar(off, vista, "P1", None, 0)
            finally:
                off.close()
            assert isinstance(cab, str) and cab
            if vista == "Modelo (seções)":
                assert cab.startswith(ini) and "rode a análise" not in cab
        j.cb_vista.setCurrentText("Deformada")                       # resultado sem rodada: o modelo, com o aviso
        off = pv.Plotter(off_screen=True, window_size=(200, 150))
        try:
            assert "rode a análise" in j._desenhar(off, "Deformada", "P1", None, 0)
        finally:
            off.close()
    finally:
        j.modificado = False
        j.close()
