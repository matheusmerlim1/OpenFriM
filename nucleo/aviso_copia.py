"""Aviso leve enquanto nucleo/copia_local copia a versão nova da rede (~543 MB, ~20 s sem nenhum retorno visual).

Roda ANTES de carregar Qt (que viria pela rede): janela Win32 nativa feita só com ctypes — uma janela "STATIC"
(classe pronta do Windows, sem procedimento de janela próprio) em primeiro plano, numa thread que também trata as
mensagens dela. Mostra o texto e o andamento (MB copiados de MB totais). Qualquer falha (não é Windows, sem
desktop, erro de API) → sem aviso, a cópia segue igual. Só biblioteca padrão.

uso:  with Aviso("Preparando…") as av:  av.andamento(copiados, total)
Desligar: OPENFRIM_AVISO_COPIA=0.
"""
from __future__ import annotations

import os
import sys
import threading
import time

VARIAVEL = "OPENFRIM_AVISO_COPIA"
CLASSE = "STATIC"
LARG, ALT = 480, 96
_WS_POPUP, _WS_VISIBLE, _WS_BORDER, _SS_CENTER = 0x80000000, 0x10000000, 0x00800000, 0x1
_WS_EX_TOPMOST, _WS_EX_TOOLWINDOW = 0x8, 0x80
_WM_SETFONT, _PM_REMOVE, _DEFAULT_GUI_FONT = 0x30, 0x1, 17


def ativo() -> bool:
    """Há como mostrar o aviso: Windows e não desligado pela variável."""
    return sys.platform == "win32" and os.environ.get(VARIAVEL, "") != "0"


def texto_andamento(base: str, copiados: int, total: int) -> str:
    """Texto da janela: a frase + "123 de 543 MB (23 %)" (sem total conhecido: só os MB copiados)."""
    mb = copiados / 2 ** 20
    if total > 0:
        return f"{base}\n{mb:.0f} de {total / 2 ** 20:.0f} MB ({min(100, 100 * copiados // total)} %)"
    return f"{base}\n{mb:.0f} MB copiados"


class Aviso:
    """Janela de aviso numa thread própria; andamento() troca o texto; sair do `with` fecha. Nunca levanta erro."""

    def __init__(self, texto: str, intervalo: float = 0.05):
        self.base = texto
        self.texto = texto
        self.intervalo = intervalo
        self.hwnd = None                    # preenchido pela thread quando a janela existe
        self._fim = threading.Event()
        self._pronta = threading.Event()
        self._th = None

    def __enter__(self):
        if ativo():
            self._th = threading.Thread(target=self._rodar, name="aviso-copia", daemon=True)
            self._th.start()
            self._pronta.wait(2.0)          # janela na tela antes de a cópia começar (ou desistiu)
        return self

    def andamento(self, copiados: int, total: int) -> None:
        self.texto = texto_andamento(self.base, copiados, total)

    def __exit__(self, *exc):
        self._fim.set()
        if self._th is not None:
            self._th.join(2.0)
        return False

    def _rodar(self):
        try:
            self._janela()
        except Exception:  # noqa: BLE001 — aviso é cortesia: qualquer falha, sem aviso
            pass
        finally:
            self._pronta.set()

    def _janela(self):
        import ctypes
        from ctypes import wintypes as W
        u32, g32 = ctypes.windll.user32, ctypes.windll.gdi32
        u32.CreateWindowExW.restype = W.HWND
        u32.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, ctypes.c_int, ctypes.c_int,
                                        ctypes.c_int, ctypes.c_int, W.HWND, W.HMENU, W.HINSTANCE, W.LPVOID]
        u32.SetWindowTextW.argtypes = [W.HWND, W.LPCWSTR]
        u32.SendMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
        u32.PeekMessageW.argtypes = [ctypes.POINTER(W.MSG), W.HWND, W.UINT, W.UINT, W.UINT]
        u32.TranslateMessage.argtypes = [ctypes.POINTER(W.MSG)]
        u32.DispatchMessageW.argtypes = [ctypes.POINTER(W.MSG)]
        u32.DestroyWindow.argtypes = [W.HWND]
        g32.GetStockObject.restype = W.HGDIOBJ
        x = max(0, (u32.GetSystemMetrics(0) - LARG) // 2)
        y = max(0, (u32.GetSystemMetrics(1) - ALT) // 2)
        mostrado = self.texto
        h = u32.CreateWindowExW(_WS_EX_TOPMOST | _WS_EX_TOOLWINDOW, CLASSE, "\n" + mostrado,
                                _WS_POPUP | _WS_VISIBLE | _WS_BORDER | _SS_CENTER, x, y, LARG, ALT,
                                None, None, None, None)
        if not h:
            return
        try:
            u32.SendMessageW(h, _WM_SETFONT, g32.GetStockObject(_DEFAULT_GUI_FONT), 1)
            self.hwnd = h
            self._pronta.set()
            msg = W.MSG()
            while not self._fim.is_set():
                while u32.PeekMessageW(ctypes.byref(msg), None, 0, 0, _PM_REMOVE):
                    u32.TranslateMessage(ctypes.byref(msg))
                    u32.DispatchMessageW(ctypes.byref(msg))
                if self.texto != mostrado:
                    mostrado = self.texto
                    u32.SetWindowTextW(h, "\n" + mostrado)
                time.sleep(self.intervalo)
        finally:
            self.hwnd = None
            u32.DestroyWindow(h)
