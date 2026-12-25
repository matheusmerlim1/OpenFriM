"""Tempo r35: figuras do relatório com menos trabalho na linha da tela — (1) interface/janela/captura.imagem lê o
plotter fora da tela em RGBA e descarta o alfa (os pixels do screenshot RGB, ~1/3 mais rápido no driver medido);
(2) o recorte do branco (aparar) e a cópia do array vão para a thread do PNG (png_fundo.gravar(preparar=,
copiar=False)); (3) os metadados do cache de figuras (.pkl) também (png_fundo.em_fundo). Relatório do andaime dos
usuários simulados: as 850 imagens e o .docx/.pptx/.sm iguais aos de antes."""
import os
import pickle

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _plotter():
    import pyvista as pv
    pl = pv.Plotter(off_screen=True, window_size=(420, 260))
    pl.set_background("white")
    for k in range(6):
        pl.add_mesh(pv.Tube(pointa=(0, 0, k), pointb=(4, 1, k), radius=0.08, n_sides=10), color=(k / 6, 0.3, 0.6))
    pl.add_point_labels(np.array([[1.0, 0, 0], [3, 1, 2]]), ["a", "bb"], font_size=14)
    return pl


@pytest.mark.parametrize("angulo", [None, "iso"])
def test_captura_igual_ao_screenshot(angulo):
    from interface.janela import captura as CA
    a, b = _plotter(), _plotter()
    try:
        if angulo:
            a.view_isometric()
            b.view_isometric()
        ref = a.screenshot(None, return_img=True)
        img = CA.imagem(b)                                       # 1º desenho pedido, como o screenshot
        assert img.shape == ref.shape and np.array_equal(img, ref)
        b.camera.azimuth += 30
        b._first_time = True                                     # como plotter_lote.recomecar_camera
        a.camera.azimuth += 30
        a._first_time = True
        assert np.array_equal(CA.imagem(b), a.screenshot(None, return_img=True))
    finally:
        a.close()
        b.close()


def test_aparada_igual_ao_recorte_de_antes():
    from PIL import Image
    from interface.janela import captura as CA
    from nucleo.pptx_analises import aparar
    pl = _plotter()
    try:
        img = CA.imagem(pl)
    finally:
        pl.close()
    im = Image.fromarray(np.ascontiguousarray(img))              # o código de antes (imagem_analise, r13)
    rgb = im.convert("RGB")
    out = aparar(rgb)
    antes = im if out is rgb else out
    novo = CA.aparada(img)
    assert novo.size == antes.size and novo.tobytes() == antes.tobytes() and novo.size != im.size
    branca = np.full((30, 40, 3), 255, np.uint8)
    assert CA.aparada(branca).size == (40, 30)                    # toda branca: a imagem inteira


def test_gravar_preparar_no_fundo(tmp_path):
    from nucleo import png_fundo as PF
    img = np.zeros((20, 30, 4), np.uint8)
    img[5:9, 6:20, :3] = 200
    with PF.lote():
        PF.gravar(img[:, :, :3], tmp_path / "a.png", preparar=lambda x: np.ascontiguousarray(x), copiar=False)
    PF.gravar(np.ascontiguousarray(img[:, :, :3]), tmp_path / "b.png")
    assert (tmp_path / "a.png").read_bytes() == (tmp_path / "b.png").read_bytes()


def test_em_fundo_e_esperar(tmp_path):
    import threading
    from nucleo import png_fundo as PF
    feito = threading.Event()
    alvo = tmp_path / "m.pkl"

    def gravar():
        feito.wait(5)
        alvo.write_bytes(pickle.dumps({"ok": 1}))
    with PF.lote():
        PF.em_fundo(gravar, alvo)
        assert not alvo.exists()
        feito.set()
        PF.esperar(alvo)
        assert pickle.loads(alvo.read_bytes()) == {"ok": 1}
    PF.em_fundo(lambda: (tmp_path / "fora.txt").write_text("x"))   # fora de um lote: na hora
    assert (tmp_path / "fora.txt").exists()
