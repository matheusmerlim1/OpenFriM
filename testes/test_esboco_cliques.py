"""Ferramentas por cliques (nucleo/esboco_cliques.py): nº de cliques, criação, prévia, rótulo, direção tangente e
relações automáticas ao desenhar."""
import math

import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import esboco_cliques as C
from nucleo import esboco_geo as G
from nucleo import esboco_rel as R
from nucleo import modelador as M

PL = S.plano_base("XZ")


@pytest.mark.parametrize("ferr,pts,esperado", [
    ("linha_meio", [(0, 0), (500, 0)], ["L", "P"]),
    ("ret_centro", [(0, 0), (400, 300)], ["L"] * 6 + ["P"]),
    ("ret_3p", [(0, 0), (1000, 0), (0, 500)], ["L"] * 4),
    ("ponto", [(10, 20)], ["P"]),
    ("circulo", [(0, 0), (300, 0)], ["A"]),
    ("arco_centro", [(0, 0), (300, 0), (0, 300)], ["A"]),
    ("arco_3p", [(-300, 0), (300, 0), (0, 300)], ["A"]),
])
def test_criar_cada_ferramenta(ferr, pts, esperado):
    m = M.novo_modelo()
    assert C.CLIQUES[ferr] == len(pts)
    refs = C.criar(m, PL, ferr, pts)
    assert [r[0] for r in refs] == esperado
    assert all(R.existe(m.esboco, r) for r in refs)


def test_faltando_cliques_e_degenerado():
    m = M.novo_modelo()
    with pytest.raises(ValueError, match="faltam"):
        C.criar(m, PL, "circulo", [(0, 0)])
    with pytest.raises(ValueError):
        C.criar(m, PL, "arco_3p", [(0, 0), (100, 0), (200, 0)])           # alinhados
    with pytest.raises(ValueError, match="ponta"):
        C.criar(m, PL, "arco_tangente", [(0, 0), (100, 100)])


def test_previa_nao_mexe_no_modelo_e_segue_o_cursor():
    linhas = C.previa(PL, "circulo", [(0, 0)], (500, 0))
    assert len(linhas) == 1
    assert np.allclose(np.linalg.norm(linhas[0], axis=1), 500)
    assert len(C.previa(PL, "arco_centro", [(0, 0)], (500, 0))) == 1     # só o raio (linha guia)
    assert C.previa(PL, "circulo", [], (500, 0)) == []
    guia = C.previa(PL, "arco_3p", [(0, 0), (0, 0)], (0, 0))              # degenerado: só a guia, sem erro
    assert len(guia) == 1
    assert len(C.previa(PL, "ret_3p", [(0, 0), (1000, 0)], (0, 500))) == 4


def test_rotulos():
    assert C.rotulo(PL, "circulo", [(0, 0)], (300, 400)) == "R = 500"
    assert C.rotulo(PL, "ret_centro", [(0, 0)], (100, 50)) == "200 × 100"
    assert C.rotulo(PL, "linha_meio", [(0, 0)], (100, 0)) == "L = 200"
    assert C.rotulo(PL, "ret_3p", [(0, 0), (1000, 0)], (0, 300)) == "1000 × 300"


def test_tangente_na_ponta_de_linha_e_de_arco():
    m = M.novo_modelo()
    ln = G.linha(m, PL, (0, 0), (1000, 0))
    d, ref = C.tangente_em(m, PL, (1000, 0))
    assert np.allclose(d, (1, 0)) and ref == f"L{ln['id']}"
    d, _ = C.tangente_em(m, PL, (0, 0))
    assert np.allclose(d, (-1, 0))
    assert C.tangente_em(m, PL, (500, 0)) is None
    refs = C.criar(m, PL, "arco_tangente", [(1000, 0), (1000, 1000)], tangente=C.tangente_em(m, PL, (1000, 0)))
    o = R.entidade(m.esboco, refs[0])
    assert np.allclose(PL.para_2d(o["c"]), (1000, 500)) and G.varredura(o) == pytest.approx(math.pi)
    assert m.esboco["relacoes"][-1]["tipo"] == "tangente"
    d, ref = C.tangente_em(m, PL, (1000, 1000))                          # continua tangente ao arco
    assert ref == refs[0] and np.allclose(d, (-1, 0), atol=1e-9)


def test_relacoes_automaticas():
    assert C.relacoes_automaticas("grade", "H", "b", "L3", None) == [("horizontal", ["L3"])]
    assert C.relacoes_automaticas("meio", "", "b", "L3", "L1") == [("ponto_medio", ["L3.b", "L1"])]
    assert C.relacoes_automaticas("sobre a linha", "V", "a", "L3", "L1") == [("vertical", ["L3"]),
                                                                              ("coincidente", ["L3.a", "L1"])]
    assert C.relacoes_automaticas("meio", "", "b", "L3", "L3") == []      # não se relaciona com ela mesma
