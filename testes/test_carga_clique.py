"""Carga por clique — núcleo (nucleo/carga_clique.py, pedido de 17/dez): cada tipo grava no modelo pelas funções do
modelador, com as unidades da tela (kN, kN/m, kN·m, mm); prévia com o valor; erros claros (zero, fora da barra,
entidade que sumiu); apoio pronto e personalizado; a carga gravada roda na análise."""
import numpy as np
import pytest

from nucleo import carga_clique as CC
from nucleo import modelador as M


def _viga():
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    a, b, c = (M.adicionar_no(m, x, 0, 0) for x in (0, 2000, 4000))
    f1 = M.adicionar_barra(m, a, b, "T48")
    f2 = M.adicionar_barra(m, b, c, "T48")
    return m, (a, b, c), (f1, f2)


def test_forca_e_momento_no_no_em_N_e_Nmm():
    m, (a, b, c), _ = _viga()
    msg = CC.aplicar(m, "no", [b, c], {"padrao": "SC", "direcao": "Gravity", "valor": 5.0})
    assert "padrão novo" in msg and "2 nó(s)" in msg
    nos = m.padroes["SC"].nos
    assert [j for j, _ in nos] == [b, c] and list(nos[0][1]) == [0, 0, -5000.0, 0, 0, 0]
    CC.aplicar(m, "momento", [b], {"padrao": "SC", "direcao": "-Y", "valor": 2.0})
    assert list(m.padroes["SC"].nos[-1][1]) == [0, 0, 0, 0, -2e6, 0]
    CC.aplicar(m, "no", [b], {"padrao": "SC", "direcao": "X", "valor": -1.5})   # valor negativo inverte
    assert m.padroes["SC"].nos[-1][1][0] == pytest.approx(-1500)


def test_distribuida_e_trapezio_nas_barras():
    m, _, (f1, f2) = _viga()
    CC.aplicar(m, "dist", [f1, f2], {"padrao": "D", "direcao": "Gravity", "valor": 2.0})
    c = m.padroes["D"].barras
    assert [x.barra for x in c] == [f1, f2] and c[0].trechos == [(0.0, 2000.0, 2.0, 2.0)]
    assert list(c[0].direcao) == [0, 0, -1]
    CC.aplicar(m, "dist", [f1], {"padrao": "D", "direcao": "-X", "valor": 1.0, "variavel": True, "valor_fim": 3.0})
    t = m.padroes["D"].barras[-1]
    assert list(t.direcao) == [1, 0, 0] and t.trechos[0][2:] == (-1.0, -3.0)


def test_concentrada_na_barra_absoluta_e_relativa():
    m, _, (f1, _) = _viga()
    CC.aplicar(m, "ponto", [f1], {"padrao": "P", "direcao": "Gravity", "valor": 3.0, "dist": 500.0})
    CC.aplicar(m, "ponto", [f1], {"padrao": "P", "direcao": "Z", "valor": 1.0, "dist": 0.25, "medida": "rel"})
    p0, p1 = m.padroes["P"].pontos
    assert (p0.barra, p0.dist, p0.P) == (f1, 500.0, 3000.0) and list(p0.direcao) == [0, 0, -1]
    assert p1.dist == pytest.approx(500.0) and list(p1.direcao) == [0, 0, 1]
    with pytest.raises(ValueError, match="fora da barra"):
        CC.aplicar(m, "ponto", [f1], {"padrao": "P", "direcao": "Gravity", "valor": 3.0, "dist": 2500.0})


def test_apoio_pronto_e_personalizado():
    m, (a, b, c), _ = _viga()
    CC.aplicar(m, "apoio", [a], {"apoio": "Rótula (fixo)"})
    assert m.restricoes[a] == (True, True, True, False, False, False)
    CC.aplicar(m, "apoio", [c], {"apoio": "Personalizado", "gdl": "u2, U3 r1"})
    assert m.restricoes[c] == (False, True, True, True, False, False)
    CC.aplicar(m, "apoio", [c], {"apoio": "Livre"})
    assert c not in m.restricoes
    with pytest.raises(ValueError, match="desconhecido"):
        CC.restricao({"apoio": "Personalizado", "gdl": "U4"})


def test_erros_e_avisos_dos_parametros():
    m, (a, b, c), (f1, _) = _viga()
    with pytest.raises(ValueError, match="Nada selecionado"):
        CC.aplicar(m, "no", [], {"padrao": "X", "valor": 1.0})
    with pytest.raises(ValueError, match="zero"):
        CC.aplicar(m, "no", [b], {"padrao": "X", "valor": 0.0})
    with pytest.raises(ValueError, match="não existe"):
        CC.aplicar(m, "dist", [99], {"padrao": "X", "valor": 1.0})
    assert "X" not in m.padroes                                           # nada criado quando falha antes
    assert CC.avisos_parametros("no", {"valor": 0.0}) == ["valor zero"]
    assert "unidade trocada" in CC.avisos_parametros("dist", {"valor": 2000.0})[0]
    assert CC.avisos_parametros("ponto", {"valor": 1.0, "dist": 1.5, "medida": "rel"})
    assert "RETIRADO" in CC.avisos_parametros("apoio", {"apoio": "Livre"})[0]


def test_previa_setas_com_valor_sem_gravar():
    m, (a, b, c), (f1, f2) = _viga()
    pv = CC.previa(m, "no", [b, 99], {"direcao": "Gravity", "valor": 5.0}, tam=4000)
    assert len(pv) == 1 and pv[0]["texto"] == "5 kN"
    assert np.allclose(pv[0]["ponto"] + pv[0]["vetor"], m.juntas[b]) and pv[0]["vetor"][2] < 0   # ponta no nó
    pd = CC.previa(m, "dist", [f1], {"direcao": "Gravity", "valor": 2.0}, tam=4000)
    assert len(pd) == 5 and [x["texto"] for x in pd].count("2 kN/m") == 1
    pp = CC.previa(m, "ponto", [f2], {"direcao": "Gravity", "valor": 1.5, "dist": 0.5, "medida": "rel"}, tam=4000)
    assert np.allclose((pp[0]["ponto"] + pp[0]["vetor"])[:1], [3000.0]) and "@ 1000 mm" in pp[0]["texto"]
    pa = CC.previa(m, "apoio", [a], {"apoio": "Engaste"})
    assert pa[0]["restricao"] == (True,) * 6
    assert all(not (p.nos or p.barras or p.pontos) for p in m.padroes.values())   # prévia não grava


def test_carga_por_clique_roda_na_analise(tmp_path):
    """A concentrada gravada pelo clique entra na análise: reação vertical = soma das cargas."""
    from nucleo.projeto import Projeto
    m, (a, b, c), (f1, f2) = _viga()
    CC.aplicar(m, "apoio", [a], {"apoio": "Engaste"})
    CC.aplicar(m, "ponto", [f2], {"padrao": "P", "direcao": "Gravity", "valor": 2.0, "dist": 1000.0})
    CC.aplicar(m, "no", [c], {"padrao": "P", "direcao": "Gravity", "valor": 1.0})
    M.definir_combinacao(m, "C1", [("P", 1.0)])
    proj = Projeto(tmp_path / "v.$2k", tmp_path / "t", m)
    rod = proj.rodar("C1", "1a", "interno")
    F3 = sum(r["F3"] for r in proj.reacoes(rod))
    assert F3 == pytest.approx(3.0, rel=1e-6)                             # kN
