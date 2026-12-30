"""r66 (tempo): o lote de flambagem em processos não espera para sempre por um pool parado — trabalhador preso sem
gastar CPU, gerente do pool morto — e fecha sem esperar o trabalhador preso; tarefa que trabalha não é cortada."""
import multiprocessing as mp
import sys
import time
from concurrent.futures import BrokenExecutor, ProcessPoolExecutor

import pytest

from nucleo import flambagem_processos as FP


def _dormir(s):
    time.sleep(s)
    return "acordou"


def _contar(s):
    fim, n = time.perf_counter() + s, 0
    while time.perf_counter() < fim:
        n += 1
    return "contou"


def _ex():
    return ProcessPoolExecutor(max_workers=1, mp_context=mp.get_context("spawn"))


@pytest.mark.skipif(sys.platform != "win32", reason="CPU dos trabalhadores só no Windows")
def test_trabalhador_preso_sem_cpu_vira_pool_quebrado(monkeypatch):
    monkeypatch.setattr(FP, "PARADO_S", 1.5)
    ex = _ex()
    try:
        ex.submit(_dormir, 0).result()                  # aberto e aquecido
        t0 = time.perf_counter()
        with pytest.raises(BrokenExecutor):
            FP._esperar(ex, ex.submit(_dormir, 60))
        assert time.perf_counter() - t0 < 20
    finally:
        for p in list(ex._processes.values()):
            p.terminate()
        ex.shutdown(wait=False, cancel_futures=True)


@pytest.mark.skipif(sys.platform != "win32", reason="CPU dos trabalhadores só no Windows")
def test_tarefa_que_trabalha_nao_e_cortada(monkeypatch):
    monkeypatch.setattr(FP, "PARADO_S", 1.5)
    with _ex() as ex:
        ex.submit(_dormir, 0).result()
        assert FP._esperar(ex, ex.submit(_contar, 4)) == "contou"


def test_gerente_morto_vira_pool_quebrado():
    class Morto:
        def is_alive(self):
            return False

    ex = _ex()
    try:
        ex.submit(_dormir, 0).result()
        fut = ex.submit(_dormir, 60)
        ger, ex._executor_manager_thread = ex._executor_manager_thread, Morto()
        with pytest.raises(BrokenExecutor):
            FP._esperar(ex, fut)
        ex._executor_manager_thread = ger
    finally:
        for p in list(ex._processes.values()):
            p.terminate()
        ex.shutdown(wait=False, cancel_futures=True)


def test_lote_parado_fecha_sem_esperar(monkeypatch):
    monkeypatch.setattr(FP, "AQUECER_S", 60.0)
    t0 = time.perf_counter()
    with FP.pool(2) as ex:
        assert ex is not None and FP._aquecido(ex)
        ex.submit(_dormir, 120)
        FP._ativo["parado"] = True                     # como _esperar marca
    assert time.perf_counter() - t0 < 30 and not FP._ativo
