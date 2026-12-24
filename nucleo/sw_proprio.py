"""SOLIDWORKS PRÓPRIO do OpenFriM, numa ÁREA DE TRABALHO VIRTUAL separada (09/dez, pedido do usuário).

O usuário trabalha no SOLIDWORKS dele na área de trabalho atual. A automação (ler peça soldada, extrair a biblioteca
de perfis) NUNCA se liga a esse SOLIDWORKS (nada de GetActiveObject): abre um processo SLDWORKS.exe só dela e manda
todas as janelas desse processo (tela de abertura, janela principal, diálogos que aparecerem depois) para a área
virtual AREA (padrão 4; OPENFRIM_SW_AREA muda), sem foco. Um vigia em segundo plano repete isso enquanto a instância
estiver em uso, porque o Windows abre as janelas novas na área ATUAL.

Registro em ~/.openfrim/sw_proprio.json = {pid: início do processo} — o PID sozinho não basta (o Windows reaproveita
PIDs; um SOLIDWORKS que o usuário abre ao mesmo tempo também é "novo"). Só a instância registrada aqui é fechada.
Sem pyvda (pip install pyvda) a instância abre minimizada e sem foco na área atual."""
from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from pathlib import Path

AREA = int(os.environ.get("OPENFRIM_SW_AREA", "4") or 4)
REGISTRO = Path.home() / ".openfrim" / "sw_proprio.json"
ESPERA_SAIDA = 30.0                      # s: depois do ExitApp, tempo até encerrar a instância própria que não saiu
_vigias: dict[int, threading.Event] = {}


# ---------------------------------------------------------------- processos

def processo(pid: int):
    """(início do processo em s, PID do pai) ou None se não existe."""
    import ctypes
    from ctypes import wintypes as wt
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    h = k32.OpenProcess(0x1000, False, int(pid))                     # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        t = [wt.FILETIME() for _ in range(4)]
        if not k32.GetProcessTimes(h, *[ctypes.byref(x) for x in t]):
            return None
        inicio = ((t[0].dwHighDateTime << 32) | t[0].dwLowDateTime) / 1e7
    finally:
        k32.CloseHandle(h)

    class PE(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                    ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                    ("szExeFile", ctypes.c_wchar * 260)]
    pai = 0
    snap = k32.CreateToolhelp32Snapshot(2, 0)
    if snap not in (0, -1, ctypes.c_void_p(-1).value):
        try:
            pe = PE()
            pe.dwSize = ctypes.sizeof(PE)
            ok = k32.Process32FirstW(snap, ctypes.byref(pe))
            while ok:
                if pe.th32ProcessID == int(pid):
                    pai = int(pe.th32ParentProcessID)
                    break
                ok = k32.Process32NextW(snap, ctypes.byref(pe))
        finally:
            k32.CloseHandle(snap)
    return inicio, pai


def ler_registro() -> dict[int, float]:
    try:
        return {int(k): float(v) for k, v in json.loads(REGISTRO.read_text(encoding="utf-8")).items()}
    except Exception:  # noqa: BLE001
        return {}


def gravar_registro(reg: dict) -> None:
    REGISTRO.parent.mkdir(parents=True, exist_ok=True)
    REGISTRO.write_text(json.dumps({str(k): v for k, v in reg.items()}), encoding="utf-8")


def meus() -> set[int]:
    """PIDs da instância própria ainda vivos (mesmo início de processo gravado ao abrir)."""
    out = set()
    for pid, ini in ler_registro().items():
        p = processo(pid)
        if p and abs(p[0] - ini) < 1.0:
            out.add(pid)
    return out


# ---------------------------------------------------------------- área de trabalho virtual

def janelas(pid: int) -> list[int]:
    """Janelas de topo do processo (visíveis ou não)."""
    import win32gui
    import win32process
    out = []

    def cb(h, _):
        try:
            if win32process.GetWindowThreadProcessId(h)[1] == pid:
                out.append(h)
        except Exception:  # noqa: BLE001
            pass
        return True
    win32gui.EnumWindows(cb, None)
    return out


def para_area(pid: int, area: int = AREA) -> int:
    """Manda as janelas visíveis do processo para a área virtual `area` (cria as áreas que faltarem), sem foco.
    Devolve quantas moveu. Sem pyvda: minimiza sem ativar."""
    import win32con
    import win32gui
    hs = [h for h in janelas(pid) if win32gui.IsWindowVisible(h)]
    try:
        from pyvda import AppView, VirtualDesktop, get_virtual_desktops
        while len(get_virtual_desktops()) < area:
            VirtualDesktop.create()
        alvo = VirtualDesktop(area)
    except Exception:  # noqa: BLE001 — sem pyvda / API de áreas indisponível
        for h in hs:
            try:
                win32gui.ShowWindow(h, win32con.SW_SHOWMINNOACTIVE)
            except Exception:  # noqa: BLE001
                pass
        return 0
    n = 0
    for h in hs:
        try:
            v = AppView(h)
            if v.desktop.number != alvo.number:
                v.move(alvo)
                n += 1
        except Exception:  # noqa: BLE001 — janela fechou / não é "app view"
            pass
    return n


