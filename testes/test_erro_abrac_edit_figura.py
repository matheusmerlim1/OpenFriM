"""Tempo r45: as bolinhas e o texto do modo Verificar abraçadeiras (modo de EDIÇÃO: clique remove/adiciona, Esc sai)
só ficavam fora da imagem limpa do PowerPoint; a figura do relatório e a "Adicionar figura" saíam com elas e com o
cabeçalho do modo. Como os demais realces de tela (Janela.so_tela, r44), agora só a vista as leva."""
import io

import numpy as np
import pyvista as pv
from PIL import Image

from testes.test_abracadeiras_editar_ui import _aberto
from testes.test_simulacoes import app, j  # noqa: F401


def _img(p) -> np.ndarray:
    return np.asarray(Image.open(io.BytesIO(open(p, "rb").read())).convert("RGB"), int)


def test_figura_sem_bolinhas_do_modo(j, tmp_path):  # noqa: F811
    _aberto(j, tmp_path)
    a = j.salvar_figura(str(tmp_path / "a.png"), tamanho=(480, 320))
    assert j.verificar_abracadeiras() is True
    try:
        b = j.salvar_figura(str(tmp_path / "b.png"), tamanho=(480, 320))
        assert "abrac_edit" in j.vista.actors                     # na tela o modo continua
        assert j._cab_atual.startswith("Verificar abraçadeiras")
    finally:
        j.verificar_abracadeiras(False)
    assert np.abs(_img(a) - _img(b)).max() <= 2


def test_plotter_de_figura_nao_recebe_o_modo(j, tmp_path):  # noqa: F811
    _aberto(j, tmp_path)
    j.verificar_abracadeiras(True)
    pl = pv.Plotter(off_screen=True)
    try:
        j._tema_render = "claro"                                  # como salvar_figura/imagem_analise
        assert j.desenhar_abrac_edit(pl, "cab") == "cab"
        assert "abrac_edit" not in pl.actors
        j._tema_render = None
        assert j.desenhar_abrac_edit(j.vista, "cab").startswith("Verificar abraçadeiras")
    finally:
        j._tema_render = None
        pl.close()
        j.verificar_abracadeiras(False)
