"""Grupos do painel de cargas e de Fixação — núcleo (nucleo/carga_grupos*, pedido de 23/dez): um grupo por
configuração idêntica ao abrir (arquivo antigo), grupos guardados com nome e membros, ✓ grava só os grupos mudados
e desfaz tudo se um der erro, e o .$2k guarda grupos e cor do padrão (o SAP2000 continua lendo as cargas de sempre)."""
import numpy as np
import pytest

from nucleo import carga_clique as CC
from nucleo import carga_grupos as G
from nucleo import modelador as M
from nucleo.carga_grupos_aplicar import aplicar_grupos


def _portico():
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    n = [M.adicionar_no(m, x, 0, z) for x, z in ((0, 0), (0, 3000), (4000, 3000), (4000, 0), (6000, 3000))]
    fs = [M.adicionar_barra(m, n[k], n[k + 1], "T48") for k in range(3)] + [M.adicionar_barra(m, n[2], n[4], "T48")]
    return m, n, fs


def test_sem_grupo_guardado_um_grupo_por_configuracao_identica():
    m, n, fs = _portico()
    for j in (n[1], n[2]):                                   # aplicadas uma a uma: viram um grupo só
        CC.aplicar(m, "no", [j], {"padrao": "DEAD", "direcao": "Gravity", "valor": 10.0})
    CC.aplicar(m, "no", [n[4]], {"padrao": "DEAD", "direcao": "X", "valor": 2.0})
    CC.aplicar(m, "dist", [fs[1], fs[3]], {"padrao": "DEAD", "direcao": "Gravity", "valor": 1.0})   # L 4000 e 2000
    gs = G.grupos_padrao(m, "DEAD")
    assert [(g["nome"], g["tipo"], g["membros"]) for g in gs] == [
        ("Grupo 1", "no", [n[1], n[2]]), ("Grupo 2", "no", [n[4]]), ("Grupo 3", "dist", [fs[1], fs[3]])]
    assert gs[0]["par"]["direcao"] == "Gravity" and gs[0]["par"]["valor"] == 10.0 and gs[0]["lido"]
    assert "Força 10 kN (Gravidade (−Z))" == G.descricao_carga(m, "no", gs[0]["par"])


def test_grupo_guardado_pega_as_cargas_dele_e_ve_mudanca_por_fora():
    m, n, fs = _portico()
    par = {"padrao": "DEAD", "direcao": "X", "valor": 6.0, "reparte": "total"}
    CC.aplicar(m, "no", [n[1], n[2]], par)
    CC.aplicar(m, "no", [n[1]], {"padrao": "DEAD", "direcao": "X", "valor": 3.0})     # outra carga igual no mesmo nó
    m.padroes["DEAD"].grupos = [G.registro({"nome": "Vento", "tipo": "no", "par": par, "sel": [n[1], n[2]]})]
    gs = G.grupos_padrao(m, "DEAD")
    assert gs[0]["nome"] == "Vento" and not gs[0]["lido"] and gs[0]["par"]["reparte"] == "total"
    assert sorted(gs[0]["itens"]) == [("nodal", 0), ("nodal", 1)] and gs[1]["itens"] == [("nodal", 2)]
    m.padroes["DEAD"].nos[1] = (n[2], np.array([5000.0, 0, 0, 0, 0, 0]))              # mudou na tabela
    gs = G.grupos_padrao(m, "DEAD")
    assert gs[0]["nome"] == "Vento" and gs[0]["lido"] and len(gs[0]["itens"]) == 3     # fica com o dos membros


def _do_painel(gs, p):
    return [{"nome": g["nome"], "tipo": g["tipo"], "par": dict(g["par"], padrao=p), "sel": list(g["membros"]),
             "orig": {"padrao": p, "itens": list(g["itens"])}, "sujo": False} for g in gs]


