"""Painel de cargas — núcleo do que veio do PropertyManager antigo (18/dez): componentes Fx…Mz, total repartido,
pressão × área, trecho da barra, apoio com atrito, editar uma carga/fixação da árvore (e o modelo intacto se a
edição falhar)."""
import numpy as np
import pytest

from nucleo import carga_clique as CC
from nucleo import carga_clique_editar as E
from nucleo import modelador as M


def _viga():
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    a, b, c = (M.adicionar_no(m, x, 0, 0) for x in (0, 2000, 6000))
    f1 = M.adicionar_barra(m, a, b, "T48")
    f2 = M.adicionar_barra(m, b, c, "T48")
    return m, (a, b, c), (f1, f2)


def test_componentes_fx_a_mz_de_uma_vez():
    m, (a, b, c), _ = _viga()
    par = {"padrao": "P", "direcao": CC.COMP, "fx": 1.0, "fy": -2.0, "fz": 0.0, "mx": 0.0, "my": 3.0, "mz": 0.0}
    CC.aplicar(m, "no", [b], par)
    assert list(m.padroes["P"].nos[-1][1]) == [1000.0, -2000.0, 0.0, 0.0, 3e6, 0.0]
    CC.aplicar(m, "momento", [c], {**par, "fx": 9.0})                   # momento: só Mx, My, Mz contam
    assert list(m.padroes["P"].nos[-1][1]) == [0, 0, 0, 0, 3e6, 0]
    assert CC.avisos_parametros("no", {"direcao": CC.COMP}) == ["todos os componentes são zero"]
    with pytest.raises(ValueError, match="componentes são zero"):
        CC.aplicar(m, "no", [b], {"padrao": "P", "direcao": CC.COMP})
    pv = CC.previa(m, "no", [b], par, tam=4000)
    assert pv and np.allclose(pv[0]["vetor"] / np.linalg.norm(pv[0]["vetor"]), np.array([1, -2, 0]) / 5 ** 0.5)


def test_total_repartido_nos_nos_e_nas_barras():
    m, (a, b, c), (f1, f2) = _viga()
    CC.aplicar(m, "no", [b, c], {"padrao": "T", "direcao": "Gravity", "valor": 10.0, "reparte": "total"})
    assert [F[2] for _, F in m.padroes["T"].nos] == [-5000.0, -5000.0]
    CC.aplicar(m, "dist", [f1, f2], {"padrao": "T", "direcao": "Gravity", "valor": 12.0, "reparte": "total"})
    qs = [c_.trechos[0][2] for c_ in m.padroes["T"].barras]
    assert qs == pytest.approx([2.0, 2.0])                                   # 12 kN ÷ 6 m = 2 kN/m em cada uma
    CC.aplicar(m, "ponto", [f1, f2], {"padrao": "T", "direcao": "Gravity", "valor": 4.0, "dist": 0.5,
                                       "medida": "rel", "reparte": "total"})
    assert [p.P for p in m.padroes["T"].pontos] == [2000.0, 2000.0]


def test_pressao_vezes_area():
    m, _, (f1, f2) = _viga()
    msg = CC.aplicar(m, "dist", [f1, f2], {"padrao": "V", "direcao": "X", "valor": 2.0, "reparte": "pressao",
                                           "area": 3.0})
    q1, q2 = (c.trechos[0][2] for c in m.padroes["V"].barras)
    assert q1 == pytest.approx(3.0 / 2.0) and q2 == pytest.approx(3.0 / 4.0)   # F = 6 kN; 3 kN por barra ÷ L
    assert "= 6 kN" in msg and "3 kN em cada uma" in msg
    assert CC.avisos_parametros("dist", {"valor": 2.0, "reparte": "pressao", "area": 0.0}) == ["área carregada zero"]


def test_trecho_da_barra_e_erro_fora_da_barra_nao_grava():
    m, _, (f1, _f2) = _viga()
    CC.aplicar(m, "dist", [f1], {"padrao": "D", "direcao": "Gravity", "valor": 2.0, "trecho": True, "a": 500.0,
                                 "b": 1500.0})
    assert m.padroes["D"].barras[0].trechos == [(500.0, 1500.0, 2.0, 2.0)]
    pr = CC.previa(m, "dist", [f1], {"direcao": "Gravity", "valor": 2.0, "trecho": True, "a": 500.0, "b": 1500.0})
    assert min(p["ponto"][0] for p in pr) == pytest.approx(500.0) and max(p["ponto"][0] for p in pr) == 1500.0
    with pytest.raises(ValueError, match="fora da barra"):
        CC.aplicar(m, "dist", [f1], {"padrao": "NOVO", "direcao": "Gravity", "valor": 2.0, "trecho": True,
                                     "a": 500.0, "b": 2500.0})
    assert "NOVO" not in m.padroes                                           # erro: nada criado


def test_apoio_deslizante_com_atrito():
    m, (a, b, c), _ = _viga()
    par = {"apoio": "Personalizado", "gdl": "R1 R2 R3", "atrito": True, "mu": 0.3}
    assert CC.restricao(par) == (True,) * 6                                  # translações presas pelo contato
    msg = CC.aplicar(m, "apoio", [c], par)
    assert m.atrito[c] == pytest.approx(0.3) and "atrito μ = 0,3" in msg
    CC.aplicar(m, "apoio", [c], {"apoio": "Engaste"})                        # sem atrito: o μ sai
    assert c not in m.atrito
    assert CC.avisos_parametros("apoio", {"apoio": "Engaste", "atrito": True, "mu": 0.0})
    with pytest.raises(ValueError, match="atrito"):
        CC.aplicar(m, "apoio", [c], {"apoio": "Engaste", "atrito": True, "mu": 0.0})


