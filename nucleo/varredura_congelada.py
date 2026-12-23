"""Varreduras do modelo lembradas enquanto ele não muda (rodada 10 de tempo, 23/dez): no F5 de várias combinações,
cada rodada procurava de novo, barra a barra, os cabos (nucleo/cabos) e as barras só de tração (nucleo/so_tracao) —
3 varreduras das ~17 mil barras do andaime grande por combinação, ~2 s nas 132 combinações.

Dentro de `with congelado(m):` (o modelo não é editado: rodar_varias, com o editor travado) a 1ª varredura de cada
tipo fica guardada e as seguintes devolvem uma cópia do mesmo resultado; fora do bloco tudo é calculado como antes.
O guardado é por objeto (id) e sai no fim do bloco mais externo (blocos aninhados e threads somam e subtraem)."""
from __future__ import annotations

import threading
from contextlib import contextmanager

_guardados: dict[int, list] = {}            # id(m) → [nº de blocos abertos, {tipo: resultado}]
_trava = threading.Lock()


@contextmanager
def congelado(m):
    """with congelado(m): … — m não muda dentro do bloco; as varreduras feitas por lembrar(m, …) ficam guardadas."""
    with _trava:
        g = _guardados.setdefault(id(m), [0, {}])
        g[0] += 1
    try:
        yield
    finally:
        with _trava:
            g[0] -= 1
            if g[0] <= 0:
                _guardados.pop(id(m), None)


def lembrar(m, tipo: str, calcular):
    """calcular() (o resultado é uma lista ou tupla); dentro de congelado(m), só na 1ª vez de cada tipo — as outras
    devolvem uma cópia (quem recebe pode alterar a lista sem estragar a guardada)."""
    g = _guardados.get(id(m))
    if g is None:
        return calcular()
    r = g[1].get(tipo)
    if r is None:
        r = calcular()
        with _trava:
            g[1].setdefault(tipo, r)
    return list(r)
