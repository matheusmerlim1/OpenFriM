"""Ícone próprio do programa (pedido de 10/dez: "ao abrir o programa ele gera um ícone do Python"): o QApplication e
a janela usam o ícone do OpenFriM, o processo ganha um AppUserModelID próprio no Windows (barra de tarefas) e o .ico
do executável tem todos os tamanhos."""
import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_desenho_em_todos_os_tamanhos_com_cores_do_icone(app):
    from interface.icone_app import AZUL_2, TAMANHOS, desenhar, icone_app
    for t in TAMANHOS:
        img = desenhar(t).toImage()
        assert (img.width(), img.height()) == (t, t)
        assert img.pixelColor(0, 0).alpha() == 0                      # canto arredondado transparente
        assert img.pixelColor(t // 2, t - max(2, t // 10)).alpha() > 0
    img = desenhar(256).toImage()
    cores = {img.pixelColor(x, y).name() for x in range(0, 256, 4) for y in range(0, 256, 4)}
    assert "#ffffff" in cores                                          # pórtico branco
    assert any(c.startswith("#ff9") or c.startswith("#ffa") for c in cores)   # deformada laranja
    assert sorted(s.width() for s in icone_app().availableSizes()) == sorted(TAMANHOS)
    assert AZUL_2


def test_janela_e_aplicacao_usam_o_icone(app, tmp_path):
    from interface import icone_app
    from interface.app import Janela
    icone_app.aplicar(app)
    assert not app.windowIcon().isNull()
    j = Janela(fora_da_tela=True)
    try:
        assert not j.windowIcon().isNull()
        assert 256 in [s.width() for s in j.windowIcon().availableSizes()]
    finally:
        j.modificado = False
        j.close()


@pytest.mark.skipif(sys.platform != "win32", reason="AppUserModelID é do Windows")
def test_id_proprio_na_barra_de_tarefas():
    import ctypes
    from ctypes import wintypes
    from interface.icone_app import ID_WINDOWS, definir_id_windows
    assert definir_id_windows()
    pid = wintypes.LPWSTR()
    ctypes.windll.shell32.GetCurrentProcessExplicitAppUserModelID(ctypes.byref(pid))
    assert pid.value == ID_WINDOWS


def test_ico_do_executavel(tmp_path):
    pytest.importorskip("PIL")
    from PIL import Image
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "ferramentas"))
    from gerar_icone import gerar
    ico = gerar(tmp_path)
    with Image.open(ico) as im:
        assert {(16, 16), (32, 32), (48, 48), (256, 256)} <= set(im.info["sizes"])
