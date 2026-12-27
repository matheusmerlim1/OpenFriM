"""K livre simetrizada e a sua LU guardadas durante a flambagem de várias combinações em série (rodada 27 de tempo).

As combinações da mesma malha têm a MESMA rigidez K (a Estrutura do solver_lote é guardada) e os mesmos GDL livres:
só a KG muda. Antes cada combinação (e cada parte independente, nucleo.flambagem_partes) refazia a K livre
simetrizada e a fatoração simétrica dela — no galpão de 9 600 GDL, ~0,25 s por combinação. Dentro de guardados()
(projeto_rodadas._lote_flambagem, quando a flambagem vai em série) a 1ª combinação guarda (K livre, LU) por
(K, GDL livres) e as outras usam: a mesma matriz e a mesma fatoração (determinística) → os mesmos λ e modos, bit a
bit. Só na thread que abriu o bloco; teto de memória: 1/6 da RAM livre no total das LU guardadas (acima, não
guarda: faz como antes). Tudo é solto no fim do bloco.
No trabalhador da flambagem em processos não se guarda: cada tarefa recebe uma K nova (pickle) e guardar a LU da
anterior subia o pico do trabalhador (~395 → 425 MB no galpão de 4 mil GDL) para ganhar ~4 %."""
from __future__ import annotations

import threading
from contextlib import contextmanager

import numpy as np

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
    e = _estado
    if not e or e.get("thread") != threading.get_ident():
        return livre_sim(K, idx, 1.0), None
    ch = (id(K), np.packbits(np.asarray(livre, bool)).tobytes())
    it = e["itens"].get(ch)
    if it is not None and it[0] is K:
        e["usos"] += 1
        return it[1], it[2]
    M = livre_sim(K, idx, 1.0)
    fator = fator_simetrico(M, idx // 6)            # casca-3: ordem pelos nós quando os padrões não agrupam
    mb = _mb(M, fator)
    if e["mb"] + mb <= e["teto"]:
        e["itens"][ch] = (K, M, fator, mb)
        e["mb"] += mb
    return M, fator

