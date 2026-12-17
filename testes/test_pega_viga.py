"""Pega viga (pedido de 17/dez: "modelaria um sistema de tubos para fixar em um perfil metálico. esse perfil metálico
já estaria modelado antes"): grade de tubos presa por grampos de viga numa barra de perfil I/U que já está no modelo —
geometria pelas medidas reais da seção (tubos encostados na mesa, partidos na alma, nunca atravessando), conferência
de colisão e de espaço para o grampo, feature do andaime (abraçadeiras RA longarina–travessa, links de grampo até a
viga partida, refazer/apagar emendando a viga), .$2k e análise rodando."""
import numpy as np
import pytest

from nucleo import abracadeiras as AB
from nucleo import esboco as S
from nucleo import ligar_tubos as LT
from nucleo import modelador as M
from nucleo import pega_viga as PV
from nucleo import pega_viga_conf as PVC
from nucleo import trelica3d as T3
from nucleo.andaime_exc import barras_por_tubo

W = "W310X38.7"              # d 310, bf 165, tf 9,65, tw 5,84
D = 48.3


def _viga(perfil=W, z=3000.0, L=6000.0, **barra):
    m = M.novo_modelo()
    s = M.secao_para(m, perfil)
    f = M.adicionar_barra(m, M.adicionar_no(m, 0, 0, z), M.adicionar_no(m, L, 0, z), s)
    m.barras[f].update(barra)
    return m, f


def _t(m, f, **par):
    return {**T3.PADRAO, **PV.dados_da_barra(m, f), **par, "tipo": PV.TIPO}


def _locais(t, papel=None):
    g = PV.geometria(t)
    return [(np.array(p), np.array(q), fil) for p, q, pp, fil in g["segs"] if papel in (None, pp)]


def test_geometria_pelas_medidas_do_perfil():
    """W310: fileira de fora encostada embaixo da mesa de baixo, a de dentro entre as mesas partida a 10 mm da alma,
    pontas 300 mm além da mesa, longarinas por fora das transversais; 3 estações a 1 m, centradas na viga."""
    m, f = _viga()
    t = _t(m, f)
    assert PV.resumo(t) == {"travessa": 9, "longarina": 2, "grampos": 6}
    fora = [x for x in _locais(t, "travessa") if x[2] == "fora"]
    dentro = [x for x in _locais(t, "travessa") if x[2] == "dentro"]
    assert sorted({round(p[0]) for p, _, _ in fora}) == [2000, 3000, 4000]
    p, q, _ = fora[0]
    assert p[2] == pytest.approx(-155 - D / 2) and (p[1], q[1]) == pytest.approx((-382.5, 382.5))
    assert {round(x[0][2], 2) for x in dentro} == {round(-155 + 9.65 + D / 2, 2)}
    pontas = sorted(round(v, 2) for p, q, _ in dentro[:2] for v in (p[1], q[1]))
    assert pontas == [-382.5, round(-2.92 - 10, 2), round(2.92 + 10, 2), 382.5]
    lo = _locais(t, "longarina")
    assert [round(p[1], 2) for p, _, _ in lo] == [round(-382.5 + D, 2), round(382.5 - D, 2)]
    assert lo[0][0][2] == pytest.approx(-155 - D / 2 - D) and (lo[0][0][0], lo[0][1][0]) == (1850.0, 4150.0)
    assert PVC.avisos(t) == [] and PVC.colisoes(t) == []


