"""Imagens geradas com a legenda de perfis numa faixa à parte — regressão de 18/dez: no --print, na Imagem da vista e
nas imagens do relatório/memória a legenda das seções ficava POR CIMA do modelo."""
from __future__ import annotations

import pytest
from PySide6.QtGui import QImage

from interface.janela import legenda_caixa as LC
from testes.test_simulacoes import app, j  # noqa: F401


def _cruza(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _pintados(png: str, caixa, H: int) -> int:
    """Pixels não brancos dentro da caixa (x0, y0, x1, y1 em pixels VTK, origem embaixo)."""
    im = QImage(png)
    x0, y0, x1, y1 = (int(round(v)) for v in caixa)
    n = 0
    for x in range(max(x0, 0), min(x1, im.width())):
        for y in range(max(H - y1, 0), min(H - y0, im.height())):
            c = im.pixelColor(x, y)
            n += min(c.red(), c.green(), c.blue()) < 200
    return n


def _confere(info, png=None, H=None):
    assert info and info["modelo"] and info["legendas"]
    for leg in info["legendas"]:
        assert leg[0] >= info["faixa"] - 1                       # legenda dentro da faixa da direita
        assert not _cruza(info["modelo"], leg), (info["modelo"], leg)
        if png:
            assert _pintados(png, leg, H) > 20                    # a legenda saiu na imagem
    assert info["modelo"][2] <= info["faixa"] + 1                 # o modelo não entra na faixa
    if png:
        assert _pintados(png, info["modelo"], H) > 20             # e o modelo também


@pytest.fixture
def viga(j):  # noqa: F811
    LC.esquecer(j.cfg)
    LC.guardar(j.cfg, "legenda_secoes", 0.40, 0.45)               # na tela, arrastada para o meio do modelo
    j.novo("viga")
    j.cb_vista.setCurrentText("Modelo (seções)")
    j.desenhar()
    yield j
    LC.esquecer(j.cfg)


def test_imagem_da_vista_legenda_fora_do_modelo(viga, tmp_path):
    png = viga.salvar_figura(str(tmp_path / "vista.png"), tamanho=(800, 500))
    _confere(viga._faixa_fig, png, 500)


def test_print_da_janela_legenda_fora_do_modelo(viga, tmp_path):
    viga.print_janela(str(tmp_path / "janela.png"))
    _confere(viga._faixa_fig)


def test_imagem_do_relatorio_legenda_fora_do_modelo(viga, tmp_path):
    png = viga.imagem_analise(tmp_path / "rel.png", viga.cb_combo.currentText(), "Modelo (seções)",
                              tamanho=(900, 600), camera="iso")
    _confere(viga._faixa_fig, png, 600)


def test_sem_legenda_nao_muda_nada(viga, tmp_path):
    viga.ck_legenda.setChecked(False)
    viga.cb_vista.setCurrentText("Cargas")                        # sem legenda de caixa
    viga.salvar_figura(str(tmp_path / "c.png"), tamanho=(400, 300))
    assert viga._faixa_fig is None


# ---- barra de cores dos resultados (scalar bar) também na faixa (18/dez) -------------------------------------------
@pytest.fixture
def deformada(j):  # noqa: F811
    from vtkmodules.vtkRenderingAnnotation import vtkScalarBarActor
    j.novo("viga")
    combo = j.cb_combo.currentText()
    j._rodou(j.proj.rodar(combo, "1a", "interno"))
    j.ck_legenda.setChecked(True)
    j.cb_vista.setCurrentText("Deformada")
    j.desenhar()
    assert any(isinstance(a, vtkScalarBarActor) for a in j.vista.renderer.GetViewProps())   # na tela: na vista
    yield j


def _confere_barra(info, png=None, H=None):
    _confere(info, png, H)
    assert info["barras"], "a barra de cores não foi para a faixa"
    for bc in info["barras"]:
        assert bc[0] >= info["faixa"] - 1 and not _cruza(info["modelo"], bc), (info["modelo"], bc)


def test_imagem_da_vista_barra_de_cores_fora_do_modelo(deformada, tmp_path):
    png = deformada.salvar_figura(str(tmp_path / "def.png"), tamanho=(800, 500))
    _confere_barra(deformada._faixa_fig, png, 500)


def test_print_da_janela_barra_de_cores_fora_do_modelo(deformada, tmp_path):
    deformada.print_janela(str(tmp_path / "janela_def.png"))
    _confere_barra(deformada._faixa_fig)


def test_imagem_do_relatorio_barra_de_cores_fora_do_modelo(deformada, tmp_path):
    png = deformada.imagem_analise(tmp_path / "rel_def.png", deformada.cb_combo.currentText(), "Deformada",
                                   tamanho=(900, 600), camera="iso")
    _confere_barra(deformada._faixa_fig, png, 600)


def test_barra_de_cores_maxmin_vai_junto(deformada, tmp_path):
    """O texto 'Máx./Mín.' que fica embaixo da barra também sai do modelo (vai para o renderer da faixa)."""
    import pyvista as pv
    off = pv.Plotter(off_screen=True, window_size=(800, 500))
    try:
        deformada.desenhar(pl=off)
        deformada._mesma_camera(off)
        from interface.janela import legenda_faixa as LF
        mm = off.actors.get("legenda_maxmin")
        assert mm is not None and off.renderer.HasViewProp(mm)
        info = LF.separar(off)
        assert info and info["barras"]
        assert off._faixa_legendas.HasViewProp(mm) and not off.renderer.HasViewProp(mm)
    finally:
        off.close()


@pytest.mark.parametrize("modelo", ["predio", "galpao"])
@pytest.mark.parametrize("pos", [(0.40, 0.45), (0.8, 0.9)])
def test_figura_grande_legenda_fora_do_modelo(j, tmp_path, modelo, pos):  # noqa: F811
    """17/dez: em figuras grandes (Imagem da vista no tamanho padrão, 2000 × 1250) a legenda das seções saía no meio
    da imagem — modelos com várias seções e a legenda arrastada na tela para o meio ou para o canto."""
    LC.esquecer(j.cfg)
    LC.guardar(j.cfg, "legenda_secoes", *pos)
    j.novo(modelo)
    j.cb_vista.setCurrentText("Modelo (seções)")
    j.desenhar()
    png = j.salvar_figura(str(tmp_path / "grande.png"))           # tamanho padrão (grande)
    assert QImage(png).width() == 2000
    _confere(j._faixa_fig, png, 1250)
    LC.esquecer(j.cfg)
