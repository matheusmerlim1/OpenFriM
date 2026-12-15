"""Botões de soldagem como no SOLIDWORKS (15/dez), núcleo: Aparar/Estender, Corte extrudado, Furo, Chanfro, Tampa
de extremidade, Reforço e Cordão de solda — geometria, análise e gravar/abrir."""
import numpy as np
import pytest

from nucleo import acessorios as ACC
from nucleo import aparar as AP
from nucleo import chapas as CH
from nucleo import esboco as S
from nucleo import modelador as MD
from nucleo.chapa_recursos import FUROS_ISO273
from nucleo.conversor_sap import montar_mastan
from nucleo.esboco_modelo import esbocos as ES
from nucleo.regioes_esboco import _area
from nucleo.solver import resolver_1a_ordem

XY = "Plano XY (Z = 0)"


def _sec(m, perfil="W200X26.6"):
    from nucleo.edicao.secoes import secao_para
    return secao_para(m, perfil, "A36")


def _area_liquida(rs):
    return sum(abs(_area(r["anel"])) - sum(abs(_area(f)) for f in r["furos"]) for r in rs)


def _ret(m, x0, y0, x1, y1):
    e = S.esboco_do_modelo(m)
    n = ES.novo(e, XY)
    P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for k in range(4):
        S.adicionar_linha(m, np.array([*P[k], 0.0]), np.array([*P[(k + 1) % 4], 0.0]), XY)
    ES.marcar(e, n, XY)
    return n


def test_aparar_encurta_e_estender_alonga_ate_o_eixo_do_limite():
    m = MD.novo_modelo()
    sec = _sec(m)
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, 0, 2000, 0)
    lim = MD.adicionar_barra(m, a, b, sec)                          # limite: eixo x = 0, y de 0 a 2000
    c, d = MD.adicionar_no(m, 1000, 800, 0), MD.adicionar_no(m, 200, 800, 0)
    f = MD.adicionar_barra(m, c, d, sec)                            # não chega no limite: estende 200 mm
    S.nova_linha(S.esboco_do_modelo(m), m.juntas[c], m.juntas[d], "Modelo", sec)
    r = AP.aparar_estender(m, f, lim)
    assert r["ponta"] == "j" and r["delta"] == pytest.approx(200.0) and r["partida"] is not None
    assert np.allclose(m.juntas[m.barras[f]["j"]], [0, 800, 0])
    assert m.barras[f]["j"] in (m.barras[lim]["j"], m.barras[r["partida"]]["i"])   # nó comum: o limite foi partido
    ln = next(x for x in S.esboco_do_modelo(m)["linhas"] if x["perfil"] == sec)
    assert np.allclose(ln["b"], [0, 800, 0])                         # a linha do membro acompanhou
    g = MD.adicionar_barra(m, MD.adicionar_no(m, 500, 1500, 0), MD.adicionar_no(m, -300, 1500, 0), sec)
    r = AP.aparar_estender(m, g, lim)                                # passa 300 mm do limite: apara
    assert r["delta"] == pytest.approx(-300.0) and np.allclose(m.juntas[m.barras[g]["j"]], [0, 1500, 0])
    h = MD.adicionar_barra(m, MD.adicionar_no(m, 100, 0, 500), MD.adicionar_no(m, 100, 900, 500), sec)
    with pytest.raises(ValueError):
        AP.aparar_estender(m, h, lim)                                # paralelas


def test_corte_extrudado_furo_e_chanfro_na_chapa_e_na_analise():
    m = MD.novo_modelo()
    c = CH.nova(m.esboco, _ret(m, 0, 0, 1000, 600), 10.0, "A36")
    base = _area_liquida(CH.regioes_da(m, c)[1])
    c["cortes"] = [_ret(m, 900, -100, 1100, 200)]                    # recorte que atravessa a borda
    assert _area_liquida(CH.regioes_da(m, c)[1]) == pytest.approx(base - 100 * 200)
    c["furos_assist"] = [[300.0, 300.0, 0.0, FUROS_ISO273["M20"]]]
    rs = CH.regioes_da(m, c)[1]
    assert len(rs[0]["furos"]) == 1
    assert _area_liquida(rs) == pytest.approx(base - 20000 - np.pi * 11 ** 2, rel=1e-3)
    c["chanfros"] = [[0.0, 600.0, 0.0, 50.0]]
    assert _area_liquida(CH.regioes_da(m, c)[1]) == pytest.approx(base - 20000 - np.pi * 121 - 1250, rel=1e-3)
    (k,) = CH.reconstruir(m)[c["nome"]]
    assert len(m.areas[k]["furos"]) == 1                             # a malha da análise também tem o furo
    from nucleo.sap.chapas_sap import malhas_areas
    ms, _ = malhas_areas(m, 50.0, lambda a: m.secoes_area[a["secao"]]["tipo"])
    pts = ms[k]["pts"]
    assert not np.any((np.linalg.norm(pts[:, :2] - [300, 300], axis=1) < 10.5))   # nenhum nó dentro do furo


