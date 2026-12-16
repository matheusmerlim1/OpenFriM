"""Tubos do andaime lidos do SOLIDWORKS não se tocam no eixo (a abraçadeira deixa um ao lado do outro): ligar_tubos
põe um nó em cada eixo e uma barra curta entre eles — a abraçadeira (pedido de 15/dez, conjunto do andaime)."""
import numpy as np
import pytest

from nucleo import abracadeiras as AB
from nucleo import feixe_conjunto as FC
from nucleo import ligar_tubos as LT
from nucleo import modelador as M
from nucleo.projeto import Projeto

P = 4000.0                                         # N, no meio da travessa


def _portico(tmp_path, desloc=48.3):
    """Dois montantes de 3 m (pés engastados) e uma travessa a 2 m encostada por fora (eixo a `desloc` mm em y)."""
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    for x in (0, 2000):
        M.adicionar_barra(m, M.adicionar_no(m, x, 0, 0), M.adicionar_no(m, x, 0, 3000), "T48")
        M.definir_apoio(m, M.adicionar_no(m, x, 0, 0), M.APOIOS["Engaste"])   # rotulado: plano, cai de lado
    meio = M.adicionar_no(m, 1000, desloc, 2000)
    M.adicionar_barra(m, M.adicionar_no(m, -100, desloc, 2000), meio, "T48")      # sobra de 100 mm
    M.adicionar_barra(m, meio, M.adicionar_no(m, 2100, desloc, 2000), "T48")
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["LIVE"] = M.Padrao("LIVE", 0.0)
    M.carga_nodal(m, "LIVE", meio, (0, 0, -P, 0, 0, 0))
    M.definir_combinacao(m, "L", [("LIVE", 1.0)])
    return m, Projeto(tmp_path / "p.$2k", tmp_path / "t", m)


def test_pares_e_tubo_1_vertical():
    tubos = [((0, 0, 0), (0, 0, 3000), "montante"), ((-100, 48, 2000), (2100, 48, 2000), "travessa"),
             ((0, 500, 0), (0, 500, 3000), "montante")]
    ps = LT.pares(tubos, 60.0, 200.0)
    assert len(ps) == 1 and ps[0][0] == 0 and ps[0][2] == 1          # o montante é o tubo 1
    assert ps[0][1] == pytest.approx(2000) and ps[0][3] == pytest.approx(100) and ps[0][4] == pytest.approx(48)
    assert LT.pares(tubos, 40.0, 200.0) == []                          # longe demais


def test_ligar_poe_barra_curta_e_abracadeira_le_a_forca(tmp_path):
    m, p = _portico(tmp_path)
    r = LT.ligar(m)
    assert r["dist_max"] == pytest.approx(1.25 * 48.3) and len(r["barras_novas"]) == 2 and not r["isolados"]
    for f in r["barras_novas"]:
        b = m.barras[f]
        assert LT.eh_ligacao(m, f) and m.juntas[b["i"]][1] == 0 and m.juntas[b["j"]][1] == pytest.approx(48.3)
        assert m.juntas[b["i"]][2] == pytest.approx(2000)                   # no montante, na altura da travessa
    assert m.secoes[m.barras[r["barras_novas"][0]]["secao"]]["Shape"] == "Circle"
    ab = [x for x in AB.abracadeiras(m) if LT.eh_ligacao(m, x["tubo2"][0][0])]
    assert len(ab) == 2 and {x["tipo"] for x in ab} == {"RA"}
    res = AB.verificar(p, ["L"])
    for x in res["abracadeiras"]:
        assert x["Ed"]["Fs1"] == pytest.approx(1.5 * P / 2e3, rel=1e-3)    # metade da carga escorrega em cada
    assert not any(LT.eh_ligacao(m, f) for f in p.verificar_aisc("1a", True, "interno"))   # fora da AISC


def test_tubo_sem_contato_e_cruzamento_no_eixo(tmp_path):
    m, _ = _portico(tmp_path, desloc=0.0)                 # travessa no eixo dos montantes: o mesmo nó
    M.adicionar_barra(m, M.adicionar_no(m, 5000, 0, 0), M.adicionar_no(m, 5000, 0, 1000), "T48")
    r = LT.ligar(m)
    assert r["barras_novas"] == [] and r["coincidentes"] == 2 and len(r["isolados"]) == 1
    meio = [n for n, c in m.juntas.items() if np.allclose(c, (0, 0, 2000))]
    assert len(meio) == 1 and sum(meio[0] in (b["i"], b["j"]) for b in m.barras.values()) == 4


