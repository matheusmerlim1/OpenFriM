"""Vigia das janelas do SAP2000 aberto pelo runner (testes/sap_rodar_norma), erros-41: mesmo iniciado oculto
(ApplicationStart com Visible = False) o SAP2000 26 mostra janelas (abertura, log) na área de trabalho do usuário.
Enquanto o runner roda, a cada 0,1 s as janelas visíveis dos processos SAP2000 que ELE abriu (PIDs que não existiam
no início) vão para a área de trabalho virtual 3 (pyvda), sem foco e sem trazer nada para a frente; janela que o
pyvda não acha (sem vista de aplicativo: abertura, diálogos) vai para fora da tela, também sem ativar."""
from __future__ import annotations

import ctypes
import threading
from ctypes import wintypes

AREA = 3
FORA = -32000                                   # posição fora de qualquer monitor
_SWP = 0x0001 | 0x0004 | 0x0010 | 0x4000        # NOSIZE | NOZORDER | NOACTIVATE | ASYNCWINDOWPOS (não espera
#                                                 a janela de um SAP2000 ocupado responder)
_nomes: dict = {}


def _exe(pid: int) -> str:
    """Nome do executável do processo (memorizado por PID)."""
    if pid not in _nomes:
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, pid)            # PROCESS_QUERY_LIMITED_INFORMATION
        nome = ""
        if h:
            buf, n = ctypes.create_unicode_buffer(520), wintypes.DWORD(520)
            if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
                nome = buf.value.rsplit("\\", 1)[-1].lower()
            k32.CloseHandle(h)
        if not nome:                            # processo ainda subindo (ou sem acesso): tenta de novo depois
            return ""
        _nomes[pid] = nome
    return _nomes[pid]


def janelas_sap(antes: set) -> list[int]:
    """Janelas visíveis de processos SAP2000.exe cujo PID não está em `antes`."""
    u32 = ctypes.windll.user32
    out: list[int] = []
    proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(h, _):
        pid = wintypes.DWORD()
        u32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value not in antes and u32.IsWindowVisible(h) and _exe(pid.value) == "sap2000.exe":
            out.append(int(h))
        return True
    u32.EnumWindows(proto(cb), 0)
    return out


def _alvo():
    try:
        from pyvda import VirtualDesktop, get_virtual_desktops
        while len(get_virtual_desktops()) < AREA:
            VirtualDesktop.create()
        return VirtualDesktop(AREA)
    except Exception:
        return None


def mover(hs: list[int], alvo) -> None:
    u32 = ctypes.windll.user32
    for h in hs:
        try:
            from pyvda import AppView
            v = AppView(h)
            if v.desktop.number != alvo.number:
                v.move(alvo)
            continue
        except Exception:
            pass
        r = wintypes.RECT()
        u32.GetWindowRect(h, ctypes.byref(r))
        if r.left > FORA // 2:
            u32.SetWindowPos(h, 0, FORA, FORA, 0, 0, _SWP)


def vigiar(antes: set, passo: float = 0.1) -> threading.Event:
    """Thread que move as janelas dos SAP2000 novos até o Event devolvido ser marcado."""
    parar = threading.Event()
    antes = set(antes)

    def laco():
        alvo = _alvo()
        while not parar.is_set():
            try:
                mover(janelas_sap(antes), alvo)
            except Exception:
                pass
            parar.wait(passo)
    threading.Thread(target=laco, daemon=True).start()
    return parar
