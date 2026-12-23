"""Bug (23/dez, print do usuário): 3 colunas selecionadas no esboço 3D → "nenhuma relação se aplica". Como no
SOLIDWORKS, várias linhas oferecem Igual, Paralela, Colinear e Ao longo de X/Y/Z (H/V no esboço 2D); Igual em N
linhas fica gravada como pares com a 1ª e o resolvedor mantém todas do mesmo tamanho."""
import types

import numpy as np
import pytest

from nucleo import esboco_prop as PR
from nucleo import esboco_rel as R


def _m(linhas, plano="Esboço 3D"):
    ls = [{"id": k + 1, "a": np.array(a, float), "b": np.array(b, float), "plano": plano, "perfil": ""}
          for k, (a, b) in enumerate(linhas)]
    return types.SimpleNamespace(esboco={"linhas": ls, "arcos": [], "pontos": [], "relacoes": [], "cotas": []},
                                 juntas={}, barras={})


def _L(m, k):
    ln = m.esboco["linhas"][k]
    return float(np.linalg.norm(ln["b"] - ln["a"]))


COLUNAS = [((0, 0, 0), (0, 0, 2000)), ((2500, 0, 0), (2500, 0, 2000)), ((2500, 2500, 0), (2500, 2500, 1500))]


def test_tres_linhas_3d_oferecem_igual_e_paralela():
    m = _m(COLUNAS)
    tipos = R.relacoes_possiveis(m, ["L1", "L2", "L3"])
    for t in ("igual", "paralela", "colinear", "ao_longo_z"):
        assert t in tipos
    assert "horizontal" not in tipos and "perpendicular" not in tipos


def test_igual_em_tres_linhas_segue_o_comprimento():
    m = _m(COLUNAS)
    R.adicionar_relacao(m, "igual", ["L1", "L2", "L3"])
    assert sorted(tuple(r["refs"]) for r in m.esboco["relacoes"]) == [("L1", "L2"), ("L1", "L3")]
    assert _L(m, 0) == pytest.approx(_L(m, 1), abs=1e-3) == pytest.approx(_L(m, 2), abs=1e-3)
    PR.mudar_linha_3d(m, "L1", 3000)
    assert [_L(m, k) for k in range(3)] == pytest.approx([3000, 3000, 3000], abs=0.01)


def test_ao_longo_z_em_varias_e_conflito_desfaz_tudo():
    m = _m(COLUNAS + [((0, 0, 0), (1000, 0, 0))])
    R.adicionar_relacao(m, "ao_longo_z", ["L1", "L2", "L3"])
    assert len(m.esboco["relacoes"]) == 3
    antes = [r.copy() for r in m.esboco["relacoes"]]
    R.adicionar_cota(m, "comprimento", ["L4"], 1000)
    R.adicionar_relacao(m, "ao_longo_x", ["L4"])
    R.adicionar_cota(m, "comprimento", ["L1"], 2000)
    R.adicionar_cota(m, "comprimento", ["L2"], 2000)
    with pytest.raises(ValueError):                            # L4 (1000) igual a L1 (2000) não dá
        R.adicionar_relacao(m, "igual", ["L1", "L2", "L4"])
    assert [r["tipo"] for r in m.esboco["relacoes"]] == [r["tipo"] for r in antes] + ["ao_longo_x"]


def test_esboco_2d_varias_linhas_e_duas_sem_mudanca():
    m = _m([((0, 0, 0), (1000, 0, 0)), ((0, 500, 0), (800, 500, 0)), ((0, 900, 0), (1200, 950, 0))],
           plano="Plano XY (Z = 0)")
    assert R.relacoes_possiveis(m, ["L1", "L2"]) == ["colinear", "paralela", "perpendicular", "igual"]
    tipos = R.relacoes_possiveis(m, ["L1", "L2", "L3"])
    assert "igual" in tipos and "paralela" in tipos and "horizontal" in tipos
    R.adicionar_relacao(m, "igual", ["L1", "L2", "L3"])
    assert _L(m, 0) == pytest.approx(_L(m, 1), abs=1e-3) == pytest.approx(_L(m, 2), abs=1e-3)
