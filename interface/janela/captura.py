"""Imagem do plotter fora da tela para as figuras do relatório (rodada 35 de tempo, 25/dez).

O screenshot do pyvista lê o buffer da frente em RGB (vtkWindowToImageFilter): no driver OpenGL da máquina medida
(Intel UHD 770) ler 1400 × 720 px em RGBA e descartar o alfa custa ~2,6 ms e em RGB ~3,9 ms — os mesmos pixels
(o RGB que o filtro devolve é o RGBA sem o alfa). O relatório do andaime faz ~690 capturas. `imagem(pl)` faz o
mesmo que pl.screenshot(None, return_img=True) (1º desenho pedido se ainda não desenhado, janela corrente, escala 1,
fundo opaco) e devolve uma VISTA (altura, largura, 3) do array RGBA novo; o que não for o caso simples (fundo
transparente, escala ≠ 1, plotter fechado) vai pelo screenshot de sempre."""
from __future__ import annotations


def imagem(pl):
    """Os pixels RGB de pl.screenshot(None, return_img=True), lidos em RGBA (vista sem cópia do array novo)."""
    from pyvista.plotting.utilities.regression import image_from_window
    if pl.render_window is None or pl._theme.transparent_background or pl.image_scale != 1 \
            or not getattr(pl, "off_screen", False):
        return pl.screenshot(None, return_img=True)
    pl.image_transparent_background = False
    if pl._first_time:                                   # como o screenshot: o 1º desenho pedido
        pl._on_first_render_request()
        pl.render()
    pl._make_render_window_current()
    rgba = image_from_window(pl.render_window, ignore_alpha=False)
    if rgba.ndim != 3 or rgba.shape[2] != 4:
        return pl.screenshot(None, return_img=True)
    return rgba[:, :, :3]


def continua(img):
    """A imagem como array contíguo (a vista RGB do RGBA vira um array RGB próprio) — na thread do PNG."""
    import numpy as np
    return np.ascontiguousarray(img)


def aparada(img):
    """Sem o branco em volta (pptx_analises.aparar), como imagem_analise(aparar=True) fazia na linha do desenho
    (rodada 13): toda branca = a imagem inteira. Na thread do PNG (r35)."""
    from PIL import Image
    from nucleo.pptx_analises import aparar
    im = Image.fromarray(continua(img))
    rgb = im.convert("RGB")
    out = aparar(rgb)
    return im if out is rgb else out
