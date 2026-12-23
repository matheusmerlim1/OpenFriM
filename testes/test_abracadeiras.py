"""Abraçadeiras do andaime pela EN 12811-1:2003 (pedido de 15/dez): Tabela C.1, equilíbrio das forças que as barras
fazem nos nós, conta à mão no contraventamento (vento só nas diagonais) e o botão Abraçadeiras da aba Resultados."""
import math

import numpy as np
import pytest

from nucleo import abracadeiras as AB
from nucleo import esboco as S
from nucleo import modelador as M
from nucleo import trelica3d as T3
from nucleo.projeto import Projeto
from testes.test_simulacoes import app, j  # noqa: F401

H = 3000.0                                       # N, vento no topo esquerdo


def _contrav(tmp_path, vento=True):
    """Dois pilares de 6 m, 3 m entre eles, painéis de 2 m, X; pés engastados; vento H no topo esquerdo (WIND)."""
    m = M.novo_modelo()
    e = S.esboco_do_modelo(m)
    S.nova_linha(e, (0, 0, 0), (0, 0, 6000))
    S.nova_linha(e, (3000, 0, 0), (3000, 0, 6000))
    T3.nova(m, "contrav", [ln["id"] for ln in e["linhas"]], painel=2000.0, diagonais="x", linhas_tubo=True)
    for n, c in m.juntas.items():
        if abs(c[2]) < 1:
            M.definir_apoio(m, n, M.APOIOS["Engaste"])
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["VENTO"] = M.Padrao("VENTO", 0.0)
    topo = next(n for n, c in m.juntas.items() if c[0] == 0 and c[2] == 6000)
    if vento:
        M.carga_nodal(m, "VENTO", topo, (H, 0, 0, 0, 0, 0))
    M.definir_combinacao(m, "W", [("VENTO", 1.0)])
    return Projeto(tmp_path / "c.$2k", tmp_path / "t", m), topo


def test_tabela_c1_e_resistencias_de_calculo():
    assert AB.TABELA_C1["RA"]["B"] == {"Fs": 15.0, "MB": 0.8, "Fp": 30.0, "MT": 0.13}
    assert AB.TABELA_C1["SW"]["A"]["Fs"] == 10.0 and AB.TABELA_C1["SF"]["B"]["MB"] == 1.4
    assert AB.resistencias("RA", "B")["Fs"] == pytest.approx(15.0 / 1.1)
    assert AB.resistencias("SW", "BB")["Fs"] == 15.0 / 1.1                  # giratória BB → usa a B
    r = AB.avaliar("RA", {"Fs1": 4.0, "Fs2": 2.0, "Fp": 3.0, "MB": 0.1, "MT": 0.0, "tubos": 1}, giro=False)
    esperado = 1.5 * 6.0 / (2 * 15 / 1.1) + 1.5 * 3 / (30 / 1.1) + 1.5 * 0.1 / (2.0 * 0.8 / 1.1)   # expressão (10)
    assert r["razoes"]["(10)"] == pytest.approx(esperado)
    a = AB.avaliar("RA", {"Fs1": 1.0, "Fs2": 0.0, "Fp": 0.0, "MB": 0.2, "MT": 0.0, "tubos": 1}, classe="A",
                   giro=False)
    assert "sem momento" in a["aviso"]                                      # classe A não tem MB na Tabela C.1


def test_errata_cen_expressao_10_e_tabela_c1():
    """Errata do CEN à EN 12811-1:2003 (aviso nacional da BS EN; já na UNE-EN 12811-1:2005): expressão (10) com
    2,0·MB,d (não 2,4) e luva de atrito SF classe B com MB,k = 1,4 kN·m (não 2,4). Regressão: não voltar a 2,4."""
    assert AB.DIV_MB_10 == 2.0 and AB.TABELA_C1["SF"]["B"]["MB"] == 1.4
    r = AB.avaliar("RA", {"Fs1": 0.0, "Fs2": 0.0, "Fp": 0.0, "MB": 0.4, "MT": 0.0, "tubos": 1}, giro=False)
    assert r["razoes"]["(10)"] == pytest.approx(1.5 * 0.4 / (2.0 * 0.8 / 1.1))      # = 0,825 (com 2,4 seria 0,6875)
    assert "MB/(2·MB,d)" in AB.__doc__


