"""Regressões de QA do guarda-corpo (22/dez)."""
import pytest

from nucleo import guarda_corpo as G


@pytest.mark.parametrize("k", ["gc_h", "gc_vao", "gc_rodape", "gc_afast"])
@pytest.mark.parametrize("v", [float("nan"), float("inf"), "nan"])
def test_valor_nao_numerico_do_arquivo_e_recusado(k, v):
    """Bug: gc_h = nan (o .$2k editado à mão) passava por 'H <= 0' e gerava postes/travessas em NaN."""
    linhas = [([[0.0, 0.0, 0.0], [3000.0, 0.0, 0.0]], False)]
    assert G.geometria(dict(G.PADRAO), linhas)["postes"]
    with pytest.raises(ValueError, match="não é um número"):
        G.geometria(dict(G.PADRAO, **{k: v}), linhas)
