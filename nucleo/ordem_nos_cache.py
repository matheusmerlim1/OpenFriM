"""Ordem dos nós guardada por padrão de termos (rodada 55 de tempo, 27/dez).

A 2ª ordem fatora K + KG(N) a cada iteração e em todas as combinações da mesma malha, sempre com o MESMO padrão
de termos (solver_rapido.soma_com_zeros soma KG nas posições de K) — só os valores mudam. A ordem de eliminação
de nucleo.ordem_nos depende só do padrão (a matriz dos grupos tem −1 em todo termo e a diagonal pela contagem),
assim como a matriz permutada A[p][:, p]: o padrão dela e de onde vem cada termo (nucleo.molde_esparso). Para um
padrão já visto (indptr e indices IGUAIS, conferidos termo a termo — nada de hash), a próxima matriz pula a ordem
MMD do grafo dos nós e as duas indexações do scipy; os valores saem por uma leitura indexada de A.data e a
fatoração recebe arrays idênticos aos de antes → resultado igual bit a bit.

Galpão sintético de 1 913 barras (64 mil GDL), uma iteração: ordem 22 ms + permutação 10 ms → ~5 ms.
Só guarda dentro de molde_esparso.guardando() (a 2ª ordem). Memória: até 2 padrões de até 4 milhões de termos
(r60: ou mais, se couberem em 10 % do orçamento de memória — molde_esparso.Moldes.guardavel) — indptr, indices
e a origem de cada termo da permutada (int32 desde a r60: ~12 bytes por termo); o mais antigo sai."""
from __future__ import annotations

from .molde_esparso import Moldes, ativo, aplicar, molde

_moldes = Moldes()


def permutada(A, ordem):
    """(p, A[p][:, p] em CSC) — a mesma matriz (arrays iguais) da indexação do scipy; p = ordem(A) (None: None,
    None). Padrão já visto: sem a ordem nem a indexação."""
    guardavel = A.format == "csc" and _moldes.guardavel(A)
    if guardavel and _moldes.itens:
        g = _moldes.achar(A)
        if g is not None:
            p, m = g
            return p, aplicar(A, m)
    p = ordem(A)
    if p is None:
        return None, None
    Ap = A[p][:, p].tocsc()
    if guardavel and ativo():
        m = molde(A, lambda M: M[p][:, p].tocsc())
        if m is not None and m[0].tobytes() == Ap.indptr.tobytes() and m[1].tobytes() == Ap.indices.tobytes():
            _moldes.por(A, b"", (p, m))
    return p, Ap


def limpar() -> None:
    """Esquece os padrões guardados (testes, memória)."""
    _moldes.limpar()