def _portico_l(m):
    sec = _sec(m)
    a, b, c = (MD.adicionar_no(m, *p) for p in ((0, 0, 0), (2000, 0, 0), (2000, 0, 2000)))
    f1, f2 = MD.adicionar_barra(m, a, b, sec), MD.adicionar_barra(m, b, c, sec)
    return (a, b, c), (f1, f2)


def test_reforco_vira_casca_ligada_as_barras_e_enrijece_o_canto():
    def flecha(com_reforco):
        m = MD.novo_modelo()
        (a, b, c), (f1, f2) = _portico_l(m)
        MD.definir_apoio(m, a, (True,) * 6)
        m.padroes["DEAD"].peso_proprio = 0.0
        from nucleo.edicao.links_cargas import carga_nodal
        carga_nodal(m, "DEAD", c, [5000.0, 0, 0, 0, 0, 0])
        if com_reforco:
            ACC.reforco(m, S.esboco_do_modelo(m), b, [f1, f2], 300.0, 300.0, 10.0)
        mod, mapa = montar_mastan(m, "DEAD")
        r = resolver_1a_ordem(mod)
        return m, mod, abs(r.desloc[mapa["juntas"][c] - 1][0])
    _, _, sem = flecha(False)
    m, mod, com = flecha(True)
    assert len(mod.cascas) > 0 and com < 0.98 * sem
    k, = [k for k, a in m.areas.items() if a.get("reforco")]
    _, desenho = ACC.triangulo_reforco(m, S.esboco_do_modelo(m)["acessorios"][0])
    assert np.allclose(desenho[0], [2000 - 103.5, 0, 103.5], atol=1.0)   # encostado nas faces dos dois perfis


def test_tampa_e_solda_pesam_no_no_e_lista_de_soldas():
    m = MD.novo_modelo()
    (a, b, c), (f1, f2) = _portico_l(m)
    e = S.esboco_do_modelo(m)
    ACC.tampa(m, e, f2, "j", 6.0)
    s = ACC.solda(m, e, b, [f1, f2], 6.0)
    (ls,) = ACC.lista_soldas(m)
    assert ls["nome"] == s["nome"] and ls["garganta"] == pytest.approx(4.24)
    perim = 2 * (207 + 133)                                          # contorno de fora do W200X26.6 (aprox.)
    assert 0.8 * perim < ls["comprimento"] < 1.6 * perim
    P = dict(ACC.pesos(m))
    assert P[c] > 0 and P[b] == pytest.approx(m.materiais["A36"]["gama"] * 18 * ls["comprimento"])
    base, vet = ACC.prisma_tampa(m, e["acessorios"][0])
    assert np.allclose(vet, [0, 0, 6.0]) and base[:, 2].min() == pytest.approx(2000.0)


def test_gravar_e_abrir_mantem_recursos(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m = MD.novo_modelo()
    (a, b, c), (f1, f2) = _portico_l(m)
    e = S.esboco_do_modelo(m)
    ACC.reforco(m, e, b, [f1, f2], 250.0, 200.0, 8.0)
    ACC.tampa(m, e, f2, "j", 6.0, "dentro", 2.0)
    ACC.solda(m, e, b, [f1, f2], 5.0)
    ch = CH.nova(e, _ret(m, 3000, 0, 4000, 600), 10.0, "A36")
    ch.update(cortes=[_ret(m, 3900, -100, 4100, 200)], furos_assist=[[3300.0, 300.0, 0.0, 22.0]],
              chanfros=[[3000.0, 600.0, 0.0, 40.0]])
    CH.reconstruir(m)
    escrever_s2k(m, tmp_path / "w.$2k")
    m2 = ler_sap(tmp_path / "w.$2k")
    e2 = S.esboco_do_modelo(m2)
    assert [(x["tipo"], x["nome"]) for x in e2["acessorios"]] == [(x["tipo"], x["nome"]) for x in e["acessorios"]]
    assert e2["acessorios"][1]["direcao"] == "dentro" and e2["acessorios"][0]["d2"] == 200.0
    assert len([k for k, x in m2.areas.items() if x.get("reforco")]) == 1       # o reforço não duplica
    c2 = CH.lista(e2)[0]
    assert c2["cortes"] == ch["cortes"] and c2["furos_assist"] == ch["furos_assist"] and c2["chanfros"] == ch["chanfros"]


def test_cordao_segue_o_tratamento_de_canto():
    """Antes o cordão ficava na cota do nó (dentro da viga) mesmo com o pilar apoiado em cima dela (topo 1)."""
    from nucleo import cantos as K
    m = MD.novo_modelo()
    (a, b, c), (f1, f2) = _portico_l(m)
    e = S.esboco_do_modelo(m)
    s = ACC.solda(m, e, b, [f1, f2], 8.0)
    K.definir(m, e, b, "topo1")
    assert np.allclose(ACC.contorno_solda(m, s)[:, 2], 103.5, atol=0.5)   # na mesa de cima da viga
