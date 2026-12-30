"""Fatoração SuperLU (scipy.sparse.linalg.splu) que devolve a memória (rodada 11 de tempo, 23/dez).

Medido com o SciPy 1.17: uma fatoração feita numa thread e solta noutra NUNCA devolve a memória (nem a física nem a
reservada). No programa isso é a regra — o F5 roda numa QThread, as combinações em threads de um ThreadPoolExecutor
que acabam no fim da rodada, e a estrutura com a fatoração fica no cache (nucleo/solver_lote) até sair dele em outra
thread. No andaime grande (112 mil GDL, ~1,9 GB reservados por fatoração) o processo chegava a 33 GB de memória
reservada depois do F5 + verificação pela norma, e a memória de cálculo caía por falta de memória.

Aqui cada fatoração é feita por uma thread "dona" que vive enquanto o programa roda, e é solta NA MESMA thread: o
objeto devolvido (LU) manda a fatoração de volta para a dona quando deixa de ser usado. As soluções (solve) podem vir
de qualquer thread, como antes. Várias donas (criadas sob demanda, até o nº de núcleos) mantêm as fatorações em
paralelo. É a mesma fatoração do splu, com os mesmos números. Sem threads (navegador/Pyodide), o splu direto."""
from __future__ import annotations

import atexit
import os
import queue
import sys
import threading

_donas: list = []
_trava = threading.Lock()
MAX_DONAS = max(1, os.cpu_count() or 1)


class _Dona:
    """Thread que fatora e solta as fatorações dela (fila de tarefas)."""

    def __init__(self):
        self.fila: queue.SimpleQueue = queue.SimpleQueue()
        self.ocupada = 0
        self.thread = threading.Thread(target=self._laco, name="openfrim-superlu", daemon=True)
        self.thread.start()

    def _laco(self):
        while True:
            tarefa = self.fila.get()
            if tarefa is None:                  # fim do programa (_parar)
                return
            tarefa()
            del tarefa                      # a fatoração solta (no _soltar) morre aqui, nesta thread

    def rodar(self, func):
        if threading.current_thread() is self.thread:
            return func()
        pronto, saida = threading.Event(), {}

        def tarefa():
            try:
                saida["r"] = func()
            except BaseException as e:  # noqa: BLE001 — devolvida para quem pediu
                saida["e"] = e
            finally:
                pronto.set()
        self.fila.put(tarefa)
        pronto.wait()
        if "e" in saida:
            raise saida["e"]
        return saida["r"]


@atexit.register
def _parar() -> None:
    """Fim do programa: as donas terminam antes do interpretador (thread parada no meio do fim sujava a saída)."""
    with _trava:
        donas = list(_donas)
        _donas.clear()
    for d in donas:
        d.fila.put(None)
    for d in donas:
        d.thread.join(timeout=2.0)


def _escolher() -> _Dona:
    with _trava:
        d = next((x for x in _donas if not x.ocupada), None)
        if d is None:
            d = _Dona() if len(_donas) < MAX_DONAS else min(_donas, key=lambda x: x.ocupada)
            if d not in _donas:
                _donas.append(d)
        d.ocupada += 1
        return d


class LU:
    """A fatoração (scipy SuperLU) com a thread dona; solve e os atributos (L, U, perm_r, perm_c, shape, nnz) são os
    do SuperLU."""
    __slots__ = ("_lu", "_dona")

    def __init__(self, lu, dona: _Dona):
        self._lu, self._dona = lu, dona

    def solve(self, *a, **kw):
        return self._lu.solve(*a, **kw)

    def __getattr__(self, nome):
        return getattr(self._lu, nome)

    def __del__(self):
        if self._lu is None:
            return
        try:
            self._dona.fila.put(_soltar(self))      # sem referência local: a última fica na fila
        except Exception:  # noqa: BLE001 — fim do programa: solta aqui mesmo
            pass


def _soltar(holder: LU):
    """Tarefa que solta a fatoração na thread dona (a caixa é a única referência que sobra)."""
    caixa = [holder._lu]
    holder._lu = None

    def soltar():
        caixa.clear()
    return soltar


def splu(A, **kw):
    """scipy.sparse.linalg.splu(A, **kw) feita e solta na thread dona (ver o cabeçalho)."""
    from scipy.sparse.linalg import splu as _splu
    if sys.platform == "emscripten":
        return _splu(A, **kw)
    d = _escolher()
    try:
        return LU(d.rodar(lambda: _splu(A, **kw)), d)
    except (MemoryError, RuntimeError, SystemError) as e:
        if isinstance(e, RuntimeError) and "MALLOC" not in str(e).upper():
            raise                                       # pivô nulo (singular): quem chama decide
        if isinstance(e, SystemError) and "gstrf" not in str(e):
            raise
        raise SemMemoria(A.shape[0]) from e             # r65: "malloc fails for local dworkptr[]" → SystemError
    finally:
        with _trava:
            d.ocupada -= 1


class SemMemoria(MemoryError):
    """Falta de memória na fatoração, com texto claro (tempo-57): o SuperLU acusava MemoryError sem texto
    ("malloc fails for local dworkptr[]" só no console) ou RuntimeError "SUPERLU_MALLOC fails …", que passava por
    pivô nulo e caía na outra ordem (mais memória). Tempo r65: a falta de memória no dworkptr também volta do SciPy
    como SystemError "gstrf was called with invalid arguments" (galpão em cascas, 1/3 da RAM) — era um erro sem
    explicação para o usuário. O SuperLU não devolve o que reservou antes de falhar: não se
    tenta de novo no mesmo processo."""

    def __init__(self, n: int):
        from . import idioma as I
        super().__init__(I.formatar("Memória insuficiente para fatorar a matriz de rigidez ({} equações) — feche "
                                    "outros programas, use malhas maiores (Configurar cascas) ou a análise em "
                                    "barras", n))


def esperar() -> None:
    """Espera as donas soltarem o que já foi mandado (testes, medidas de memória)."""
    for d in list(_donas):
        d.rodar(lambda: None)
