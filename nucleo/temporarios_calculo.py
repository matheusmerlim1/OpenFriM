"""Pastas temporárias dos motores (Projeto.pasta_calculo) — r43 de tempo/organização.

Antes: tempfile.mkdtemp(prefix="openfrim-calculo-") + atexit. O atexit só roda na saída normal; processo encerrado à
força (teste interrompido pelo limite de tempo, agente parado, janela morta pelo gerenciador de tarefas) deixava a
pasta para sempre — ~1 900 em %TEMP% em uma semana. Agora:
- o nome leva o PID do dono: openfrim-calculo-<pid>-<aleatório>;
- a pasta é apagada quando o Projeto deixa de existir (weakref.finalize; também roda na saída normal);
- `limpar_orfas` (no pré-aquecimento da janela, em 2º plano) apaga as que sobraram: sem mudança há mais de 1 dia e
  com o dono morto. Nome antigo (sem PID): dono morto = nenhum processo Python/OpenFriM vivo começou antes de a
  pasta ser criada. Só diretórios com o prefixo; nada fora disso é tocado."""
from __future__ import annotations

import atexit
import os
import re
import shutil
import sys
import tempfile
import time
import weakref
from pathlib import Path

PREFIXO = "openfrim-calculo-"
IDADE_S = 86400.0                                   # 1 dia sem mudança
_PID = re.compile(r"^(\d+)-")                      # depois do prefixo (mkdtemp não usa "-" na parte aleatória)
_DONOS = ("python", "pythonw", "openfrim")          # executáveis que podem ter criado a pasta (nome antigo)


def nova(dono=None, prefixo: str = PREFIXO) -> Path:
    """Cria a pasta (com o PID deste processo no nome). Com `dono`, ela some junto com ele (e na saída); sem dono,
    na saída normal do processo (atexit). Outros prefixos: cópia da configuração da janela, sessão dos testes."""
    p = Path(tempfile.mkdtemp(prefix=f"{prefixo}{os.getpid()}-"))
    if dono is not None:
        weakref.finalize(dono, shutil.rmtree, str(p), True)
    else:
        atexit.register(shutil.rmtree, str(p), True)
    return p


def pid_do_nome(nome: str, prefixos=(PREFIXO,)) -> int | None:
    """PID gravado no nome da pasta (<prefixo><pid>-…, o prefixo mais longo que casar); None no nome antigo
    (<prefixo><aleatório>) ou fora dos prefixos."""
    ps = [p for p in prefixos if nome.startswith(p)]
    if not ps:
        return None
    m = _PID.match(nome[len(max(ps, key=len)):])
    return int(m.group(1)) if m else None


def _processos() -> list[tuple[int, str]]:
    """[(pid, executável em minúsculas)] dos processos vivos (Windows; [] fora dele ou se falhar)."""
    if sys.platform != "win32":
        return []
    import ctypes
    from ctypes import wintypes as wt

    class PE(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                    ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                    ("szExeFile", ctypes.c_wchar * 260)]
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    snap = k32.CreateToolhelp32Snapshot(2, 0)
    if not snap or snap == wt.HANDLE(-1).value:
        return []
    out = []
    try:
        pe = PE()
        pe.dwSize = ctypes.sizeof(PE)
        ok = k32.Process32FirstW(snap, ctypes.byref(pe))
        while ok:
            out.append((int(pe.th32ProcessID), pe.szExeFile.lower()))
            ok = k32.Process32NextW(snap, ctypes.byref(pe))
    finally:
        k32.CloseHandle(snap)
    return out


def inicio(pid: int) -> float | None:
    """Início do processo (s desde 1970) se ele está vivo; None se não existe ou já terminou."""
    if sys.platform != "win32":
        try:
            os.kill(int(pid), 0)                    # sinal 0 só pergunta (no Windows ele ENCERRARIA o processo)
        except (OSError, ValueError):
            return None
        return 0.0
    import ctypes
    from ctypes import wintypes as wt
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = wt.HANDLE
    h = k32.OpenProcess(0x1000, False, int(pid))    # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        cod = wt.DWORD()
        if not k32.GetExitCodeProcess(h, ctypes.byref(cod)) or cod.value != 259:     # 259 = STILL_ACTIVE
            return None
        t = [wt.FILETIME() for _ in range(4)]
        if not k32.GetProcessTimes(h, *[ctypes.byref(x) for x in t]):
            return 0.0
        return ((t[0].dwHighDateTime << 32) | t[0].dwLowDateTime) / 1e7 - 11644473600.0
    finally:
        k32.CloseHandle(h)


def _mais_antigo_vivo(processos, vivo=inicio) -> float | None:
    """Início do processo Python/OpenFriM vivo mais antigo (None: nenhum ou não deu para saber)."""
    ts = []
    for pid, exe in processos:
        if Path(exe).stem.startswith(_DONOS) and pid != 0:
            t = vivo(pid)
            if t is not None:
                ts.append(t)
    return min(ts) if ts else None


def orfas(raiz=None, idade_s: float = IDADE_S, vivo=inicio, processos=_processos, agora=None,
          prefixos=(PREFIXO,)) -> list[Path]:
    """Pastas com um dos `prefixos` (openfrim-calculo*) em `raiz` (%TEMP%) paradas há mais de `idade_s` e cujo
    dono não existe mais. Também serve aos usuários simulados (testes/usuarios/temporarias, prefixos usim_)."""
    raiz = Path(raiz or tempfile.gettempdir())
    agora = time.time() if agora is None else agora
    antigo, pedido, out = None, False, []
    try:
        itens = [e for e in os.scandir(raiz) if e.name.startswith(tuple(prefixos))]
    except OSError:
        return []
    for e in itens:
        try:
            if not e.is_dir(follow_symlinks=False):
                continue
            st = e.stat(follow_symlinks=False)
        except OSError:
            continue
        if agora - st.st_mtime <= idade_s:
            continue
        pid = pid_do_nome(e.name, prefixos)
        if pid is not None:
            if pid == os.getpid() or vivo(pid) is not None:
                continue
        else:                                       # nome antigo: o dono teria começado antes da pasta existir
            if not pedido:
                antigo, pedido = _mais_antigo_vivo(processos(), vivo), True
            criada = min(st.st_ctime, st.st_mtime)
            if antigo is not None and antigo <= criada:
                continue
        out.append(Path(e.path))
    return sorted(out)


def limpar_orfas(raiz=None, idade_s: float = IDADE_S, prefixos=(PREFIXO,)) -> int:
    """Apaga as pastas órfãs (ver `orfas`); devolve quantas sumiram. Nunca levanta."""
    n = 0
    try:
        for p in orfas(raiz, idade_s, prefixos=prefixos):
            shutil.rmtree(p, ignore_errors=True)
            n += not p.exists()
    except Exception:  # noqa: BLE001 — limpeza de cortesia: nunca atrapalha a janela
        pass
    return n