def test_passa_cima_trecho_e_perfil_u():
    m, f = _viga()
    t = _t(m, f, pv_modo="passa", pv_lado="cima", pv_ini=1000.0, pv_fim=3000.0, pv_n=2, pv_esp=1500.0,
           pv_long_lado="mais", pv_long_n=2)
    assert PV.resumo(t) == {"travessa": 2, "longarina": 2, "grampos": 4}
    assert {round(p[2], 2) for p, _, _ in _locais(t, "travessa")} == {round(155 + D / 2, 2)}
    assert sorted(round(p[0]) for p, _, _ in _locais(t, "travessa")) == [1250, 2750]
    assert all(p[1] > 0 for p, _, _ in _locais(t, "longarina"))
    with pytest.raises(ValueError, match="não cabem no trecho"):
        PV.geometria({**t, "pv_esp": 2500.0})
    with pytest.raises(ValueError, match="fora da viga"):
        PV.geometria({**t, "pv_fim": 7000.0})
    mu, fu = _viga("C310X30.8")                                # U: alma no dorso (−3) — só o pedaço do lado das abas
    tu = _t(mu, fu)
    assert tu["pv_forma"] == "U" and len([x for x in _locais(tu, "travessa") if x[2] == "dentro"]) == 3
    assert PVC.colisoes(tu) == []
    mc, fc = _viga("HSS48.3X3.0")
    with pytest.raises(ValueError, match="não é um perfil"):
        PV.dados_da_barra(mc, fc)


def test_insercao_e_giro_da_barra():
    """Nó no topo da viga (ponto de inserção 8): a fileira de fora fica d + Ø/2 abaixo do nó."""
    m, f = _viga(cardinal=8)
    t = _t(m, f)
    assert _locais(t, "travessa")[0][0][2] == pytest.approx(-310 - D / 2)
    assert PVC.colisoes(t) == []
    m2, f2 = _viga(ang=90.0)
    assert any("girada" in a for a in PVC.avisos(_t(m2, f2)))


def test_avisos_de_colisao_e_de_espaco():
    m, f = _viga()
    t = _t(m, f, pv_proj=50.0)
    av = PVC.avisos(t)
    assert any("sem espaço para o grampo" in a for a in av)
    assert any("longarina" in a and "lugar do grampo" in a for a in av)
    assert any("fora das transversais" in a for a in PVC.avisos(_t(m, f, pv_long_y=600.0)))
    assert any("não cabem as abraçadeiras" in a for a in PVC.avisos(_t(m, f, pv_esp=60.0)))
    baixa = _t(m, f, pv_d=60.0, pv_tf=8.0)                    # entre as mesas não cabe o tubo de Ø48,3
    assert any("mesa de cima" in a for a in PVC.avisos(baixa))
    g = PV.geometria(t)
    a, x1, e3, e2, _ = g["quadro"]
    pela_alma = [(PV.mundo((3000, -300, -100), x1, e3, e2, a), PV.mundo((3000, 300, -100), x1, e3, e2, a), "travessa")]
    assert ("travessa", "alma") == PVC.colisoes(t, pela_alma)[0][:2] and PVC.colisoes(t, pela_alma)[0][3]
    raso = [(PV.mundo((3000, -300, -170), x1, e3, e2, a), PV.mundo((3000, 300, -170), x1, e3, e2, a), "travessa")]
    pen = PVC.colisoes(t, raso)
    assert pen[0][1] == "mesa de baixo" and pen[0][2] == pytest.approx(155 - 170 + D / 2, abs=0.2) and not pen[0][3]