def test_tubos_lado_a_lado_viram_uma_linha_com_n_tubos(tmp_path):
    """Travessa tripla (3 tubos paralelos encostados): pedido de 16/dez — tubos lado a lado são UMA linha para o
    programa, calculada com a quantidade de tubos (antes: 3 barras ligadas por abraçadeiras paralelas). Caminho SEM
    ação conjunta (opção de comparação; o padrão é o feixe em conjunto — test_feixe_conjunto)."""
    m, p = _portico(tmp_path)
    FC.definir(m, False)
    for y in (98.3, 148.3):                                   # 2º e 3º tubos da tripla, por fora
        M.adicionar_barra(m, M.adicionar_no(m, -100, y, 2000), M.adicionar_no(m, 2100, y, 2000), "T48")
    r = LT.ligar(m)
    assert len(r["feixes"]) == 1 and r["feixes"][0][1] == 3 and not r["isolados"] and not r["grupos_soltos"]
    trav = [b for b in m.barras.values() if abs(m.juntas[b["i"]][2] - 2000) < 1 and abs(m.juntas[b["j"]][2] - 2000) < 1
            and not LT.eh_ligacao(m, [f for f, x in m.barras.items() if x is b][0])]
    assert trav and {b["secao"] for b in trav} == {"TUBO 48.3x3.2 x3-A36"}
    assert all(abs(m.juntas[b[q]][1] - 98.3) < 1e-6 for b in trav for q in ("i", "j"))   # no MEIO dos 3 (16/dez)
    for f in r["barras_novas"]:                    # montante → centro do feixe (98,3 mm); o tubo encostado fica a 50
        b = m.barras[f]
        assert m.juntas[b["j"]][1] - m.juntas[b["i"]][1] == pytest.approx(98.3)
        assert b["exc_j"] == pytest.approx([0, -50.0, 0])
    assert m.secoes["TUBO 48.3x3.2 x3-A36"]["Area"] == pytest.approx(3 * m.secoes["T48"]["Area"])
    assert not [x for x in AB.abracadeiras(m) if x["tipo"] == "PA"]
    res = AB.verificar(p, ["L"])
    ra = [x for x in res["abracadeiras"] if x["tipo"] == "RA"]
    assert len(ra) == 2 and all(x["tubos"] == 3 for x in ra)
    for x in ra:                                             # cada tubo do feixe com a sua abraçadeira: ÷ 3
        assert x["Ed"]["Fs1"] == pytest.approx(1.5 * P / 2e3 / 3, rel=1e-3)


def test_tubo_paralelo_so_num_trecho_ganha_abracadeira_pa(tmp_path):
    """Tubo encostado só num pedaço (não corre junto): continua separado, ligado por abraçadeira paralela (PA)."""
    m, p = _portico(tmp_path)
    fora = M.adicionar_no(m, 1000, 98.3, 2000)
    M.adicionar_barra(m, M.adicionar_no(m, 700, 98.3, 2000), fora, "T48")
    M.adicionar_barra(m, fora, M.adicionar_no(m, 1300, 98.3, 2000), "T48")
    M.carga_nodal(m, "LIVE", fora, (0, 0, -P, 0, 0, 0))
    r = LT.ligar(m)
    assert not r["feixes"] and not r["grupos_soltos"]
    assert len([x for x in AB.abracadeiras(m) if x["tipo"] == "PA"]) >= 2
    v = AB.verificar(p, ["L"])
    assert all(np.isfinite(x["razao"]) for x in v["abracadeiras"])


def test_grupo_solto_e_avisado():
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    M.adicionar_barra(m, M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000), "T48")
    M.adicionar_barra(m, M.adicionar_no(m, 0, 48.3, 1000), M.adicionar_no(m, 2000, 48.3, 1000), "T48")
    M.adicionar_barra(m, M.adicionar_no(m, 0, 0, 3000), M.adicionar_no(m, 0, 0, 4000), "T48")   # parte principal maior
    for x, y in ((5000, 0), (5960, 9)):                      # par que só encosta um no outro (num trecho: não é feixe)
        M.adicionar_barra(m, M.adicionar_no(m, x, y, 5000), M.adicionar_no(m, x + 1000, y, 5000), "T48")
    r = LT.ligar(m)
    assert not r["isolados"] and len(r["grupos_soltos"]) == 1
    assert all(m.juntas[m.barras[f]["i"]][2] == 5000 for f in r["grupos_soltos"][0])
