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


def test_copias_unidas_mesmos_numeros():
    """Cópias iguais unidas: área do anel do reforço e da tampa dos acessórios (reforco.area_anel) e o comprimento da
    barra da memória (o de carga_clique) — as mesmas contas de antes."""
    import numpy as np
    from nucleo import acessorios, carga_clique, reforco
    from nucleo.memoria_calculo import secao_apendices
    rng = np.random.default_rng(3)
    for _ in range(20):
        P = rng.normal(size=(7, 3)) * 100
        c = P - P.mean(axis=0)
        antes = float(np.linalg.norm(np.cross(c, np.roll(c, -1, axis=0)).sum(axis=0))) / 2
        assert reforco.area_anel(P) == antes == acessorios._area_anel(P)
    assert secao_apendices.comprimento is carga_clique.comprimento


def test_codigo_morto_removido():
    """Sem uso no programa (só nos próprios testes): sem_gc.json_loads e opensees_lote.elegiveis."""
    from nucleo import opensees_lote, sem_gc
    assert not hasattr(sem_gc, "json_loads") and not hasattr(opensees_lote, "elegiveis")


def test_combo_do_relatorio_e_do_chumbador_e_um_so():
    """A caixa (texto, dado) do Relatório e do Chumbador era a mesma função copiada: agora esboco/paineis.combo."""
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from interface import chumbador_ui, relatorio_abas
    from interface.esboco import paineis
    assert chumbador_ui._combo is paineis.combo is relatorio_abas.combo
    cb = paineis.combo({"a": "Alfa", "b": "Beta"}, "b")
    assert [(cb.itemText(k), cb.itemData(k)) for k in range(cb.count())] == [("Alfa", "a"), ("Beta", "b")]
    assert cb.currentIndex() == 1 and paineis.combo({"a": "Alfa"}, "x").currentIndex() == 0
