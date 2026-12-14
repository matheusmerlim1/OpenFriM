"""Pedido (14/dez): no esboço, ao selecionar uma linha, botão para deixá-la horizontal ou vertical (barra de contexto
junto da linha, como a do SOLIDWORKS)."""
import numpy as np
import pytest
from PySide6 import QtWidgets

from nucleo.projeto import Projeto


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def janela(app, tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    j.vista.ren_win.SetSize(1000, 700)
    yield j
    j.modificado = False
    j.close()


def _tela(j, p):
    ren = j.vista.renderer
    ren.SetWorldPoint(*p, 1.0)
    ren.WorldToDisplay()
    return ren.GetDisplayPoint()[:2]


def _linha_selecionada(j):
    e = j.esb
    e.entrar(plano="Plano XZ (Y = 0)")
    e.usar("linha")
    e.clique(*_tela(j, (0, 0, 0)))
    e.clique(*_tela(j, (2980, 0, 1420)))
    e.fim_cadeia()
    e.usar("selecionar")
    ln = j.proj.sap.esboco["linhas"][0]
    e.clique(*_tela(j, (ln["a"] + ln["b"]) / 2))
    assert e.refs_sel() == ["L1"]
    return e


@pytest.mark.parametrize("tipo, eixo", [("horizontal", 2), ("vertical", 0)])
def test_barra_horizontal_vertical_ao_selecionar_linha(janela, tipo, eixo):
    e = _linha_selecionada(janela)
    b = e._barra_ctx
    assert not b.isHidden() and b.parentWidget() is janela.vista
    assert [t for t, x in b.bt.items() if not x.isHidden()] == ["horizontal", "vertical"]
    b.bt[tipo].click()
    ln = janela.proj.sap.esboco["linhas"][0]
    assert abs(ln["b"][eixo] - ln["a"][eixo]) < 1e-6           # no plano XZ: horizontal = Z igual; vertical = X igual
    assert np.linalg.norm(ln["b"] - ln["a"]) > 100
    assert [r["tipo"] for r in janela.proj.sap.esboco["relacoes"]] == [tipo]
    assert b.isHidden()                                     # direção definida: a barra sai


def test_barra_some_sem_selecao_e_ao_sair(janela):
    e = _linha_selecionada(janela)
    assert not e._barra_ctx.isHidden()
    e.atualizar_barra_contexto([], [])
    assert e._barra_ctx.isHidden()
    e.clique(*_tela(janela, (1500, 0, 700)))                     # seleciona de novo → volta
    e.sair(True)
    assert e._barra_ctx.isHidden()
