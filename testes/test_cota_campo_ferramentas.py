"""Cota do campo em foco nas ferramentas que faltavam (22/dez: "pode seguir com a cota nas ferramentas que faltam"):
Mão francesa, Plataforma, Contraventamento, Pega viga e Andaime em volta de um objeto. A geometria de cada cota é
comparada com a saída do gerador (segmentos da prévia / geometria do núcleo); na interface, o foco mostra, trocar de
caixa tira, mudar o valor acompanha e a câmera e o modelo não mudam. Offscreen não há pixels: confere a geometria."""
import math

import numpy as np
import pytest

from interface import cota_campo as CC
from interface.esboco import cotas_mao as CM
from interface.esboco import cotas_outros as CO
from interface.esboco import cotas_plataforma as CP
from nucleo import andaime as A
from nucleo import andaime_envolve as AV
from nucleo import andaime_plataforma as AP
from nucleo import esboco as S
from nucleo import mao_francesa as MF
from nucleo import modelador as M
from nucleo import pega_viga as PV
from testes.test_chapas import app, j  # noqa: F401
from testes.test_cota_campo import _atores

RET = [(0, 0, 0), (4000, 0, 0), (4000, 2000, 0), (0, 2000, 0)]


def _dist(g) -> float:
    return float(np.linalg.norm(np.asarray(g["p2"]) - np.asarray(g["p1"])))


def _tem_ponto(p, segs, papel) -> bool:
    return any(min(np.linalg.norm(np.asarray(a) - p), np.linalg.norm(np.asarray(b) - p)) < 1e-6
               for a, b, q in segs if q == papel)


# ---- geometria (sem Qt) ----------------------------------------------------------------------------------------------
def test_mao_altura_angulo_ponto_e_pendurais_batem_com_o_gerador():
    t = {**MF.PADRAO, "mf_comp": 3000.0, "mf_altura": 1500.0, "mf_ponto": 2500.0, "mf_pendurais": 2, "mf_qtd": 1,
         "diametro": 48.3}
    segs = MF.segmentos(t)
    h = CM.cota_mao("mf_altura", t)
    assert h["p2"] - h["p1"] == pytest.approx([0, 0, -1500.0]) and h["texto"] == "H = 1500"
    assert _tem_ponto(h["p2"], segs, "diagonal")                   # a cota vai até a ponta da inclinada na torre
    p = CM.cota_mao("mf_ponto", t)
    assert _dist(p) == pytest.approx(2500.0) and _tem_ponto(p["p2"], segs, "diagonal")
    a = CM.cota_mao("mf_angulo", t)
    assert a["texto"] == "31°" and round(math.degrees(math.atan2(1500, 2500))) == 31
    assert CC.linhas_da_cota(a).shape[0] == 2 * (2 + 24)          # 2 linhas do vértice + arco de 24 trechos
    pe = CM.cota_mao("mf_pendurais", t)
    xs = sorted(_dist(c) for c in CC.partes(pe))
    assert xs == pytest.approx(MF.geometria(t)["pend_x"]) and xs == pytest.approx([2500 / 3, 5000 / 3])
    assert CM.cota_mao("mf_inc_ini", t) is None                     # início 0: nada a mostrar
    assert CM.cota_mao("mf_dist", t) is None                        # uma só mão francesa


def test_mao_transversais_repeticao_guarda_corpo_e_lista():
    t = {**MF.PADRAO, "mf_comp": 3000.0, "mf_qtd": 2, "mf_dist": 1200.0, "mf_transv": 2, "mf_transv_recuo": 200.0,
         "mf_transv_passo": 600.0, "mf_gc_h": 1100.0, "mf_alturas": "1000; 1600", "mf_pontos": "2000; 2800"}
    assert _dist(CM.cota_mao("mf_transv_recuo", t)) == pytest.approx(200.0)
    assert _dist(CM.cota_mao("mf_transv_passo", t)) == pytest.approx(600.0)
    assert _dist(CM.cota_mao("mf_dist", t)) == pytest.approx(1200.0)
    assert CM.cota_mao("mf_gc_h", t)["p2"] - CM.cota_mao("mf_gc_h", t)["p1"] == pytest.approx([0, 0, 1100.0])
    hs = CM.cota_mao("mf_alturas", t)
    assert [c["texto"] for c in CC.partes(hs)] == ["H = 1000", "H = 1600"]
    assert CC.linhas_da_cota(hs).shape == (14, 3) and len(CC.partes(hs)) == 2