def test_forcas_das_barras_equilibram_cada_no(tmp_path):
    p, topo = _contrav(tmp_path)
    m = p.sap
    pontas = AB._pontas(p.esforcos(p.rodar("W", "1a", "interno")))
    soma = {n: np.zeros(3) for n in m.juntas}
    for f, b in m.barras.items():
        for q in ("i", "j"):
            soma[b[q]] += AB.no_da_barra(m, f, q, pontas[f][0 if q == "i" else 1])[0]
    for n, s in soma.items():
        if n not in m.restricoes:
            assert np.allclose(s, (-H / 1e3, 0, 0) if n == topo else 0.0, atol=1e-6)   # barras + carga = 0


def test_contraventamento_diagonal_conta_a_mao(tmp_path):
    """Vento H: cada painel tem cortante H dividida pelas 2 diagonais do X → N = (H/2)·L/b = 1,5 · 3,606/3 = 1,80 kN;
    a giratória da diagonal escorrega com N: razão = γF·N / (Fs,k/γM) = 1,5·1,80 / (15/1,1)."""
    p, _ = _contrav(tmp_path)
    lst = AB.abracadeiras(p.sap)
    assert {t: sum(a["tipo"] == t for a in lst) for t in AB.TIPOS} == {"RA": 8, "SW": 12, "PA": 0, "PA_F": 0}
    res = AB.verificar(p, ["W"])
    N = 1.5 * math.hypot(3000, 2000) / 3000
    pes = [x for x in res["abracadeiras"] if x["tipo"] == "SW" and p.sap.juntas[x["no"]][2] == 0]   # painel de baixo
    assert len(pes) == 2
    for sw in pes:
        assert sw["Ed"]["Fs2"] == pytest.approx(1.5 * N, rel=0.03)
        assert sw["razao"] == pytest.approx(1.5 * N / (15 / 1.1), rel=0.03)
    assert "Abraçadeiras (EN 12811-1:2003, classe B" in AB.resumo(res)
    nome, cols, lin = AB.tabela(res)
    assert nome.startswith("Couplers") and len(lin) == 20 and lin[0][11] == max(x[11] for x in lin)
    with pytest.raises(ValueError, match="nenhuma abraçadeira"):
        AB.verificar(Projeto(tmp_path / "v.$2k", tmp_path / "t2", M.novo_modelo()), ["W"])


def test_tubos_soltos_importados_viram_abracadeiras(tmp_path):
    """Tubos (seção Pipe) fora de feature — como os importados do SOLIDWORKS: pilar partido em 2 barras colineares é
    UM tubo; viga e diagonal ligadas a ele por abraçadeiras ortogonal e giratória; a diagonal leva o vento."""
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    n = [M.adicionar_no(m, *c) for c in [(0, 0, 0), (0, 0, 1500), (0, 0, 3000), (2000, 0, 0), (2000, 0, 3000)]]
    for a, b in [(0, 1), (1, 2), (3, 4), (2, 4), (3, 1)]:
        M.adicionar_barra(m, n[a], n[b], "T48")
    for k in (0, 3):
        M.definir_apoio(m, n[k], M.APOIOS["Engaste"])
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["VENTO"] = M.Padrao("VENTO", 0.0)
    M.carga_nodal(m, "VENTO", n[1], (-H, 0, 0, 0, 0, 0))
    M.definir_combinacao(m, "W", [("VENTO", 1.0)])
    soltos = AB._tubos_soltos(m, set())
    assert sorted(p_ for (_, _, p_), _ in soltos) == ["diagonal", "montante", "montante", "travessa"]
    abs_ = AB.abracadeiras(m)
    meio = [x for x in abs_ if x["no"] == n[1]]
    assert len(meio) == 1 and meio[0]["tipo"] == "SW" and meio[0]["feature"] == "tubos"   # pilar passa: não emenda
    res = AB.verificar(Projeto(tmp_path / "s.$2k", tmp_path / "t", m), ["W"])
    assert {x["tipo"] for x in res["abracadeiras"]} == {"RA", "SW"}
    assert max(x["razao"] for x in res["abracadeiras"]) > 0


