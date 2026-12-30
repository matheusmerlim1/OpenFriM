"""Flambagem global de várias combinações em PROCESSOS (24/dez, rodada 27 de tempo).

O custo da flambagem de uma combinação está nas ~300 iterações do ARPACK (eigsh: soluções com a LU de K e produtos
por KG), em Python e com o GIL preso na maior parte — threads não ganham. Aqui, dentro de um lote (pool), cada
chamada de autovalores (nucleo.flambagem_esparsa) vai a um processo trabalhador: a thread da combinação monta K e KG
(rápido) e só espera o resultado; o trabalhador faz a MESMA conta (a mesma função autovalores, com o mesmo v0) e
devolve λ e os modos. As matrizes vão por pickle (K e KG esparsas: ~10 MB num galpão de 64 mil GDL, ~20 ms).

- Processos por spawn (Windows; o app empacotado chama multiprocessing.freeze_support no ponto de entrada), todos
  criados de uma vez no início do lote, que carregam o scipy (aquecimento) enquanto as threads montam K e KG — o 1º
  resolver() espera o aquecimento (r32: antes o lote só começava com todos aquecidos, ~0,4 s parado); OpenBLAS de
  cada um com 1 thread.
- Quantos: processos(), no máximo 1/6 da RAM livre no total (MB_BASE + MB_POR_GDL por processo, medido com o pico
  de memória reservada de cada trabalhador), um núcleo livre, nunca mais que as combinações.
- Modelo pequeno (GDL × combinações < TOTAL_MIN), só uma combinação ou problema com menos de GDL_MIN GDL livres
  (parte pequena do modelo): no próprio processo (o custo de abrir processos e mandar as matrizes não paga).
- Pool que falha (processo morto, erro ao abrir, erro no pickle): o lote segue em série, no processo principal.
Resultado: o mesmo do serial a menos do arredondamento (BLAS com outro nº de threads) — λ com diferença relativa
≤ 1e-9 e modos iguais a 1e-6 do maior termo (testes/test_flambagem_processos.py)."""
from __future__ import annotations

import os
import sys
import threading
from contextlib import contextmanager

GDL_MIN = 5000                  # problema (GDL livres) menor que isso roda no próprio processo (parte pequena)
TOTAL_MIN = 60000               # GDL × combinações abaixo disso: serial (galpão, 7 combinações: 6 852 GDL empata,
                                # 2,3 → 1,05 s com 11 460 GDL; abrir 7 processos aquecidos ~0,5 s)
MB_BASE = 60.0                  # processo com numpy + scipy carregados (medido: 39 MB de memória reservada)
MB_POR_GDL = 0.015              # K e KG recebidas, LU simétrica de K, ARPACK e (r56) a K e a LU guardadas da tarefa
                                # anterior: galpão de 18 mil GDL ~270 MB de pico por trabalhador (erros-45; 12,6 kB/GDL
                                # acima da base; antes 7,5 kB/GDL, medido sem a K guardada) → 333 MB, ~23 % de folga
MB_PRINCIPAL_POR_GDL = 0.005    # erros-45: no processo principal, a thread de cada trabalhador monta K e KG e as manda
                                # por pickle — ~4 kB/GDL medidos (16 threads: +1,16 GB no galpão de 18 mil GDL); antes
                                # fora da conta, o lote passava 1,7× do 1/6 da RAM e, no limitador, faltava memória
                                # dentro do ThreadPoolExecutor (MemoryError em set_result): o lote travava para sempre
AQUECER_S = 120.0               # espera máxima pela abertura dos processos (antivírus, exe sem freeze_support)
PARADO_S = 120.0                # r66: tarefa pendente sem nenhum trabalhador gastar CPU por esse tempo = pool parado
                                # (lote em série); antes .result() sem prazo: 20 min parado sob o limitador
TOL_LAMBDA = 1e-9               # diferença relativa de λ serial × processos aceita nos testes

