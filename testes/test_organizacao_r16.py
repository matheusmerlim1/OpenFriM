"""Organização r16: interface/janela/mouse.py (398 linhas) dividido — o teclado da vista (Esc, Enter, Del) em
teclado.TecladoMixin, base do MouseMixin: a Janela continua com o mesmo keyPressEvent, num lugar só, e o super()
dele segue para o mesmo próximo da cadeia."""
import pytest


def test_teclado_fora_do_mouse_mesma_cadeia_na_janela():
    pytest.importorskip("pyvista")
    from interface.app import Janela
    from interface.janela.mouse import COLUNAS_ESTACAO, MouseMixin
    from interface.janela.teclado import TecladoMixin
    assert issubclass(MouseMixin, TecladoMixin)
    assert "keyPressEvent" in vars(TecladoMixin) and "keyPressEvent" not in vars(MouseMixin)
    assert Janela.keyPressEvent is vars(TecladoMixin)["keyPressEvent"]
    mro = Janela.__mro__
    assert mro.index(TecladoMixin) == mro.index(MouseMixin) + 1          # logo depois: o super() de antes
    for n in ("ponto_da_tela", "clique_desenho", "eventFilter", "_mouse_moveu", "selecionar", "passo_a_passo"):
        assert n in vars(MouseMixin)
    assert COLUNAS_ESTACAO[0] == "Estação (mm)"                           # o ribbon importa daqui
