"""K livre simetrizada e a sua LU guardadas durante a flambagem de várias combinações em série (rodada 27 de tempo).

As combinações da mesma malha têm a MESMA rigidez K (a Estrutura do solver_lote é guardada) e os mesmos GDL livres:
só a KG muda. Antes cada combinação (e cada parte independente, nucleo.flambagem_partes) refazia a K livre
simetrizada e a fatoração simétrica dela — no galpão de 9 600 GDL, ~0,25 s por combinação. Dentro de guardados()
(projeto_rodadas._lote_flambagem, quando a flambagem vai em série) a 1ª combinação guarda (K livre, LU) por
(K, GDL livres) e as outras usam: a mesma matriz e a mesma fatoração (determinística) → os mesmos λ e modos, bit a
bit. Só na thread que abriu o bloco; teto de memória: 1/6 da RAM livre no total das LU guardadas (acima, não
guarda: faz como antes). Tudo é solto no fim do bloco.
No trabalhador da flambagem em processos (r56): a K é a mesma em todas as tarefas do lote (nucleo.
flambagem_processos manda só a chave dela depois da 1ª vez) e a K livre e a LU da tarefa anterior ficam guardadas
(no_trabalhador) — uma por vez: o pico do trabalhador é o de uma tarefa (K, K livre, LU, KG, ARPACK), sem K velha;
galpão de 64 mil GDL: −0,09 s (13 %) por tarefa e só a KG vai por pickle."""
from __future__ import annotations

import threading
from contextlib import contextmanager

import numpy as np

_trab: dict = {}                # no trabalhador: {"K", "livre": bytes, "M", "fator"} (no_trabalhador)
_estado: dict = {}              # {"thread", "itens": {(id K, bytes livre): (K, M, fator, MB)}, "mb", "teto", "usos"}
_trava = threading.Lock()


@contextmanager
def guardados(teto_mb: float | None = None):
    """Bloco em que k_livre guarda as K livres e as LU (na thread que o abriu). Aninhado: o de fora vale."""
    with _trava:
        if _estado:
            dono = False
        else:
            if teto_mb is None:
                from . import paralelo as PA
                teto_mb = PA.orcamento_mb()
            _estado.update(thread=threading.get_ident(), itens={}, mb=0.0, teto=float(teto_mb), usos=0)
            dono = True
    try:
        yield
    finally:
        if dono:
            with _trava:
                _estado.clear()


def usos() -> int:
    """Quantas vezes uma K livre guardada foi reaproveitada no bloco aberto (testes)."""
    return int(_estado.get("usos", 0))


def _mb(M, fator) -> float:
    lu = fator[0]
    nnz = int(getattr(lu, "nnz", 0) or 0) if lu is not None else 0
    return (M.data.nbytes + M.indices.nbytes + M.indptr.nbytes + 12 * nnz) / 2 ** 20


def k_livre(K, livre: np.ndarray, idx: np.ndarray, livre_sim) -> tuple:
    """(K livre simetrizada M, fator_simetrico(M) ou None): a guardada se houver (mesmo objeto K, mesmos livres)."""
    from .solver_rapido import fator_simetrico
    if _trab.get("K") is K:
        return _do_trabalhador(K, livre, idx, livre_sim)
    e = _estado
    if not e or e.get("thread") != threading.get_ident():
        return livre_sim(K, idx, 1.0), None
    ch = (id(K), np.packbits(np.asarray(livre, bool)).tobytes())
    it = e["itens"].get(ch)
    if it is not None and it[0] is K:
        e["usos"] += 1
        return it[1], it[2]
    M = livre_sim(K, idx, 1.0)
    fator = fator_simetrico(M)
    mb = _mb(M, fator)
    if e["mb"] + mb <= e["teto"]:
        e["itens"][ch] = (K, M, fator, mb)
        e["mb"] += mb
    return M, fator



def no_trabalhador(K) -> None:
    """No processo trabalhador: a K desta tarefa; a K livre e a LU guardadas valem se for a mesma K (o mesmo objeto,
    guardado entre as tarefas); K nova solta as anteriores."""
    if _trab.get("K") is not K:
        _trab.clear()
        _trab["K"] = K


def _do_trabalhador(K, livre, idx, livre_sim) -> tuple:
    from .solver_rapido import fator_simetrico
    ch = np.packbits(np.asarray(livre, bool)).tobytes()
    if _trab.get("livre") == ch:
        _estado_trab_usos[0] += 1
        return _trab["M"], _trab["fator"]
    for k in ("livre", "M", "fator"):                 # a anterior sai antes da nova (uma LU por vez)
        _trab.pop(k, None)
    M = livre_sim(K, idx, 1.0)
    fator = fator_simetrico(M)
    _trab.update(livre=ch, M=M, fator=fator)
    return M, fator


_estado_trab_usos = [0]


def usos_trabalhador() -> int:
    """Quantas vezes a K livre e a LU guardadas no trabalhador foram reaproveitadas (testes)."""
    return _estado_trab_usos[0]
