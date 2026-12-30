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

def job_livre_mb() -> float | None:
    """Memória que ainda cabe no Job Object do processo (MB: limite de memória do job menos o uso atual de todos os
    processos dele), quando ele roda dentro de um job com teto de memória (ex.: o limitador de 1/6 da RAM); None
    fora de job, sem teto ou fora do Windows. O limite do job já é o teto: não se divide de novo por FRACAO_RAM."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        import ctypes.wintypes as w

        class _Basica(ctypes.Structure):
            _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", w.DWORD),
                        ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("e", w.DWORD), ("f", ctypes.c_size_t),
                        ("g", w.DWORD), ("h", w.DWORD)]

        class _Estendida(ctypes.Structure):
            _fields_ = [("basica", _Basica), ("io", ctypes.c_uint64 * 6), ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcess", ctypes.c_size_t),
                        ("PeakJob", ctypes.c_size_t)]

        class _Uso(ctypes.Structure):
            _fields_ = [("JobMemory", ctypes.c_uint64), ("PeakJobMemoryUsed", ctypes.c_uint64)]
        k = ctypes.windll.kernel32
        dentro = w.BOOL()
        if not k.IsProcessInJob(ctypes.c_void_p(k.GetCurrentProcess()), None, ctypes.byref(dentro)) or not dentro:
            return None
        info = _Estendida()
        if not k.QueryInformationJobObject(None, 9, ctypes.byref(info), ctypes.sizeof(info), None):
            return None
        tetos = []
        if info.basica.LimitFlags & 0x200:               # JOB_OBJECT_LIMIT_JOB_MEMORY
            uso = _Uso()                                  # JobObjectMemoryUsageInformation (Windows 10+)
            usado = uso.JobMemory if k.QueryInformationJobObject(None, 28, ctypes.byref(uso), ctypes.sizeof(uso),
                                                                 None) else info.PeakJob
            tetos.append((info.JobMemoryLimit - min(usado, info.JobMemoryLimit)) / 2 ** 20)
        if info.basica.LimitFlags & 0x100:               # JOB_OBJECT_LIMIT_PROCESS_MEMORY (cada processo)
            tetos.append(info.ProcessMemoryLimit / 2 ** 20)
        return min(tetos) if tetos else None
    except Exception:  # noqa: BLE001 — sem a informação, vale só a RAM livre
        return None


def orcamento_mb() -> float:
    """Memória que o paralelismo pode usar: 1/6 da RAM livre, ou o que resta no Job Object do processo se for menor
    (rodando dentro do limitador de 1/6 a RAM livre do sistema não conta o teto do job: dava MemoryError)."""
    ram = ram_livre_mb() / FRACAO_RAM
    job = job_livre_mb()
    return ram if job is None else min(ram, job)


def mb_por_rodada(n_gdl: int, motor: str, analise: str | None = None, gdl_cascas: int = 0) -> float:
    """Estimativa folgada da memória de UMA rodada: a fatoração esparsa de pórtico (SuperLU, COLAMD) ocupou ~5 kB
    por GDL no andaime de 90 mil GDL (440 MB); 8 kB por GDL com a matriz e os vetores, mais o processo do motor.
    OpenSees 1ª ordem (UmfPack, medido 18/dez no processo em lote): pico de memória física 185 MB com 48 mil GDL e
    445 MB com 114 mil GDL (~3,9 kB por GDL) → 4,5 kB por GDL + 100 MB, ≥ 30 % de folga; com a estimativa geral
    (1 063 MB) o andaime de 114 mil GDL rodava num trabalhador só com 7 GB livres. Interno 1ª ordem: a fatoração é
    a mesma para todas (nucleo/solver_lote) — pico do F5 de 132 combinações do andaime de 112 mil GDL 2,55 GB em
    sequência, 2,85 GB em 3 e em 5 threads (medido 23/dez). Interno 2ª ordem (r31, memória reservada — a que o
    limite de 1/6 conta — de uma rodada acima da base, andaimes de 8,8 a 60 mil GDL): ~15,6 kB por GDL (o SuperLU
    reserva conforme os termos de K + KG, que guarda os zeros dos blocos desde a r30); r32, LU pela ordem dos nós
    sem os zeros (nucleo/ordem_nos): ~6,8 kB por GDL (17 e 46 mil GDL) → 9 kB por GDL + 50 MB. Tempo r65: os GDL dos
    nós de CASCA (gdl_cascas, parte de n_gdl) reservam muito mais no SuperLU — 26 a 34 kB por GDL medidos (14 a 34
    mil GDL, perfis convertidos em cascas) → 40 kB por GDL; com 9 kB a verificação em 2ª ordem do modelo em cascas
    rodava 4 LU de ~1 GB juntas."""
    if motor == "opensees" and analise == "1a":
        return 100.0 + 0.0045 * n_gdl
    if motor == "interno" and analise == "1a":   # a fatoração é uma só (guardada na estrutura): cada thread a mais
        return 50.0 + 0.002 * n_gdl            # ~100 MB no andaime de 112 mil GDL (medido 23/dez; 2 kB/GDL ≥ 2×)
    if motor == "interno" and analise == "2a":   # uma LU de K + KG por thread (a da iteração anterior já solta)
        c = min(max(gdl_cascas, 0), n_gdl)
        return 50.0 + 0.009 * (n_gdl - c) + 0.040 * c
    base = {"opensees": 150.0, "code_aster": 600.0, "pynite": 300.0}.get(motor, 50.0)
    return base + 0.008 * n_gdl * (4.0 if motor == "pynite" else 1.0)


def trabalhadores(n_tarefas: int, mb: float) -> int:
    """Quantas rodadas em paralelo: cabe em 1/6 da RAM livre (e no que resta no Job Object, se houver), deixa um
    núcleo livre, nunca mais que as tarefas."""
    if n_tarefas <= 1 or sys.platform == "emscripten" or os.environ.get("OPENFRIM_SEM_PARALELO"):
        return 1
    por_ram = int(orcamento_mb() // max(mb, 1.0))
    return max(1, min(n_tarefas, por_ram, (os.cpu_count() or 2) - 1))


def mapear(func, itens: list, n: int, progresso=None) -> list:
    """[func(item)] na ordem dos itens, com n threads; a exceção de um item volta no lugar do resultado (as outras
    seguem). progresso(k, total, item) a cada item terminado, nesta thread. Erros-45: threads próprias no lugar do
    ThreadPoolExecutor — sem memória, o MemoryError saía dentro do próprio executor (future.set_result), a thread
    morria com o item sem resultado e quem chamou esperava para sempre; aqui o item de uma thread que morreu (ou que
    nem abriu) é refeito em série no fim."""
    out: list = [None] * len(itens)
    feito = [False] * len(itens)

    def um(k):
        try:
            out[k] = func(itens[k])
        except Exception as e:  # noqa: BLE001 — devolvida para quem chamou decidir
            out[k] = e
        feito[k] = True
    total, contados = len(itens), [0]

    def contar(k):
        contados[0] += 1
        if progresso:
            progresso(contados[0], total, itens[k])
    if n > 1 and total > 1:
        _em_threads(um, total, min(n, total), contar)
    for k in range(total):                       # em série (n ≤ 1) ou o que as threads não terminaram
        if not feito[k]:
            um(k)
            contar(k)
    return out


def _em_threads(um, total: int, n: int, contar) -> None:
    import queue
    import threading
    prox, trava, prontos = iter(range(total)), threading.Lock(), queue.SimpleQueue()

    def laco():
        while True:
            with trava:
                k = next(prox, None)
            if k is None:
                return
            um(k)
            prontos.put(k)
    ths = []
    for i in range(n):
        t = threading.Thread(target=laco, name=f"openfrim-rodadas-{i}", daemon=True)
        try:
            t.start()
        except RuntimeError:                     # sem memória para outra thread: as que abriram seguem
            break
        ths.append(t)
    vistos = 0
    while vistos < total and ths:
        try:
            k = prontos.get(timeout=0.5)
        except queue.Empty:
            if any(t.is_alive() for t in ths):
                continue
            while True:                          # todas acabaram: o que ficou na fila e o resto vai em série
                try:
                    k = prontos.get_nowait()
                except queue.Empty:
                    return
                vistos += 1
                contar(k)
        vistos += 1
        contar(k)