def test_botao_abracadeiras_na_janela(j, tmp_path):
    p, _ = _contrav(tmp_path)
    p.salvar(tmp_path / "c.$2k")
    j.abrir(str(tmp_path / "c.$2k"))
    j._em_segundo_plano = lambda func, fim, *a, **k: fim(func(*a, **k))

    def escolher(d):
        d.marcar(["W"])
        d.cb_classe.setCurrentIndex(d.cb_classe.findData("A"))
        return True
    prm = j.abracadeiras(escolher)
    assert prm["combos"] == ["W"] and prm["classe"] == "A" and prm["gama_f"] == 1.5
    assert j.abrac_res["classe"] == "A" and len(j.abrac_res["abracadeiras"]) == 20
    assert any(t[0].startswith("Couplers") for t in j.tabelas_fadiga_icamento())
    j._dlg_tabelas.close()
    j.cb_combo.setCurrentText("W")
    j.cb_vista.setCurrentText("Esforço P")
    j.desenhar()
    assert any(k.startswith("abrac_") for k in j.vista.actors)              # bolinhas coloridas nos cruzamentos
    assert "abrac_maior" in j.vista.actors and "abrac_maior_rot-labels" in j.vista.actors   # a mais carregada
    pior, forca = AB.mais_carregada(j.abrac_res)
    assert pior["razao"] == max(x["razao"] for x in j.abrac_res["abracadeiras"])
    assert AB.texto_abracadeira(pior).startswith(f"nó {pior['no']} — ")


def test_tubo_partido_fora_do_eixo_nao_vira_abracadeira():
    """andaime real (15/dez): o nó de carga a 0,5 mm do eixo partia o tubo em dois trechos quase colineares e aparecia uma
    abraçadeira ortogonal falsa (Fs = normal do tubo, razão 11,5)."""
    from nucleo import modelador as M
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    a, n, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 1000, 0.5, 0), M.adicionar_no(m, 2000, 0, 0)
    M.adicionar_barra(m, a, n, "T48")
    M.adicionar_barra(m, n, b, "T48")
    assert not [x for x in AB.abracadeiras(m) if x["no"] == n]


def test_mostrar_abracadeiras_todas_maior_e_ponto_clicado(j, tmp_path):
    """Pedido de 16/dez: botão Analisar abraçadeiras com a escolha de mostrar todas com o fator, só a de maior fator,
    ou clicar numa conexão e ver o fator dela."""
    p, _ = _contrav(tmp_path)
    p.salvar(tmp_path / "c.$2k")
    j.abrir(str(tmp_path / "c.$2k"))
    j._em_segundo_plano = lambda func, fim, *a, **k: fim(func(*a, **k))
    bt = j.cm.paginas["3 Treliça e pau de carga"].botoes["Analisar abraçadeiras"]   # aba 3 (23/dez)
    assert bt.menu() is not None and len(bt.menu().actions()) == 5          # +1 (17/dez): Verificar abraçadeiras (remover / adicionar)
    assert any("Verificar abraçadeiras" in a.text() for a in bt.menu().actions())

    def escolher(d):
        d.marcar(["W"])
        assert d.cb_mostrar.findData("nenhum") < 0                        # ocultar só na seta, não no diálogo
        d.cb_mostrar.setCurrentIndex(d.cb_mostrar.findData("maior"))
        return True
    assert j.mostrar_abracadeiras("maior", escolher)["mostrar"] == "maior"   # sem resultado: verifica antes
    j.cb_combo.setCurrentText("W")
    j.desenhar()
    pior, _ = AB.mais_carregada(j.abrac_res)
    bolinhas = [k for k in j.vista.actors if k.startswith("abrac_#")]
    assert sum(j.vista.actors[k].GetMapper().GetInput().GetNumberOfPoints() for k in bolinhas) == 1   # só a maior
    assert "abrac_rot-labels" not in j.vista.actors and "abrac_maior" in j.vista.actors

    j.mostrar_abracadeiras("todas")
    n_nos = len({x["no"] for x in j.abrac_res["abracadeiras"]})
    assert "abrac_rot-labels" in j.vista.actors
    assert sum(j.vista.actors[k].GetMapper().GetInput().GetNumberOfPoints()
               for k in j.vista.actors if k.startswith("abrac_#")) == n_nos

    j.mostrar_abracadeiras("ponto")
    assert "abrac_rot-labels" not in j.vista.actors and "abrac_maior" not in j.vista.actors
    outro = next(x["no"] for x in j.abrac_res["abracadeiras"] if x["no"] != pior["no"])
    ren = j.vista.renderer
    ren.SetWorldPoint(*j.proj.sap.juntas[outro], 1.0)
    ren.WorldToDisplay()
    x, y = ren.GetDisplayPoint()[:2]
    assert j.clique_abracadeira(x + 3, y - 2) and j.abrac_sel == outro
    assert "abrac_maior" in j.vista.actors
    txt = j.rotulo_abracadeira(outro)
    fator = max(a["razao"] for a in j.abrac_res["abracadeiras"] if a["no"] == outro)
    assert txt.startswith(f"nó {j.proj.sap.nome_junta(outro)}: fator {fator:.2f}") and "Fs1" in txt
    assert not j.clique_abracadeira(-500, -500)                             # longe de tudo: não escolhe

    j.mostrar_abracadeiras("nenhum")
    assert not any(k.startswith("abrac_") for k in j.vista.actors)