_ativo: dict = {}               # {"ex": ProcessPoolExecutor, "falhou": bool} do lote corrente
_trava = threading.Lock()
_ks: dict = {}                  # {chave: K} lembradas no lote corrente (_chave_k)
_seq = [0]
_picos: list = []               # pico de memória reservada (MB) de cada tarefa do último lote


def pico_memoria_mb() -> tuple[float, float]:
    """(pico do conjunto de trabalho, pico da memória reservada) deste processo, em MB; (0, 0) fora do Windows."""
    if sys.platform != "win32":
        return 0.0, 0.0
    import ctypes
    import ctypes.wintypes as w

    class _PMC(ctypes.Structure):
        _fields_ = [("cb", w.DWORD), ("PageFaultCount", w.DWORD)] + [(f"x{i}", ctypes.c_size_t) for i in range(8)]
    c = _PMC()
    c.cb = ctypes.sizeof(_PMC)
    k = ctypes.windll.kernel32
    k.GetCurrentProcess.restype = ctypes.c_void_p
    ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(k.GetCurrentProcess()), ctypes.byref(c), c.cb)
    return c.x0 / 2 ** 20, c.x7 / 2 ** 20           # PeakWorkingSetSize, PeakPagefileUsage


def mb_por_processo(n_gdl: int) -> float:
    """Memória estimada (folgada) de um trabalhador com um problema de n_gdl GDL."""
    return MB_BASE + MB_POR_GDL * n_gdl


def mb_por_lugar(n_gdl: int) -> float:
    """Memória de um lugar do lote: o trabalhador e a thread do principal que o alimenta (erros-45)."""
    return mb_por_processo(n_gdl) + MB_PRINCIPAL_POR_GDL * n_gdl