def test_plataforma_vaos_travessas_e_guarda_corpo():
    v = {"altura": 2000.0, "nivel": 2000.0, "vao_c": 1500.0, "vao_l": 1200.0, "plat_esp_t": 700.0}
    segs = AP.plataforma(RET, 2000.0, 2000.0, 1500.0, 1200.0, esp_t=700.0)
    g = CP.cota_plataforma("vao_c", v, RET)
    assert _dist(g) == pytest.approx(4000 / 3) and _tem_ponto(g["p2"], segs, "montante")
    assert _dist(CP.cota_plataforma("vao_l", v, RET)) == pytest.approx(1000.0)
    t = CP.cota_plataforma("plat_esp_t", v, RET)
    assert _dist(t) == pytest.approx(4000 / 6) and t["texto"] == "666,7 ≈ 700"
    assert CP.cota_plataforma("altura", v, RET)["p2"][2] == pytest.approx(2000.0)
    gc = CP.cota_plataforma("plat_gc_h", v, RET)
    assert gc["p1"][2] == pytest.approx(2000.0) and gc["p2"][2] == pytest.approx(3000.0)
    assert CP.cota_plataforma("plat_gc_h", {**v, "plat_gc": "sem"}, RET) is None


def test_contrav_pega_viga_e_envolve():
    ls = [{"id": 1, "a": (0, 0, 0), "b": (0, 0, 5000)}, {"id": 2, "a": (2000, 0, 0), "b": (2000, 0, 5000)}]
    c = CO.cota_contrav({"painel": 2000.0}, ls, [1, 2])
    segs = A.contraventamento(ls[0]["a"], ls[0]["b"], ls[1]["a"], ls[1]["b"], 2000.0)
    assert _dist(c) == pytest.approx(5000 / 3) and _tem_ponto(c["p2"], segs, "travessa")
    t = {**PV.PADRAO, "diametro": 48.3}
    g = PV.geometria(t)
    assert _dist(CO.cota_pegaviga("pv_esp", t)) == pytest.approx(g["xs"][1] - g["xs"][0])
    pr = CO.cota_pegaviga("pv_proj", t)
    a, x1, e3, e2, _ = g["quadro"]
    ponta = PV.mundo((g["xs"][0], g["pontas"][1], g["zs"][0]), x1, e3, e2, a)
    assert _dist(pr) == pytest.approx(300.0) and pr["p2"] == pytest.approx(ponta)   # ponta da transversal
    assert CO.cota_pegaviga("pv_fim", t)["texto"].endswith("(até o fim)")
    assert CO.cota_pegaviga("pv_mont_L", t) is None                 # sem montantes
    tm = {**t, "pv_mont_lado": "ambos", "pv_mont_L": 600.0}
    assert _dist(CO.cota_pegaviga("pv_mont_L", tm)) == pytest.approx(600.0)
    e = {**AV.PADRAO, "altura": 6000.0, "nivel": 1500.0, "env_raio": 1000.0, "montantes": 4}
    sv = AV.segmentos({**e, "diagonais": "zigue"})
    r = CO.cota_envolve("env_raio", e)
    assert _dist(r) == pytest.approx(1000.0) and _tem_ponto(r["p2"], sv, "montante")
    n = CO.cota_envolve("nivel", {**e, "nivel": 1400.0})
    assert _dist(n) == pytest.approx(1200.0) and n["texto"] == "1200 ≈ 1400"
    assert "arco" in CO.cota_envolve("env_giro", e)


# ---- interface -------------------------------------------------------------------------------------------------------
def _foco(app, j, chave):  # noqa: F811
    G = CC.gerente()
    G.foco(None, j.esb.pfs.campos[chave])
    app.processEvents()
    return G


