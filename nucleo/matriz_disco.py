"""Matriz esparsa guardada num arquivo temporário mapeado na memória (tempo-57): a rigidez inteira K da 1ª ordem em
cascas, que só volta a ser lida depois da fatoração (reações, conferência do resíduo, sistema das combinações
seguintes), sai da memória reservada do processo enquanto o SuperLU fatora — no galpão em cascas (1,6 M GDL) eram
~1 GB vivos ao lado da matriz permutada e da reserva do SuperLU, e a fatoração caía por falta de memória em 1/3 da
RAM. Os mesmos bytes (data, indices, indptr): as contas com ela dão os mesmos números, bit a bit.

As páginas são do arquivo (o sistema as lê e as solta quando quer; não contam na memória reservada nem no teto do
Job Object). Arquivo temporário (apagado pelo sistema quando o último mapeamento fecha, também se o programa cair).
Somente leitura: escrever na matriz dá erro (ninguém escreve na K guardada)."""
from __future__ import annotations

import sys
import tempfile

import numpy as np

FRACAO = 0.1             # vai ao disco se a matriz passa desta fração do orçamento de memória (paralelo.orcamento_mb)


def _mb(K) -> float:
    return (K.data.nbytes + K.indices.nbytes + K.indptr.nbytes) / 2 ** 20


def vale(K) -> bool:
    """Vale mandar K ao disco? Só a matriz grande (o arquivo custa ~1 s por GB)."""
    if sys.platform == "emscripten":                         # navegador: sem mmap
        return False
    from .paralelo import orcamento_mb
    return _mb(K) > FRACAO * orcamento_mb()


def em_disco(K):
    """A mesma CSR/CSC de K com os vetores num arquivo mapeado (somente leitura); a de K pode ser solta."""
    arrs = [np.ascontiguousarray(a) for a in (K.data, K.indices, K.indptr)]
    pos, total = [], 0
    for a in arrs:
        total = -(-total // 64) * 64                         # cada vetor alinhado
        pos.append(total)
        total += a.nbytes
    with tempfile.TemporaryFile(prefix="openfrim-k-") as f:  # Windows: apagado ao fechar o último mapeamento
        for a, p in zip(arrs, pos):
            f.seek(p)
            f.write(memoryview(a).cast("B") if a.size else b"")
        f.truncate(max(total, 1))
        f.flush()
        mm = np.memmap(f, dtype=np.uint8, mode="r", shape=(max(total, 1),))
    vs = [mm[p:p + a.nbytes].view(a.dtype) for a, p in zip(arrs, pos)]
    novo = type(K)(K.shape, dtype=K.dtype)
    novo.data, novo.indices, novo.indptr = vs
    novo.has_sorted_indices = K.has_sorted_indices
    novo.has_canonical_format = K.has_canonical_format
    return novo