def vigiar(pid: int, passo: float = 0.4) -> None:
    """Enquanto a instância estiver em uso: janela nova do processo vai para a área própria."""
    if pid in _vigias:
        return
    parar = threading.Event()
    _vigias[pid] = parar

    def laco():
        while not parar.is_set() and processo(pid):
            try:
                para_area(pid)
            except Exception:  # noqa: BLE001
                pass
            parar.wait(passo)
        _vigias.pop(pid, None)
    threading.Thread(target=laco, daemon=True, name=f"sw-area-{pid}").start()


def parar_vigia(pid: int) -> None:
    ev = _vigias.pop(pid, None)
    if ev:
        ev.set()


# ---------------------------------------------------------------- instância

def _rot(pids=None) -> dict:
    """{pid: SldWorks} da ROT — só dos pids pedidos (o objeto do SOLIDWORKS do usuário nem é pedido)."""
    from . import sw_com
    return sw_com.instancias(pids)


def _pids_rot() -> set[int]:
    from . import sw_com
    return sw_com.pids_abertos()


def executavel() -> str:
    import winreg
    clsid = winreg.QueryValue(winreg.HKEY_CLASSES_ROOT, r"SldWorks.Application\CLSID")
    cmd = winreg.QueryValue(winreg.HKEY_CLASSES_ROOT, rf"CLSID\{clsid}\LocalServer32")
    return cmd.split('"')[1] if cmd.startswith('"') else cmd.split(" /")[0]


def abrir(espera: float = 300.0, log=lambda t: None) -> int:
    """Abre um SOLIDWORKS só do OpenFriM na área virtual própria e devolve o PID quando ele responder."""
    antes = _pids_rot()
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 7                                               # SW_SHOWMINNOACTIVE: não rouba o foco
    log(f"abrindo um SOLIDWORKS próprio na área de trabalho {AREA}…")
    lancado = subprocess.Popen([executavel()], startupinfo=si).pid
    vigiar(lancado)                                                  # tela de abertura já vai para a área própria
    t0 = time.time()
    while time.time() - t0 < espera:
        for pid in sorted(_pids_rot() - antes):
            p = processo(pid)
            if not p or not (pid == lancado or p[1] == lancado):     # só o processo que EU lancei
                continue
            sw = _rot({pid}).get(pid)
            if sw is None:
                continue
            try:
                sw.GetUserPreferenceStringValue(8)                   # responde = terminou de carregar
            except Exception:  # noqa: BLE001
                continue
            gravar_registro({**{k: v for k, v in ler_registro().items() if k in meus()}, pid: p[0]})
            vigiar(pid)
            try:
                sw.Visible = False
            except Exception:  # noqa: BLE001
                pass
            return pid
        time.sleep(2.0)
    raise RuntimeError(f"o SOLIDWORKS próprio não respondeu em {espera:.0f} s")


def conectar(log=lambda t: None):
    """(sw, pid, criado): a instância própria viva, ou uma nova. Nunca o SOLIDWORKS do usuário."""
    proprios = meus()
    rot = _rot(proprios) if proprios else {}
    for pid in sorted(proprios):
        if pid in rot:
            vigiar(pid)
            return rot[pid], pid, False
    pid = abrir(log=log)
    return _rot({pid})[pid], pid, True


def fechar(pid: int) -> bool:
    """Fecha a instância própria (só se o PID estiver no registro, com o mesmo início de processo)."""
    if pid not in meus():
        return False
    inicio = ler_registro().get(pid)
    sw = _rot({pid}).get(pid)
    if sw is not None:
        try:
            sw.CloseAllDocuments(True)
            sw.ExitApp()
        except Exception:  # noqa: BLE001
            pass
    del sw
    # ExitApp às vezes não termina o processo (14/dez: ficou vivo com ~570 MB depois do teste) → espera e encerra
    t0 = time.time()
    while True:
        p = processo(pid)
        if not p or abs(p[0] - inicio) > 1.0:                           # saiu (ou o PID já é de outro processo)
            break
        if time.time() - t0 >= ESPERA_SAIDA:
            _encerrar(pid)
            break
        time.sleep(0.5)
    parar_vigia(pid)
    gravar_registro({k: v for k, v in ler_registro().items() if k != pid})
    return True


def _encerrar(pid: int) -> None:
    """Encerra o processo (só chamado para a instância PRÓPRIA, conferida pelo registro e pelo início)."""
    try:
        os.kill(int(pid), 9)                                            # Windows: TerminateProcess
    except OSError:
        pass