def test_abracadeira_que_gira_so_escorregamento_e_rigida_com_mt():
    """Decisão do usuário (16/dez): "se estamos considerando que as abraçadeiras giram, não deve ser transmitido o
    momento ... a única verificação feita é por deslizamento". Padrão: só Fs (Fp como informação, sem MB/MT/(10) e
    sem a antiga 'Razão sem MT'); o caminho rígido (fora do padrão) continua com MT, (10) e o aviso de onde vem o MT."""
    e = {"Fs1": 1.0, "Fs2": 0.5, "Fp": 0.2, "MB": 0.05, "MT": 0.08, "tubos": 1}
    r = AB.avaliar("RA", e)                                                 # padrão: gira
    assert r["giro"] and set(r["razoes"]) == {"Fs1", "Fs2"} and r["governa"] == "Fs1"
    assert r["razao"] == pytest.approx(1.5 * 1.0 / (15 / 1.1)) and "razao_sem_mt" not in r
    assert r["info"]["Fp"] == pytest.approx(1.5 * 0.2 / (30 / 1.1)) and not r["aviso"]
    assert set(r["Ed"]) == {"Fs1", "Fs2", "Fp"}                             # MB e MT nem entram
    assert AB.avaliar("RA", {**e, "Fp": 30.0})["aviso"].startswith("Fp acima")   # informativo: não governa
    assert AB.avaliar("RA", {**e, "Fp": 30.0})["governa"] == "Fs1"
    sw = AB.avaliar("SW", e)
    assert sw["razoes"] == {"Fs": pytest.approx(1.5 * 1.0 / (15 / 1.1))} and not sw["info"]
    rig = AB.avaliar("RA", e, giro=False)
    assert rig["governa"] == "MT" and rig["razao"] == pytest.approx(1.5 * 0.08 / (0.13 / 1.1))
    assert "(10)" in rig["razoes"] and "torção" in rig["aviso"] and "Razão sem MT" not in rig["aviso"]
    res = {"abracadeiras": [{"no": 1, "tipo": "RA", "feature": "A", "papel2": "travessa", "combo": "C", **r}],
           "classe": "B", "gama_f": 1.5, "gama_m": 1.1, "norma": AB.NORMA, "giro": True}
    assert "sem o MT" not in AB.resumo(res) and "só escorregamento" in AB.resumo(res)
    nome, cols, lin = AB.tabela(res)
    assert "Razão sem MT" not in cols and "MT (kN·m)" not in cols and "MB (kN·m)" not in cols
    assert cols[11] == "Razão" and cols[10] == "Fp/Fp,d (info)" and len(cols) == len(lin[0])
    assert lin[0][11] == pytest.approx(r["razao"]) and lin[0][10] == pytest.approx(r["info"]["Fp"])
    res_r = {**res, "giro": False, "abracadeiras": [{**res["abracadeiras"][0], **rig}]}
    _, cols_r, lin_r = AB.tabela(res_r)
    assert cols_r[8:10] == ["MB (kN·m)", "MT (kN·m)"] and cols_r[11] == "Razão" and lin_r[0][12] == "MT"
