"""Várias combinações ao mesmo tempo (16/dez: andaime real com ~25 combinações): quantas rodadas cabem em 1/6 da RAM
livre (regra do projeto) e a execução em threads. Os motores externos (OpenSees, Code_Aster) rodam num processo
próprio cada um — as threads só esperam; a 2ª ordem do solver interno passa quase todo o tempo na fatoração
(SuperLU/LAPACK, fora do GIL). A 1ª ordem do solver interno também (rodada 10 de tempo): a fatoração guardada por
estrutura (nucleo/solver_lote) é uma só e as soluções vão em fila na trava dela; o resto de cada combinação (cargas,
esforços, cabos) anda em paralelo.

Sem threads (navegador/Pyodide) ou com um só trabalhador, roda em sequência, como antes."""
from __future__ import annotations

import os
import sys
from concurrent.futures import ThreadPoolExecutor

FRACAO_RAM = 6                  # no máximo 1/6 da RAM livre


def ram_livre_mb() -> float:
    """RAM física livre (MB); 0 se não der para saber."""
    try:
        if sys.platform == "win32":
            import ctypes

            class _Mem(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            st = _Mem()
            st.dwLength = ctypes.sizeof(_Mem)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
                return st.ullAvailPhys / 2 ** 20
            return 0.0
        with open("/proc/meminfo", encoding="ascii") as fh:
            for linha in fh:
                if linha.startswith("MemAvailable:"):
                    return int(linha.split()[1]) / 1024
    except Exception:  # noqa: BLE001 — sem a informação, um trabalhador só
        pass
    return 0.0


def mb_por_rodada(n_gdl: int, motor: str, analise: str | None = None) -> float:
    """Estimativa folgada da memória de UMA rodada: a fatoração esparsa de pórtico (SuperLU, COLAMD) ocupou ~5 kB
    por GDL no andaime de 90 mil GDL (440 MB); 8 kB por GDL com a matriz e os vetores, mais o processo do motor.
    OpenSees 1ª ordem (UmfPack, medido 18/dez no processo em lote): pico de memória física 185 MB com 48 mil GDL e
    445 MB com 114 mil GDL (~3,9 kB por GDL) → 4,5 kB por GDL + 100 MB, ≥ 30 % de folga; com a estimativa geral
    (1 063 MB) o andaime de 114 mil GDL rodava num trabalhador só com 7 GB livres. Interno 1ª ordem: a fatoração é
    a mesma para todas (nucleo/solver_lote) — pico do F5 de 132 combinações do andaime de 112 mil GDL 2,55 GB em
    sequência, 2,85 GB em 3 e em 5 threads (medido 23/dez). Interno 2ª ordem (r31, memória reservada — a que o
    limite de 1/6 conta — de uma rodada acima da base, andaimes de 8,8 a 60 mil GDL): ~15,6 kB por GDL (o SuperLU
    reserva conforme os termos de K + KG, que guarda os zeros dos blocos desde a r30) → 18 kB por GDL + 50 MB."""
    if motor == "opensees" and analise == "1a":
        return 100.0 + 0.0045 * n_gdl
    if motor == "interno" and analise == "1a":   # a fatoração é uma só (guardada na estrutura): cada thread a mais
        return 50.0 + 0.002 * n_gdl            # ~100 MB no andaime de 112 mil GDL (medido 23/dez; 2 kB/GDL ≥ 2×)
    if motor == "interno" and analise == "2a":   # uma LU de K + KG por thread (a da iteração anterior já solta)
        return 50.0 + 0.018 * n_gdl
    base = {"opensees": 150.0, "code_aster": 600.0, "pynite": 300.0}.get(motor, 50.0)
    return base + 0.008 * n_gdl * (4.0 if motor == "pynite" else 1.0)


def trabalhadores(n_tarefas: int, mb: float) -> int:
    """Quantas rodadas em paralelo: cabe em 1/6 da RAM livre, deixa um núcleo livre, nunca mais que as tarefas."""
    if n_tarefas <= 1 or sys.platform == "emscripten" or os.environ.get("OPENFRIM_SEM_PARALELO"):
        return 1
    por_ram = int(ram_livre_mb() / FRACAO_RAM // max(mb, 1.0))
    return max(1, min(n_tarefas, por_ram, (os.cpu_count() or 2) - 1))


def mapear(func, itens: list, n: int, progresso=None) -> list:
    """[func(item)] na ordem dos itens, com n threads; a exceção de um item volta no lugar do resultado (as outras
    seguem). progresso(k, total, item) a cada item terminado."""
    out: list = [None] * len(itens)

    def um(k):
        try:
            out[k] = func(itens[k])
        except Exception as e:  # noqa: BLE001 — devolvida para quem chamou decidir
            out[k] = e
        return k
    if n <= 1:
        for k in range(len(itens)):
            um(k)
            if progresso:
                progresso(k + 1, len(itens), itens[k])
        return out
    feitos = 0
    with ThreadPoolExecutor(max_workers=n) as ex:
        for k in ex.map(um, range(len(itens))):
            feitos += 1
            if progresso:
                progresso(feitos, len(itens), itens[k])
    return out
