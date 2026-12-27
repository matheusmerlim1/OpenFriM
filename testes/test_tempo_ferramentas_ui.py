"""Ferramentas de andaime mais rápidas na interface (rodada 6 de tempo, 18/dez — andaime de 6 900 barras):
- abrir uma feature para editar preenchia os campos um a um e cada campo redesenhava a vista inteira (14×: 9 s)
  → a vista é desenhada UMA vez no fim (1,5 s, quase tudo a 1ª leitura do catálogo de perfis);
- mudar um campo redesenhava a vista inteira para atualizar a prévia (0,4–0,6 s) → só os atores da prévia (0,04 s).
Conferido pela contagem de desenhos e pela imagem da vista, pixel a pixel, igual à do desenho completo."""
import numpy as np
import pytest

from testes.test_andaime_ui import _andaime
from testes.test_chapas import app, j  # noqa: F401


def _imagem(j):
    j.vista.render()
    return np.asarray(j.vista.screenshot(return_img=True)).copy()


def _vista_fora_da_tela(j, monkeypatch):
    """A vista da janela (QtInteractor) não tira screenshot com a plataforma offscreen: um Plotter fora da tela no
    lugar dela recebe os mesmos desenhos (completo e só a prévia)."""
    import pyvista as pv
    off = pv.Plotter(off_screen=True, window_size=(900, 600))
    monkeypatch.setattr(j, "vista", off)
    return off


def test_abrir_feature_desenha_a_vista_uma_vez(j, monkeypatch):
    t = _andaime(j, monkeypatch)
    n = []
    orig = type(j).desenhar
    monkeypatch.setattr(type(j), "desenhar", lambda self, *a, **k: (n.append(1), orig(self, *a, **k))[1])
    j.esb._editar_feature(t)
    assert j.esb._fs["editar"] == t["nome"] and len(n) == 1
    assert j.esb.pfs.valores()["altura"] == 4000.0                          # campos com os valores da feature
    assert "desenhar" not in vars(j)                                        # o método voltou ao normal


def test_previa_so_redesenha_a_previa_e_a_imagem_e_igual(j, monkeypatch):
    t = _andaime(j, monkeypatch)
    off = _vista_fora_da_tela(j, monkeypatch)
    j.esb._editar_feature(t)
    off.view_isometric()                      # em planta a altura quase não aparece (sem MSAA a imagem não mudava)
    n = []
    orig = type(j).desenhar
    monkeypatch.setattr(type(j), "desenhar", lambda self, *a, **k: (n.append(1), orig(self, *a, **k))[1])
    antes = _imagem(j)
    for chave, valor in (("altura", 6000.0), ("nivel", 1500.0), ("diagonais", "x"), ("altura", 2000.0)):
        j.esb.pfs.definir(chave, valor)
        assert not n                                                       # sem redesenhar a vista inteira
        rapida = _imagem(j)
        assert chave != "altura" or not np.array_equal(rapida, antes)        # a prévia mudou mesmo
        j.desenhar()
        n.clear()
        antes = _imagem(j)
        assert np.array_equal(rapida, antes), chave                         # igual ao desenho completo
    off.close()


def test_previa_com_segunda_vista_desenha_tudo(j, monkeypatch):
    t = _andaime(j, monkeypatch)
    j.esb._editar_feature(t)
    j.dividir_tela("h")
    try:
        n = []
        orig = type(j).desenhar
        monkeypatch.setattr(type(j), "desenhar", lambda self, *a, **k: (n.append(1), orig(self, *a, **k))[1])
        j.esb.pfs.definir("altura", 6000.0)
        assert n == [1]
    finally:
        j.dividir_tela("1")


@pytest.mark.parametrize("campo", ["altura"])
def test_tempo_previa_folgado(j, monkeypatch, campo):
    import time
    t = _andaime(j, monkeypatch)
    j.esb._editar_feature(t)
    t0 = time.perf_counter()
    for k in range(5):
        j.esb.pfs.definir(campo, 3000.0 + 500 * k)
    assert time.perf_counter() - t0 < 5.0                                   # medido: ~0,05 s (limite folgado)


def test_desfazer_desenha_a_vista_uma_vez(j, monkeypatch):
    """Ctrl+Z desenhava a vista 2× (_modelo_mudou já desenha; o desfazer desenhava de novo): agora 1×, com o modelo
    de antes e a mesma imagem de um 2º desenho."""
    t = _andaime(j, monkeypatch)
    off = _vista_fora_da_tela(j, monkeypatch)
    j.esb._editar_feature(t)
    j.esb.pfs.definir("altura", 6000.0)
    j.esb.aplicar_solda()
    assert len(j.proj.sap.barras) > 62
    n = []
    orig = type(j).desenhar
    monkeypatch.setattr(type(j), "desenhar", lambda self, *a, **k: (n.append(1), orig(self, *a, **k))[1])
    j.desfazer()
    assert len(n) == 1 and len(j.proj.sap.barras) == 62
    uma = _imagem(j)
    j.desenhar()
    assert np.array_equal(uma, _imagem(j))
    off.close()