def test_feature_grampos_abracadeiras_refazer_e_apagar():
    m, f = _viga()
    t = T3.nova(m, PV.TIPO, [], **PV.dados_da_barra(m, f))
    assert t["nome"] == "Pega viga-1" and t["afastados"] and t["_aviso"] == ""
    abr = [x for x in t["barras"] if LT.eh_ligacao(m, x)]
    assert len(abr) == 6                                       # 2 longarinas × 3 transversais
    assert len(m.links) == 12 and {lk["prop"] for lk in m.links.values()} == {"GRAMPO_VIGA"}
    viga = PV.barras_da_viga(m, t, t["barras"])
    assert len(viga) == 4                                      # partida nas 3 estações
    nos_viga = {m.barras[g][q] for g in viga for q in ("i", "j")}
    nos_t = {m.barras[g][q] for g in t["barras"] for q in ("i", "j")}
    assert all((lk["i"] in nos_t) and (lk["j"] in nos_viga) for lk in m.links.values())
    reais = [(a, b, p) for a, b, p, _ in T3.tubos(m, t)]
    presos = nos_viga | {m.barras[g][q] for g in abr for q in ("i", "j")} | {lk["i"] for lk in m.links.values()}
    for (a, b, p), fs in zip(reais, barras_por_tubo(m, reais, [g for g in t["barras"] if g not in abr])):
        assert fs and {m.barras[g][q] for g in fs for q in ("i", "j")} & presos, (p, a, b)
    assert {x["feature"] for x in AB.abracadeiras(m)} == {t["nome"]}
    T3.editar(m, t["nome"], pv_n=4, pv_esp=800.0, pv_ligacao="rotulado")
    props = [lk["prop"] for lk in m.links.values()]
    assert props.count("GRAMPO_VIGA_ROT") == 8 and props.count("GRAMPO_VIGA") == 8   # o pedaço de dentro: rígido
    assert len(PV.barras_da_viga(m, t, t["barras"])) == 5
    pedaco = PV.barras_da_viga(m, t, t["barras"])[2]          # clicar num pedaço da viga partida = a viga inteira
    d = PV.dados_da_barra(m, pedaco)
    assert (d["pv_ax"], d["pv_bx"]) == pytest.approx((0.0, 6000.0))
    T3.apagar(m, t["nome"])
    assert not m.links and list(m.barras) == [f] and len(m.juntas) == 2


def test_grampo_sem_viga_e_tubo_removido():
    m, f = _viga()
    t = T3.nova(m, PV.TIPO, [], **{**PV.dados_da_barra(m, f), "pv_n": 1})
    zi = 3000 - 155 + 9.65 + D / 2                             # fileira de dentro (entre as mesas)
    tubo = next(g for g in t["barras"] if not LT.eh_ligacao(m, g) and abs(m.juntas[m.barras[g]["i"]][2] - zi) < 1)
    n0 = len(m.links)
    T3.remover_tubos(m, [tubo])
    assert len(m.links) < n0
    for g in PV.barras_da_viga(m, t, t["barras"]):            # a viga (partida no grampo) sai do modelo
        M.remover_barra(m, g)
    for k in list(m.links):
        M.remover_link(m, k)
    T3.editar(m, t["nome"])
    assert "sem a viga no ponto" in t["_aviso"] and not m.links


def test_salvar_reabrir_e_refazer_sem_duplicar(tmp_path):
    from nucleo.projeto import Projeto
    m, f = _viga()
    t = T3.nova(m, PV.TIPO, [], **{**PV.dados_da_barra(m, f), "pv_lado": "cima", "pv_long_n": 2})
    M.escrever_s2k(m, tmp_path / "p.$2k")
    m2 = Projeto.abrir(tmp_path / "p.$2k").sap
    t2 = S.esboco_do_modelo(m2)["trelicas"][0]
    assert t2["tipo"] == PV.TIPO and t2["pv_lado"] == "cima" and t2["pv_secao"] == W and t2["pv_long_n"] == 2
    assert len(T3.segmentos(m2, t2)) == len(T3.segmentos(m, t)) and len(m2.links) == len(m.links)
    T3.editar(m2, t2["nome"], pv_proj=250.0)
    assert len(m2.links) == len(m.links)


@pytest.mark.parametrize("lig", ["rigido", "rotulado"])
def test_analise_roda_com_a_carga_nos_tubos(tmp_path, lig):
    """Viga biapoiada, pega viga pendurado e carga nas longarinas: a carga chega à viga pelos grampos."""
    from nucleo.projeto import Projeto
    m, f = _viga()
    for n in (m.barras[f]["i"], m.barras[f]["j"]):
        M.definir_apoio(m, n, (True, True, True, True, False, False))
    t = T3.nova(m, PV.TIPO, [], **{**PV.dados_da_barra(m, f), "pv_ligacao": lig})
    M.definir_combinacao(m, "D", [("DEAD", 1.0)])
    r = Projeto(tmp_path / "a.$2k", tmp_path / "t", m).rodar("D", "1a", "interno")
    assert np.isfinite(r.final.desloc).all() and np.abs(r.final.desloc[:, :3]).max() < 10.0
    assert t["barras"]
