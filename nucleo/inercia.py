"""Acima da carga crítica na 2ª ordem do solver interno (24/dez): com a carga além da de flambagem (λ < 1) a
iteração P-Δ ainda "converge" para um equilíbrio instável — deslocamentos e esforços sem sentido físico, e o
programa não avisava (piperack pronto com λ = 0,35: deslocamento 5,5× o da 1ª ordem, OpenSees e PyNite cada um
com outro número). O SAP2000 avisa quando a rigidez tem autovalores negativos; aqui o mesmo, pela inércia
(lei de Sylvester) da matriz K + KG final: nº de pivôs negativos da LDLᵀ (densa) ou da LU simétrica do SuperLU
(pivô na diagonal, permutação de linhas = de colunas). Sem custo de fatoração nova: a da última iteração."""
from __future__ import annotations

import numpy as np

LIMITE_ESPARSA = 60000      # GDL: acima disto não copia o fator U só para contar (memória; 1/6 da RAM)


def negativos_densa(A) -> int:
    """Autovalores negativos de A simétrica pela LDLᵀ (Bunch-Kaufman: blocos 1×1 e 2×2 de D)."""
    from scipy.linalg import ldl
    _, D, _ = ldl(np.asarray(A, float))
    n, i, neg = len(D), 0, 0
    while i < n:
        if i + 1 < n and D[i + 1, i] != 0.0:
            neg += int((np.linalg.eigvalsh(D[i:i + 2, i:i + 2]) < 0).sum())
            i += 2
        else:
            neg += int(D[i, i] < 0)
            i += 1
    return neg


def negativos_superlu(lu, n: int) -> int | None:
    """Pivôs negativos da LU simétrica (SymmetricMode, diag_pivot_thresh = 0) = autovalores negativos quando as
    permutações de linha e coluna são iguais; None se não dá para saber (pivô fora da diagonal ou modelo grande)."""
    if lu is None or n > LIMITE_ESPARSA:
        return None
    if not np.array_equal(np.asarray(lu.perm_r), np.asarray(lu.perm_c)):
        return None
    return int((lu.U.diagonal() < 0).sum())


def aviso(negativos: int, combo: str = "") -> list[str]:
    if not negativos:
        return []
    return [f"2ª ordem da combinação {combo or '—'}: a rigidez K + KG tem {negativos} autovalor(es) negativo(s) "
            "— a carga passa da carga crítica de flambagem (λ < 1). O equilíbrio achado é instável e os resultados "
            "não valem; rode a flambagem e reforce/trave a estrutura."]