def test_ler_cada_tipo_da_arvore():
    m, (a, b, c), (f1, f2) = _viga()
    CC.aplicar(m, "no", [b], {"padrao": "P", "direcao": "Gravity", "valor": 5.0})
    CC.aplicar(m, "momento", [b], {"padrao": "P", "direcao": "-Y", "valor": 2.0})
    CC.aplicar(m, "no", [c], {"padrao": "P", "direcao": CC.COMP, "fx": 1.0, "fz": -1.0})
    CC.aplicar(m, "dist", [f2], {"padrao": "P", "direcao": "-X", "valor": 1.0, "variavel": True, "valor_fim": 3.0,
                                 "trecho": True, "a": 1000.0, "b": 3000.0})
    CC.aplicar(m, "ponto", [f1], {"padrao": "P", "direcao": "Y", "valor": 4.0, "dist": 500.0})
    CC.aplicar(m, "apoio", [a], {"apoio": "Rótula (fixo)"})
    assert E.ler(m, ("nodal", "P", 0)) == ("no", [b], {"padrao": "P", "direcao": "Gravity", "valor": 5.0})
    assert E.ler(m, ("nodal", "P", 1)) == ("momento", [b], {"padrao": "P", "direcao": "-Y", "valor": 2.0})
    t, sel, par = E.ler(m, ("nodal", "P", 2))
    assert t == "no" and par["direcao"] == CC.COMP and (par["fx"], par["fz"]) == (1.0, -1.0)
    t, sel, par = E.ler(m, ("dist", "P", 0))
    assert (t, sel, par["direcao"], par["valor"], par["valor_fim"]) == ("dist", [f2], "-X", 1.0, 3.0)
    assert par["variavel"] and par["trecho"] and (par["a"], par["b"]) == (1000.0, 3000.0)
    t, sel, par = E.ler(m, ("pontual", "P", 0))
    assert (t, sel, par["direcao"], par["valor"], par["dist"]) == ("ponto", [f1], "Y", 4.0, 500.0)
    t, sel, par = E.ler(m, ("fixacao", a))
    assert (t, sel, par["apoio"], par["atrito"]) == ("apoio", [a], "Rótula (fixo)", False)
    assert E.editavel(("pontual", "P", 0)) and not E.editavel(("link", 1))


def test_editar_troca_a_antiga_e_erro_volta_tudo():
    m, (a, b, c), (f1, f2) = _viga()
    CC.aplicar(m, "no", [b], {"padrao": "P", "direcao": "Gravity", "valor": 5.0})
    CC.aplicar(m, "no", [c], {"padrao": "P", "direcao": "Gravity", "valor": 1.0})
    msg = CC.aplicar(m, "no", [b], {"padrao": "Q", "direcao": "X", "valor": 7.0}, editando=("nodal", "P", 0))
    assert "(editada)" in msg and [j for j, _ in m.padroes["P"].nos] == [c]
    assert list(m.padroes["Q"].nos[0][1][:3]) == [7000.0, 0, 0]
    antes = [list(F) for _, F in m.padroes["P"].nos]
    with pytest.raises(ValueError, match="zero"):                             # editar com valor zero: nada muda
        CC.aplicar(m, "no", [c], {"padrao": "P", "direcao": "X", "valor": 0.0}, editando=("nodal", "P", 0))
    assert [list(F) for _, F in m.padroes["P"].nos] == antes
    # distribuída com dois trechos: só o 1º é trocado, o 2º fica como carga separada
    from nucleo.sap.modelo_sap import CargaBarra
    m.padroes["P"].barras.append(CargaBarra(f2, M.DIRECOES["Gravity"], [(0, 1000, 1, 1), (2000, 3000, 2, 2)]))
    CC.aplicar(m, "dist", [f2], {"padrao": "P", "direcao": "Gravity", "valor": 4.0}, editando=("dist", "P", 0))
    assert sorted(c_.trechos[0] for c_ in m.padroes["P"].barras) == [(0.0, 4000.0, 4.0, 4.0), (2000, 3000, 2, 2)]
    # pontual: agora editável
    CC.aplicar(m, "ponto", [f1], {"padrao": "P", "direcao": "Gravity", "valor": 1.0, "dist": 100.0})
    CC.aplicar(m, "ponto", [f1], {"padrao": "P", "direcao": "Gravity", "valor": 3.0, "dist": 200.0},
               editando=("pontual", "P", 0))
    assert [(p.P, p.dist) for p in m.padroes["P"].pontos] == [(3000.0, 200.0)]
    # fixação: o nó que saiu da seleção fica livre
    CC.aplicar(m, "apoio", [a], {"apoio": "Engaste"})
    CC.aplicar(m, "apoio", [c], {"apoio": "Engaste"}, editando=("fixacao", a))
    assert a not in m.restricoes and m.restricoes[c] == (True,) * 6
