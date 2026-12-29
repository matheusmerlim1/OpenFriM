"""Erros 45 (5): paralelo.mapear não trava quando falta memória fora da função do item.

Conferência do galpão no limitador de memória: o MemoryError saiu dentro do ThreadPoolExecutor
(future.set_result), as threads morreram com itens sem resultado e paralelo.mapear esperava para sempre (a
verificação nunca terminava). Agora o item de uma thread que morreu é refeito em série."""
import threading
from concurrent.futures import _base

from nucleo import paralelo as PA


def _rodar_com_prazo(f, prazo=20.0):
    saida = {}
    t = threading.Thread(target=lambda: saida.update(r=f()), daemon=True)
    t.start()
    t.join(prazo)
    assert not t.is_alive(), "paralelo.mapear travou"
    return saida["r"]


def test_memoria_no_executor_nao_trava(monkeypatch):
    orig, falhas = _base.Future.set_result, [3]

    def set_result(self, r):
        if falhas[0]:
            falhas[0] -= 1
            raise MemoryError
        return orig(self, r)
    monkeypatch.setattr(_base.Future, "set_result", set_result)
    prog = []
    r = _rodar_com_prazo(lambda: PA.mapear(lambda x: x * x, list(range(12)), 4, lambda k, t, i: prog.append(i)))
    assert r == [x * x for x in range(12)]
    assert sorted(prog) == list(range(12))


def test_thread_que_morre_tem_o_item_refeito(monkeypatch):
    import queue
    orig, falhas = queue.SimpleQueue.put, [2]

    class Fila(queue.SimpleQueue):
        def put(self, k, *a, **kw):
            if falhas[0]:
                falhas[0] -= 1
                raise MemoryError                 # a thread morre fora da função do item
            return orig(self, k, *a, **kw)
    monkeypatch.setattr(queue, "SimpleQueue", Fila)
    feitos = []
    r = _rodar_com_prazo(lambda: PA.mapear(lambda x: feitos.append(x) or -x, list(range(9)), 3))
    assert r == [-x for x in range(9)]


def test_excecao_do_item_volta_no_lugar():
    def f(x):
        if x == 2:
            raise ValueError("dois")
        return x
    r = PA.mapear(f, [0, 1, 2, 3], 3)
    assert r[:2] == [0, 1] and isinstance(r[2], ValueError) and r[3] == 3
    assert PA.mapear(f, [0, 1, 2, 3], 1)[3] == 3
