"""Imagem do plotter fora da tela para as figuras do relatório (rodada 35 de tempo, 25/dez).

O screenshot do pyvista lê o buffer da frente em RGB (vtkWindowToImageFilter): no driver OpenGL da máquina medida
(Intel UHD 770) ler 1400 × 720 px em RGBA e descartar o alfa custa ~2,6 ms e em RGB ~3,9 ms — os mesmos pixels
(o RGB que o filtro devolve é o RGBA sem o alfa). O relatório do andaime faz ~690 capturas. `imagem(pl)` faz o
mesmo que pl.screenshot(None, return_img=True) (1º desenho pedido se ainda não desenhado, janela corrente, escala 1,
fundo opaco) e devolve uma VISTA (altura, largura, 3) do array RGBA novo; o que não for o caso simples (fundo
transparente, escala ≠ 1, plotter fechado) vai pelo screenshot de sempre.
Rodada 41: imagem_depois(pl, entregar) — dentro de leituras() os pixels vão para a GPU copiar (leitura_gl) e são
entregues na captura seguinte (ou em terminar()/fim do bloco), com a linha da tela já desenhando outra coisa: a
espera de ~6 ms por captura some. No máximo uma leitura pendente; a ordem das entregas é a das capturas. Quem fecha
ou muda o tamanho de um plotter (plotter_lote) ou procura uma figura já gravada (cache_figuras) chama terminar()."""
from __future__ import annotations

from contextlib import contextmanager

_pend: list = []              # [(leitura_gl.Pedido, entregar)] — no máximo 1
_estado = {"nivel": 0}


def _simples(pl) -> bool:
    return not (pl.render_window is None or pl._theme.transparent_background or pl.image_scale != 1
                or not getattr(pl, "off_screen", False))


def imagem(pl):
    """Os pixels RGB de pl.screenshot(None, return_img=True), lidos em RGBA (vista sem cópia do array novo)."""
    from pyvista.plotting.utilities.regression import image_from_window
    if not _simples(pl):
        return pl.screenshot(None, return_img=True)
    _primeiro(pl)
    pl._make_render_window_current()
    rgba = image_from_window(pl.render_window, ignore_alpha=False)
    if rgba.ndim != 3 or rgba.shape[2] != 4:
        return pl.screenshot(None, return_img=True)
    return rgba[:, :, :3]


def _primeiro(pl) -> None:
    """Como o screenshot: fundo opaco e o 1º desenho pedido."""
    pl.image_transparent_background = False
    if pl._first_time:
        pl._on_first_render_request()
        pl.render()


@contextmanager
def leituras():
    """Bloco em que imagem_depois não espera a cópia dos pixels (aninhável); no fim, tudo entregue."""
    _estado["nivel"] += 1
    try:
        yield
    finally:
        _estado["nivel"] -= 1
        if not _estado["nivel"]:
            terminar()


def imagem_depois(pl, entregar) -> None:
    """entregar(img) com img = imagem(pl) (vista RGB): na hora fora de leituras(); dentro, na próxima captura."""
    if not _estado["nivel"] or not _simples(pl):
        terminar()
        entregar(imagem(pl))
        return
    from interface.janela import leitura_gl as LG
    _primeiro(pl)
    ped = LG.pedir(pl)
    if ped is None:
        terminar()
        entregar(imagem(pl))
        return
    antes = _pend[:]
    _pend[:] = [(ped, entregar)]
    for p, e in antes:
        _entregar(p, e)
    if antes:
        pl._make_render_window_current()


def terminar() -> None:
    """Entrega a leitura pendente (se houver)."""
    while _pend:
        p, e = _pend.pop(0)
        _entregar(p, e)


def _entregar(ped, entregar) -> None:
    from interface.janela import leitura_gl as LG
    rgba = LG.receber(ped)
    if rgba is None:
        raise RuntimeError("leitura dos pixels da figura perdida (OpenGL)")
    entregar(rgba[::-1, :, :3])                          # de cima para baixo, sem o alfa (vista, como imagem())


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
