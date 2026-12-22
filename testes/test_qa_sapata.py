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


def test_del_na_arvore_exclui_a_sapata_pelo_fluxo_proprio(tmp_path):
    """Bug: Del na sapata (árvore) caía no fluxo genérico e o log dizia 'nó 1 (Sapata) excluído' — parece que o nó
    saiu. Agora: 'Sapata do nó 1 excluída (o apoio continua; Ctrl+Z desfaz).'"""
    import os
    from pathlib import Path
    import pytest
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo import modelador as M
    from nucleo import sapatas as SP
    from nucleo.projeto import Projeto
    m = M.novo_modelo()
    m.secoes["W"] = dict(M.secao_catalogo("W310X38.7", "A36"), SectionName="W")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    M.adicionar_barra(m, a, b, "W")
    M.definir_apoio(m, a, (True,) * 6)
    SP.definir(m, a, {})
    m.arquivo = str(tmp_path / "p.$2k")
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(Projeto(Path(m.arquivo), tmp_path / "trab", m))
        logs = []
        j.log = logs.append
        j._arvore_excluir(("sapata", a))
        assert a not in j.proj.sap.sapatas and any(j.proj.sap.restricoes[a])
        assert logs[-1].startswith("Sapata do nó") and "o apoio continua" in logs[-1]
        j.desfazer()
        assert a in j.proj.sap.sapatas
    finally:
        j.modificado = False
        j.close()