def processos(n_tarefas: int, n_gdl: int, ram_mb: float | None = None, nucleos: int | None = None) -> int:
    """Quantos processos: 1/6 da RAM livre no total (ou o que resta no Job Object, se menor), um núcleo livre, até
    n_tarefas; 1 = serial (modelo pequeno, navegador, OPENFRIM_SEM_PARALELO ou OPENFRIM_FLAMB_SERIAL)."""
    from . import paralelo as PA
    if (n_tarefas <= 1 or n_gdl < GDL_MIN or n_gdl * n_tarefas < TOTAL_MIN or sys.platform == "emscripten"
            or os.environ.get("OPENFRIM_SEM_PARALELO") or os.environ.get("OPENFRIM_FLAMB_SERIAL")):
        return 1
    teto = PA.orcamento_mb() if ram_mb is None else ram_mb / PA.FRACAO_RAM   # com o teto do Job Object, se houver
    por_ram = int(teto // mb_por_lugar(n_gdl))
    nuc = (os.cpu_count() or 2) if nucleos is None else nucleos
    return max(1, min(n_tarefas, por_ram, nuc - 1))


def _aquecer() -> tuple[int, str | None]:
    """Tarefa de aquecimento: carrega o scipy no trabalhador; (pid, OPENBLAS_NUM_THREADS) para os testes."""
    from scipy.sparse.linalg import eigsh
    from . import flambagem_esparsa, solver_rapido
    del eigsh, flambagem_esparsa, solver_rapido                # só carregados (import normal: o exe empacota)
    return os.getpid(), os.environ.get("OPENBLAS_NUM_THREADS")


_K_TRAB: dict = {}              # no trabalhador: {"chave", "K"} — a K da tarefa anterior (r56)
SEM_K = "sem-K"                 # resposta do trabalhador que não tem a K da chave: o principal manda de novo com ela


def _tarefa(K, KG, livre, n_modos: int, gdl_esparso: int, chave_k=None):
    """No trabalhador: autovalores (a função do processo principal) → (λ, modos, pico de memória reservada MB, GDL de
    mecanismo achados só na flambagem — voltam para o aviso, como no serial). r56: K = None + chave_k → a K guardada
    da tarefa anterior com a mesma chave (SEM_K se não houver); a K livre e a LU dela também ficam
    (flambagem_fatores.no_trabalhador)."""
    from . import flambagem_fatores as FF
    from .flambagem_esparsa import autovalores
    if K is None:
        if chave_k is None or _K_TRAB.get("chave") != chave_k:
            return SEM_K
        K = _K_TRAB["K"]
    elif chave_k is not None:
        _K_TRAB.clear()
        _K_TRAB.update(chave=chave_k, K=K)
    FF.no_trabalhador(K)
    achados: list = []
    lam, modos = autovalores(K, KG, livre, n_modos, gdl_esparso, _local=True, achados=achados)
    return lam, modos, pico_memoria_mb()[1], achados


@contextmanager
def pool(n: int):
    """Lote com n processos: dentro dele, autovalores() de qualquer thread vai aos trabalhadores. n ≤ 1, outro lote
    já aberto ou falha ao abrir: nada muda (serial)."""
    if n <= 1 or _ativo:
        yield None
        return
    ex = _abrir(n)
    if ex is None:
        yield None
        return
    _picos.clear()
    _ativo.update(ex=ex, falhou=False)
    try:
        yield ex
    finally:
        parado = _ativo.get("parado")
        _ativo.clear()
        if parado:                                 # r66: trabalhador travado não termina — fecha sem esperar
            for p in list((getattr(ex, "_processes", None) or {}).values()):
                p.terminate()
        ex.shutdown(wait=not parado, cancel_futures=True)
        with _trava:
            _ks.clear()


def _abrir(n: int):
    """ProcessPoolExecutor (spawn) com os n processos criados e aquecendo (ex.aquecimento); None se falhar."""
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    with _trava:                                   # o ambiente vale para os processos criados agora
        antes = os.environ.get("OPENBLAS_NUM_THREADS")
        os.environ["OPENBLAS_NUM_THREADS"] = "1"
        ex = None
        try:
            ex = ProcessPoolExecutor(max_workers=n, mp_context=mp.get_context("spawn"))
            futs = [ex.submit(_aquecer) for _ in range(n)]   # cada submit cria um processo (nenhum está livre ainda)
        except Exception:  # noqa: BLE001 — sem processos: serial
            futs = None
        finally:
            if antes is None:
                os.environ.pop("OPENBLAS_NUM_THREADS", None)
            else:
                os.environ["OPENBLAS_NUM_THREADS"] = antes
    if futs is None:
        if ex is not None:
            ex.shutdown(wait=False, cancel_futures=True)
        return None
    ex.aquecimento = futs              # r32: não espera aqui — o 1º resolver() espera (aquecido), e enquanto os
    return ex                          # processos carregam o scipy as threads já montam K e KG


def _aquecido(ex) -> bool:
    """Os processos do pool abriram e carregaram o scipy? (espera até AQUECER_S; uma vez só por lote)"""
    futs = getattr(ex, "aquecimento", None)
    if not futs:
        return True
    try:
        for f in futs:
            f.result(timeout=AQUECER_S)
    except Exception:  # noqa: BLE001 — processo que não abre (exe sem freeze_support, antivírus): serial
        return False
    ex.aquecimento = None
    return True


def em_processo(n_livres: int) -> bool:
    """Esta chamada de autovalores vai a um trabalhador? (lote aberto, sem falha, problema grande)."""
    return bool(_ativo) and not _ativo.get("falhou") and n_livres >= GDL_MIN


def resolver(K, KG, livre, n_modos: int, gdl_esparso: int, achados: list | None = None):
    """(λ, modos) no trabalhador; None se o pool falhou (quem chamou faz a conta aqui). achados recebe os GDL de
    mecanismo que o trabalhador tirou dos livres (o aviso não voltava do processo: 24/dez)."""
    ex = _ativo.get("ex")
    if ex is None:
        return None
    from concurrent.futures import BrokenExecutor
    if not _aquecido(ex):
        if _ativo.get("ex") is ex:
            _ativo["falhou"] = True
        return None
    try:
        ch = _chave_k(K)
        r = _esperar(ex, ex.submit(_tarefa, None, KG, livre, n_modos, gdl_esparso, ch))   # r56: só a KG, se
        if isinstance(r, str):                                                           # o trabalhador já tem a K
            r = _esperar(ex, ex.submit(_tarefa, K, KG, livre, n_modos, gdl_esparso, ch))
        lam, modos, pico, mec = r
    except (BrokenExecutor, RuntimeError, OSError):   # pool quebrado/fechado: o resto do lote em série
        if _ativo.get("ex") is ex:                     # (fechado por outro lote que terminou: não marca o novo)
            _ativo["falhou"] = True
        return None
    except Exception:  # noqa: BLE001 — erro da conta no trabalhador: refeita aqui (o mesmo erro sobe daqui)
        return None
    _picos.append(pico)
    if achados is not None:
        achados.extend(mec)
    return lam, modos


def _esperar(ex, fut):
    """Resultado da tarefa; BrokenExecutor se o pool parou (r66): gerente do pool morto (falta de memória dentro
    dele), nenhum trabalhador vivo ou nenhum gastando CPU por PARADO_S (processo preso: diálogo de erro, fila
    perdida). Quem chamou faz o resto do lote em série."""
    import time
    from concurrent.futures import BrokenExecutor
    from concurrent.futures import TimeoutError as Esgotou
    cpu, desde = _cpu_trabalhadores(ex), time.monotonic()
    while True:
        try:
            return fut.result(timeout=1.0)
        except Esgotou:
            pass
        g = getattr(ex, "_executor_manager_thread", None)
        ps = list((getattr(ex, "_processes", None) or {}).values())
        agora = _cpu_trabalhadores(ex)
        if agora != cpu:
            cpu, desde = agora, time.monotonic()
        if ((g is not None and not g.is_alive()) or (ps and not any(p.is_alive() for p in ps))
                or (cpu is not None and time.monotonic() - desde > PARADO_S)):
            fut.cancel()
            if _ativo.get("ex") is ex:             # (sem lote: nada a marcar — _ativo vazio = sem lote)
                _ativo["parado"] = True
            raise BrokenExecutor()                 # (sem texto: resolver() pega e segue em série)


def _cpu_trabalhadores(ex) -> float | None:
    """Tempo de CPU somado dos trabalhadores (s); None fora do Windows (lá só valem gerente e processos vivos)."""
    if sys.platform != "win32":
        return None
    import ctypes
    import ctypes.wintypes as w
    t = [w.FILETIME() for _ in range(4)]
    soma = 0
    for p in list((getattr(ex, "_processes", None) or {}).values()):
        h = getattr(getattr(p, "_popen", None), "_handle", None)
        if h and ctypes.windll.kernel32.GetProcessTimes(w.HANDLE(h), *(ctypes.byref(x) for x in t)):
            soma += sum((x.dwHighDateTime << 32) + x.dwLowDateTime for x in t[2:])
    return soma / 1e7


MAX_KS = 4                      # Ks lembradas no lote (a mesma Estrutura em todas as combinações: 1)


def _chave_k(K) -> int:
    """Chave da K no lote: nº de ordem (nunca reaproveitado) da K, que fica guardada enquanto é lembrada — o mesmo
    objeto K (Estrutura guardada do solver_lote) nas combinações da mesma malha tem a mesma chave."""
    with _trava:
        for ch, k in _ks.items():
            if k is K:
                return ch
        _seq[0] += 1
        ch = _seq[0]
        _ks[ch] = K
        while len(_ks) > MAX_KS:
            _ks.pop(next(iter(_ks)))
        return ch


def picos_mb() -> list[float]:
    """Picos de memória reservada (MB) que os trabalhadores relataram no último lote (medição)."""
    return list(_picos)
