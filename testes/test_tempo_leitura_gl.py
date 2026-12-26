"""Tempo r41: pixels das figuras do relatório lidos sem esperar a cópia (interface/janela/leitura_gl e
captura.imagem_depois) — o glReadPixels do buffer da frente vai para um pixel buffer object e é entregue na captura
seguinte. Os pixels são os do screenshot (vários desenhos seguidos, tamanho ímpar, troca de tamanho, dois plotters),
o estado do OpenGL que o VTK guarda fica como era, as entregas saem na ordem das capturas, nada fica pendente ao
fechar/redimensionar um plotter do lote, e sem a leitura adiada (fora de leituras() ou pedir() = None) tudo é na
hora. Relatório do andaime do usuário simulado: comando Relatório 16,6 → 12,6 s, os 853 arquivos iguais."""
import os
import sys

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="leitura adiada só no Windows (opengl32)")


def _plotter(tam=(421, 263), n=6):
    import pyvista as pv
    pl = pv.Plotter(off_screen=True, window_size=tam)
    pl.set_background("white")
    for k in range(n):
        pl.add_mesh(pv.Tube(pointa=(0, 0, k), pointb=(4, 1, k), radius=0.08, n_sides=10), color=(k / n, 0.3, 0.6))
    pl.add_point_labels(np.array([[1.0, 0, 0], [3, 1, 2]]), ["a", "bb"], font_size=14)
    return pl


def _girar(pl, graus):
    pl.camera.azimuth += graus
    pl._first_time = True                                        # como plotter_lote.recomecar_camera


def test_pedir_receber_igual_ao_screenshot_em_desenhos_seguidos():
    from interface.janela import captura as CA, leitura_gl as LG
    a, b = _plotter(), _plotter()
    try:
        for k in range(5):                                       # os 2 buffers alternados, várias vezes
            CA._primeiro(b)
            ped = LG.pedir(b)
            assert ped is not None
            ref = a.screenshot(None, return_img=True)
            img = LG.receber(ped)[::-1, :, :3]
            assert img.shape == ref.shape and np.array_equal(img, ref), k
            _girar(a, 25)
            _girar(b, 25)
        assert np.array_equal(CA.imagem(b), a.screenshot(None, return_img=True))   # estado do VTK intacto
    finally:
        a.close()
        b.close()


def test_imagem_depois_entrega_na_captura_seguinte_e_na_ordem():
    from interface.janela import captura as CA
    a, b = _plotter(), _plotter()
    refs, got = [], []
    try:
        with CA.leituras():
            for k in range(4):
                refs.append(a.screenshot(None, return_img=True).copy())
                CA.imagem_depois(b, lambda img, k=k: got.append((k, np.ascontiguousarray(img))))
                assert [g[0] for g in got] == list(range(k))      # a desta captura ainda não veio
                _girar(a, 40)
                _girar(b, 40)
            assert len(got) == 3
        assert [g[0] for g in got] == [0, 1, 2, 3]                # o fim do bloco entrega a última
        for (k, img), ref in zip(got, refs):
            assert np.array_equal(img, ref), k
    finally:
        a.close()
        b.close()


def test_dois_plotters_e_cena_mudando_depois_do_pedido():
    import pyvista as pv
    from interface.janela import captura as CA
    a, b, c = _plotter(), _plotter(), _plotter((300, 200), 3)
    got = []
    try:
        with CA.leituras():
            ref_b = a.screenshot(None, return_img=True).copy()
            CA.imagem_depois(b, lambda img: got.append(np.ascontiguousarray(img)))
            b.clear()                                            # a cena muda e é desenhada de novo antes da entrega
            b.add_mesh(pv.Sphere(), color="red")
            b.render()
            ref_c = c.screenshot(None, return_img=True).copy()
            _girar(c, 0)
            CA.imagem_depois(c, lambda img: got.append(np.ascontiguousarray(img)))
        assert np.array_equal(got[0], ref_b) and np.array_equal(got[1], ref_c)
    finally:
        for p in (a, b, c):
            p.close()


def test_fora_de_leituras_e_sem_pedido_na_hora(monkeypatch):
    from interface.janela import captura as CA, leitura_gl as LG
    pl = _plotter()
    got = []
    try:
        CA.imagem_depois(pl, got.append)                         # fora do bloco: na hora
        assert len(got) == 1
        _girar(pl, 30)
        monkeypatch.setattr(LG, "pedir", lambda p: None)
        with CA.leituras():
            CA.imagem_depois(pl, got.append)                     # sem leitura adiada: na hora
            assert len(got) == 2
        ref = pl.screenshot(None, return_img=True)
        assert np.array_equal(np.ascontiguousarray(got[1]), ref)
    finally:
        pl.close()


def test_lote_entrega_antes_de_redimensionar_e_fechar():
    import pyvista as pv
    from interface.janela import captura as CA, plotter_lote as PL

    class J:
        pass
    j = J()
    got = []
    with PL.lote(j), CA.leituras():
        pl = PL.novo(j, (320, 210))
        pl.add_mesh(pv.Cube(), color="blue")
        ref = pl.screenshot(None, return_img=True).copy()
        pl._first_time = True
        CA.imagem_depois(pl, lambda img: got.append(np.ascontiguousarray(img)))
        PL.devolver(j, pl)
        assert not got
        PL.novo(j, (500, 300))                                   # outro tamanho: o livre muda de tamanho
        assert len(got) == 1 and np.array_equal(got[0], ref)
        assert not CA._pend
