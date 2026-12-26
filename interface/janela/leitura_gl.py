"""Pixels do plotter fora da tela lidos sem esperar a cópia (rodada 41 de tempo, 26/dez).

A leitura do vtkWindowToImageFilter (captura.imagem) chama glReadPixels do buffer da frente (o DisplayFramebuffer
do VTK, já resolvido) para a memória do processo: no driver da máquina medida (Intel UHD 770) 1400 × 720 px levam
~6,3 ms PARADOS na linha da tela, com a GPU livre — e o relatório do andaime faz ~690 capturas. Aqui o mesmo
glReadPixels (RGBA, 8 bits, do mesmo framebuffer e da mesma cor) vai para um pixel buffer object com glFlush: a
cópia corre na GPU enquanto a linha da tela desenha a figura/ângulo seguinte, e receber() só mapeia o buffer
(~0,2 ms). Os bytes são os mesmos do filtro (ordem de baixo para cima, como o OpenGL; quem recebe vira a imagem).
O estado do OpenGL que o VTK guarda (framebuffer de leitura, buffer de leitura, pack buffer) volta ao que era.
Fora do Windows, sem as funções do OpenGL ou com o estado de empacotamento fora do padrão: pedir() devolve None
(quem chama lê pelo caminho de sempre)."""
from __future__ import annotations

import ctypes
import sys

import numpy as np

GL_UNSIGNED_BYTE, GL_RGBA = 0x1401, 0x1908
GL_READ_BUFFER, GL_COLOR_ATTACHMENT0 = 0x0C02, 0x8CE0
GL_READ_FRAMEBUFFER, GL_READ_FRAMEBUFFER_BINDING = 0x8CA8, 0x8CAA
GL_PIXEL_PACK_BUFFER, GL_PIXEL_PACK_BUFFER_BINDING = 0x88EB, 0x88ED
GL_STREAM_READ, GL_MAP_READ_BIT = 0x88E1, 0x0001
GL_PACK_ROW_LENGTH, GL_PACK_SKIP_ROWS, GL_PACK_SKIP_PIXELS, GL_PACK_ALIGNMENT = 0x0D02, 0x0D03, 0x0D04, 0x0D05

_gl: dict = {}                # funções do OpenGL (carregadas 1× com um contexto corrente); {"ok": False} = sem


def _carregar() -> dict | None:
    """Funções do OpenGL por ctypes (opengl32 + wglGetProcAddress). None = indisponível."""
    if _gl:
        return _gl if _gl.get("ok") else None
    _gl["ok"] = False
    if sys.platform != "win32":
        return None
    try:
        dll = ctypes.WinDLL("opengl32")
        gpa = dll.wglGetProcAddress
        gpa.restype, gpa.argtypes = ctypes.c_void_p, [ctypes.c_char_p]
        u, i, sz, vp = ctypes.c_uint, ctypes.c_int, ctypes.c_ssize_t, ctypes.c_void_p

        def ext(nome, res, *args):
            p = gpa(nome)
            if not p or p in (1, 2, 3, -1):
                raise OSError(nome)
            return ctypes.WINFUNCTYPE(res, *args)(p)
        f = {"bind_fb": ext(b"glBindFramebuffer", None, u, u),
             "gen": ext(b"glGenBuffers", None, i, ctypes.POINTER(u)),
             "bind_buf": ext(b"glBindBuffer", None, u, u),
             "dados": ext(b"glBufferData", None, u, sz, vp, u),
             "mapear": ext(b"glMapBufferRange", vp, u, sz, sz, u),
             "desmapear": ext(b"glUnmapBuffer", ctypes.c_ubyte, u)}
        dll.glReadPixels.argtypes = [i, i, i, i, u, u, vp]
        dll.glReadPixels.restype = None
        dll.glGetIntegerv.argtypes = [u, ctypes.POINTER(i)]
        dll.glGetIntegerv.restype = None
        dll.glReadBuffer.argtypes = [u]
        dll.glReadBuffer.restype = None
        dll.glFlush.restype = None
        dll.glGetError.restype = u
        f.update(ler=dll.glReadPixels, inteiro=dll.glGetIntegerv, buffer_leitura=dll.glReadBuffer,
                 flush=dll.glFlush, erro=dll.glGetError)
    except (OSError, AttributeError):
        return None
    _gl.update(f, ok=True)
    return _gl


