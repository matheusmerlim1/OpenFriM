"""Associação de arquivos no Windows (pedido de 15/dez: "ao clicar no documento o windows tem que reconhecer o programa
para abrir ele"): o modelo do OpenFriM (.$2k) e o texto do SAP2000 (.s2k) abrem com dois cliques no OpenFriM.

Tudo em HKEY_CURRENT_USER\\Software\\Classes (sem pedir administrador): o ProgID "OpenFriM.Modelo" (ícone e comando
"OpenFriM.exe" "%1") e, em cada extensão, OpenWithProgids (aparece no "Abrir com") e o padrão — só se a extensão não
tiver outro programa (não toma o .$2k do SAP2000 de quem já o usa). O programa registra a cada início (versão
instalada pelo .exe: o caminho acompanha a pasta) e o instalador também; o desinstalador tira."""
from __future__ import annotations

import sys

PROGID = "OpenFriM.Modelo"
EXTENSOES = (".$2k", ".s2k")
CLASSES = r"Software\Classes"


def comando(exe: str) -> str:
    return f'"{exe}" "%1"'


def registrar(exe: str, raiz: str = CLASSES, extensoes=EXTENSOES) -> dict:
    """Grava o ProgID e liga as extensões. Devolve {extensão: True se o OpenFriM ficou como padrão}."""
    import winreg
    H = winreg.HKEY_CURRENT_USER
    with winreg.CreateKey(H, rf"{raiz}\{PROGID}") as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "Modelo estrutural (OpenFriM)")
    with winreg.CreateKey(H, rf"{raiz}\{PROGID}\DefaultIcon") as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, f'"{exe}",0')
    with winreg.CreateKey(H, rf"{raiz}\{PROGID}\shell\open\command") as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, comando(exe))
    padrao = {}
    for ext in extensoes:
        with winreg.CreateKey(H, rf"{raiz}\{ext}\OpenWithProgids") as k:
            winreg.SetValueEx(k, PROGID, 0, winreg.REG_NONE, b"")
        with winreg.CreateKey(H, rf"{raiz}\{ext}") as k:
            try:
                atual = winreg.QueryValueEx(k, "")[0]
            except FileNotFoundError:
                atual = ""
            if not atual or atual == PROGID:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, PROGID)
                padrao[ext] = True
            else:
                padrao[ext] = False
    if raiz == CLASSES:
        avisar_explorer()
    return padrao


def remover(raiz: str = CLASSES, extensoes=EXTENSOES) -> None:
    """Tira o ProgID e as ligações do OpenFriM (as de outros programas ficam)."""
    import winreg
    H = winreg.HKEY_CURRENT_USER
    for ext in extensoes:
        try:
            with winreg.OpenKey(H, rf"{raiz}\{ext}\OpenWithProgids", 0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, PROGID)
        except FileNotFoundError:
            pass
        try:
            with winreg.OpenKey(H, rf"{raiz}\{ext}", 0, winreg.KEY_ALL_ACCESS) as k:
                if winreg.QueryValueEx(k, "")[0] == PROGID:
                    winreg.DeleteValue(k, "")
        except FileNotFoundError:
            pass
    for sub in (r"\shell\open\command", r"\shell\open", r"\shell", r"\DefaultIcon", ""):
        try:
            winreg.DeleteKey(H, rf"{raiz}\{PROGID}{sub}")
        except FileNotFoundError:
            pass
    if raiz == CLASSES:
        avisar_explorer()


def avisar_explorer() -> None:
    """SHChangeNotify(SHCNE_ASSOCCHANGED): o Explorer redesenha os ícones e passa a usar a associação nova."""
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
    except (AttributeError, OSError):
        pass


def no_inicio() -> None:
    """Chamado pelo programa ao abrir: só o executável instalado (não o "python opensees_interface.py")."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return
    from nucleo.copia_local import executavel_origem
    try:
        registrar(executavel_origem())               # cópia local do exe da rede: o .$2k abre pela rede (versão nova)
    except OSError:
        pass
