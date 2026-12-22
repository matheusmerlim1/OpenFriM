"""Regressões de QA da sapata (22/dez)."""
import math

from nucleo import sapatas_dados as D
from nucleo import sapatas_verif as V


def test_pilar_sem_carga_na_combinacao_nao_pede_malha_superior():
    """Bug: combinação com N = 0 no pilar (só o peso da sapata no solo, base toda comprimida) dava a malha superior
    com razão ∞ — 'NÃO ATENDE' sem haver levantamento. Com tração de verdade continua pedindo."""
    s = D.normalizar({})
    r = V.verificar(s, 300, 300, [("C1", [0, 0, 0, 0, 0, 0], False)])
    assert "sup" not in r["razoes"] or not math.isinf(r["razoes"]["sup"])
    r = V.verificar(s, 300, 300, [("C1", [0, 0, -50, 0, 0, 0], False)])
    assert math.isinf(r["razoes"]["sup"])


def test_dados_com_nan_ou_infinito_sao_recusados():
    """Bug: normalizar aceitava A = nan (o .$2k editado à mão) e as contas seguiam com NaN."""
    import pytest
    for v in (float("nan"), float("inf")):
        with pytest.raises(ValueError):
            D.normalizar({"A": v})