def _int(f, nome) -> int:
    v = ctypes.c_int(0)
    f["inteiro"](nome, ctypes.byref(v))
    return v.value


class Pedido:
    """Leitura em andamento: o pack buffer `buf` do plotter `pl` com w × h pixels RGBA."""
    __slots__ = ("pl", "buf", "w", "h")

    def __init__(self, pl, buf: int, w: int, h: int):
        self.pl, self.buf, self.w, self.h = pl, buf, w, h


def _buffer(f, pl, n: int) -> int:
    """Um dos 2 pack buffers do plotter (alternados: um pode estar com a leitura anterior), com n bytes."""
    st = getattr(pl, "_ofm_pbo", None)
    if st is None:
        ids = (ctypes.c_uint * 2)()
        f["gen"](2, ids)
        st = pl._ofm_pbo = {"ids": [int(ids[0]), int(ids[1])], "n": [0, 0], "prox": 0}
    k = st["prox"]
    st["prox"] = 1 - k
    if st["n"][k] != n:
        f["bind_buf"](GL_PIXEL_PACK_BUFFER, st["ids"][k])
        f["dados"](GL_PIXEL_PACK_BUFFER, n, None, GL_STREAM_READ)
        st["n"][k] = n
    return st["ids"][k]


def pedir(pl) -> Pedido | None:
    """Pede os pixels RGBA do buffer da frente (o que o filtro do pyvista leria agora) sem esperar. None = não dá."""
    f = _carregar()
    if f is None:
        return None
    rw = pl.render_window
    fbo = rw.GetDisplayFramebuffer() if rw is not None else None
    if fbo is None:
        return None
    pl._make_render_window_current()
    w, h = (int(x) for x in rw.GetSize())
    if w <= 0 or h <= 0 or any(_int(f, p) for p in (GL_PACK_ROW_LENGTH, GL_PACK_SKIP_ROWS, GL_PACK_SKIP_PIXELS)):
        return None
    al = _int(f, GL_PACK_ALIGNMENT)
    if al <= 0 or (4 * w) % al:
        return None
    f["erro"]()                                          # erro antigo de outro trecho não é nosso
    pack, leit = _int(f, GL_PIXEL_PACK_BUFFER_BINDING), _int(f, GL_READ_FRAMEBUFFER_BINDING)
    buf = _buffer(f, pl, 4 * w * h)
    f["bind_fb"](GL_READ_FRAMEBUFFER, int(fbo.GetFBOIndex()))
    rb = _int(f, GL_READ_BUFFER)
    f["buffer_leitura"](GL_COLOR_ATTACHMENT0)
    f["bind_buf"](GL_PIXEL_PACK_BUFFER, buf)
    f["ler"](0, 0, w, h, GL_RGBA, GL_UNSIGNED_BYTE, None)
    f["buffer_leitura"](rb)
    f["bind_fb"](GL_READ_FRAMEBUFFER, leit)
    f["bind_buf"](GL_PIXEL_PACK_BUFFER, pack)
    f["flush"]()                                         # a cópia começa já (sem isto, só no mapear)
    if f["erro"]():
        return None
    return Pedido(pl, buf, w, h)


def receber(ped: Pedido) -> np.ndarray | None:
    """Os pixels do pedido: array (h, w, 4) de baixo para cima (como o OpenGL). None = falhou (ler de novo)."""
    f = _carregar()
    if f is None:
        return None
    ped.pl._make_render_window_current()
    pack = _int(f, GL_PIXEL_PACK_BUFFER_BINDING)
    n = 4 * ped.w * ped.h
    f["bind_buf"](GL_PIXEL_PACK_BUFFER, ped.buf)
    out = None
    try:
        p = f["mapear"](GL_PIXEL_PACK_BUFFER, 0, n, GL_MAP_READ_BIT)
        if p:
            out = np.empty((ped.h, ped.w, 4), np.uint8)
            ctypes.memmove(out.ctypes.data, p, n)
            if not f["desmapear"](GL_PIXEL_PACK_BUFFER):
                out = None                               # conteúdo perdido durante o mapeamento (raro): de novo
    finally:
        f["bind_buf"](GL_PIXEL_PACK_BUFFER, pack)
    return out