def test_aplicar_so_os_mudados_e_desfazer_no_erro():
    m, n, fs = _portico()
    CC.aplicar(m, "no", [n[1]], {"padrao": "DEAD", "direcao": "Gravity", "valor": 1.234567})
    CC.aplicar(m, "no", [n[2]], {"padrao": "DEAD", "direcao": "X", "valor": 2.0})
    gs = _do_painel(G.grupos_padrao(m, "DEAD"), "DEAD")
    gs[1].update(sujo=True, sel=[n[2], n[4]], par=dict(gs[1]["par"], valor=5.0))
    gs.append({"nome": "Grupo 3", "tipo": "dist", "par": {"padrao": "LIVE", "direcao": "-Y", "valor": 2.0},
               "sel": [fs[0]], "orig": {}, "sujo": True})
    msgs = aplicar_grupos(m, gs, ["DEAD"])
    nos = m.padroes["DEAD"].nos
    assert nos[0][1][2] == pytest.approx(-1234.567)                                    # o não mudado fica igual
    assert [(j, F[0]) for j, F in nos[1:]] == [(n[2], 5000.0), (n[4], 5000.0)] and len(msgs) == 2
    assert [r["nome"] for r in m.padroes["DEAD"].grupos] == ["Grupo 1", "Grupo 2"]
    assert m.padroes["LIVE"].grupos[0]["membros"] == [fs[0]] and len(m.padroes["LIVE"].barras) == 1
    antes = [list(F) for _, F in m.padroes["DEAD"].nos]
    gs = _do_painel(G.grupos_padrao(m, "DEAD"), "DEAD")
    gs[0].update(sujo=True, par=dict(gs[0]["par"], valor=0.0))                         # erro: valor zero
    with pytest.raises(ValueError, match="zero"):
        aplicar_grupos(m, gs, ["DEAD"])
    assert [list(F) for _, F in m.padroes["DEAD"].nos] == antes
    gs[0].update(par=dict(gs[0]["par"], valor=1.0), excluido=True)                      # excluir o grupo
    aplicar_grupos(m, gs, ["DEAD"])
    assert [j for j, _ in m.padroes["DEAD"].nos] == [n[2], n[4]]


def test_grupos_de_fixacao_e_no_que_sai_fica_livre():
    m, n, _fs = _portico()
    CC.aplicar(m, "apoio", [n[0], n[3]], {"apoio": "Engaste"})
    CC.aplicar(m, "apoio", [n[4]], {"apoio": "Rótula (fixo)"})
    gs = G.grupos_fixacao(m)
    assert gs[0]["membros"] == [n[0], n[3]] and gs[0]["par"]["apoio"] == "Engaste" and len(gs) == 2
    assert G.descricao_fixacao(gs[1]["par"]) == "Rótula (fixo)"
    painel = [{"nome": g["nome"], "tipo": "apoio", "par": g["par"], "sel": list(g["membros"]),
               "orig": {"nos": list(g["membros"])}, "sujo": False} for g in gs]
    painel[0].update(sujo=True, sel=[n[0]])                                             # tira o nó 4 do grupo
    painel.append({"nome": "Rotulados", "tipo": "apoio", "par": {"apoio": "Personalizado", "gdl": "U1 U2 U3 R1"},
                   "sel": [n[1]], "orig": {}, "sujo": True})
    aplicar_grupos(m, painel, fixacao_aberta=True)
    assert n[3] not in m.restricoes and m.restricoes[n[1]] == (True, True, True, True, False, False)
    assert [g["nome"] for g in m.grupos_fixacao] == [g["nome"] for g in painel]
    assert [g["nome"] for g in G.grupos_fixacao(m)][-1] == "Rotulados"


def test_s2k_guarda_grupos_e_cor_e_arquivo_sap_sem_a_tabela(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m, n, fs = _portico()
    par = {"padrao": "DEAD2", "modo": "comp", "direcao": "comp", "fx": 1.0, "fz": -2.0}
    CC.aplicar(m, "dist", [fs[0], fs[1]], par)
    CC.aplicar(m, "apoio", [n[0], n[3]], {"apoio": "Engaste"})
    m.padroes["DEAD2"].cor = "#1e88e5"
    m.padroes["DEAD2"].grupos = [G.registro({"nome": "Grupo vento", "tipo": "dist", "par": par, "sel": fs[:2]})]
    m.grupos_fixacao = [G.registro({"nome": "Pés", "tipo": "apoio", "par": {"apoio": "Engaste"}, "sel": [n[0], n[3]]})]
    m2 = ler_sap(escrever_s2k(m, tmp_path / "g.$2k"))
    assert m2.padroes["DEAD2"].cor == "#1e88e5"
    (g,) = G.grupos_padrao(m2, "DEAD2")
    assert g["nome"] == "Grupo vento" and not g["lido"] and g["par"]["fz"] == -2.0 and g["membros"] == fs[:2]
    assert [(x["nome"], x["membros"]) for x in G.grupos_fixacao(m2)] == [("Pés", [n[0], n[3]])]
    sap = escrever_s2k(m, tmp_path / "s.$2k", limpo=True).read_text(encoding="utf-8")
    assert "GRUPOS DE CARGA" not in sap and "FRAME LOADS - DISTRIBUTED" in sap