def test_mao_foco_valor_troca_e_some(app, j):  # noqa: F811
    j.esb.iniciar_solda(MF.TIPO)
    e, pl = j.esb, j.vista
    e.pfs.definir("mf_comp", 3000.0)
    j.desenhar()
    cam = pl.camera_position
    G = _foco(app, j, "mf_altura")
    assert G.geo["texto"] == "H = 1500" and CC.NOME + "_txt" in _atores(pl)
    e.pfs.definir("mf_altura", 1800.0)                              # valor muda: a cota acompanha
    app.processEvents()
    assert G.geo["p2"] - G.geo["p1"] == pytest.approx([0, 0, -1800.0])
    G.mostrar(2000.0)                                               # digitando (antes do Enter)
    assert G.geo["texto"] == "H = 2000"
    G.foco(e.pfs.campos["mf_altura"], e.pfs.campos["mf_ponto"])     # outra caixa: troca
    assert G.campo is e.pfs.campos["mf_ponto"] and _dist(G.geo) == pytest.approx(3000.0)
    G.foco(None, e.pfs.campos["mf_n_viga"])                         # contagem: sem cota, some
    assert G.campo is None and CC.NOME + "_txt" not in _atores(pl)
    assert pl.camera_position == cam and len(j.proj.sap.barras) == 0
    for k in ("mf_angulo", "mf_pend_pos", "mf_gc_h"):
        assert getattr(e.pfs.campos[k], "_ofm_cota", None) is not None, k
    assert getattr(e.pfs.campos["diametro"], "_ofm_cota", None) is None


def test_plataforma_contrav_pegaviga_envolve_na_interface(app, j):  # noqa: F811
    m = j.proj.sap
    es = S.esboco_do_modelo(m)
    ids = [S.nova_linha(es, RET[k], RET[(k + 1) % 4])["id"] for k in range(4)]
    j.esb.iniciar_solda("plataforma")
    j.esb._fs = {"linhas": ids[:1]}
    j.desenhar()
    pl = j.vista
    cam = pl.camera_position
    G = _foco(app, j, "altura")
    assert G.geo["p2"][2] - G.geo["p1"][2] == pytest.approx(2000.0)
    G.foco(None, j.esb.pfs.campos["plat_gc_h"])
    assert G.geo["p1"][2] == pytest.approx(2000.0)
    G.foco(None, j.esb.pfs.campos["diagonais"])
    assert G.campo is None and CC.NOME + "_txt" not in _atores(pl)
    p1 = S.nova_linha(es, (0, 5000, 0), (0, 5000, 4000))["id"]      # contraventamento entre dois pilares
    p2 = S.nova_linha(es, (2000, 5000, 0), (2000, 5000, 4000))["id"]
    j.esb.iniciar_solda("contrav")
    j.esb._fs = {"linhas": [p1, p2]}
    G = _foco(app, j, "painel")
    assert _dist(G.geo) == pytest.approx(2000.0)
    f = M.adicionar_barra(m, M.adicionar_no(m, 0, 9000, 3000), M.adicionar_no(m, 6000, 9000, 3000),
                          M.secao_para(m, "W310X38.7"))
    j.esb.iniciar_solda(PV.TIPO)
    j.esb._fs = {"linhas": [], "viga": PV.dados_da_barra(m, f), "barra": f}
    G = _foco(app, j, "pv_esp")
    assert _dist(G.geo) == pytest.approx(1000.0)
    j.esb.iniciar_solda(AV.TIPO)
    G = _foco(app, j, "env_raio")
    assert _dist(G.geo) == pytest.approx(1000.0)
    G.foco(None, None)
    assert G.campo is None and pl.camera_position == cam
    assert len(m.barras) == 1                                       # só a viga: as cotas não mexem no modelo


def test_valor_da_cota_com_no_maximo_uma_casa():
    from interface.esboco.cotas_trelica import _txt
    assert _txt(1333.3333) == "1333,3" and _txt(800.0) == "800" and _txt(812.5) == "812,5"
