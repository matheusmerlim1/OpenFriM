"""Linhas ocultas nas vistas ortogonais (nucleo/detalhe/ocultas): a viga atrás do pilar sai partida (removidas) ou
com o trecho tracejado (tracejadas); barras que se encontram num nó não se escondem; isométrica e "visiveis" ficam
como antes; união dos trechos, tracejado em lote e cache."""
import numpy as np
import pytest

from nucleo import modelador as MD
from nucleo.detalhe import estado as E, folha as FO, ocultas as OC, projecao as P
from nucleo.edicao.secoes import secao_parametrica
from testes.detalhe_modelos import portico


def _modelo(y_viga=1000.0):
    """Pilar T100 em y = 0 (na frente, vista frontal olha de −Y) e viga T60 em y = 1000, atrás, cruzando o pilar."""
    m = MD.novo_modelo()
    m.secoes["T100"] = secao_parametrica("T100", "Pipe", "A36", 100.0, tw=5.0)
    m.secoes["T60"] = secao_parametrica("T60", "Pipe", "A36", 60.0, tw=3.0)
    a, b = MD.adicionar_no(m, 0.0, 0.0, 0.0), MD.adicionar_no(m, 0.0, 0.0, 3000.0)
    pil = MD.adicionar_barra(m, a, b, "T100")
    c, d = MD.adicionar_no(m, -1000.0, y_viga, 1500.0), MD.adicionar_no(m, 1000.0, y_viga, 1500.0)
    vig = MD.adicionar_barra(m, c, d, "T60")
    return m, pil, vig


def _frontal(m, md):
    g = P.geo3d(m)
    return OC.aplicar(P.projetar(g, "frontal"), g, md), g


def test_viga_atras_do_pilar_partida_ou_tracejada():
    m, pil, vig = _modelo()
    geo, _g = _frontal(m, "removidas")
    k = geo.barras.index(vig)
    cont = geo.contorno[geo.dono == k]
    xs = cont[:, :, 0]
    bordas = cont[np.abs(cont[:, 0, 1] - cont[:, 1, 1]) < 1e-6]      # as 2 bordas horizontais da viga
    assert len(bordas) == 4                                           # cada borda em 2 pedaços
    assert not ((np.minimum(*xs.T) < -50.0 - 1e-3) & (np.maximum(*xs.T) > 50.0 + 1e-3)).any()   # nada atravessa
    assert len(geo.ocultas) == 0 and len(geo.eixos_vis) == 3          # eixo da viga partido + o do pilar
    tr, _g = _frontal(m, "tracejadas")
    assert len(tr.ocultas) == 2 and np.allclose(np.sort(np.abs(tr.ocultas[:, :, 0]).ravel()), 50.0, atol=1e-3)
    vis, _g = _frontal(m, "visiveis")
    assert vis.eixos_vis is None and len(vis.contorno) == len(P.projetar(P.geo3d(m), "frontal").contorno)


def test_na_frente_e_no_mesmo_no_nao_escondem():
    m, pil, vig = _modelo(-1000.0)                                    # a viga na frente do pilar
    geo, _g = _frontal(m, "removidas")
    kv = geo.barras.index(vig)
    assert (geo.dono == kv).sum() == 4                                # inteira
    kp = geo.barras.index(pil)
    assert (geo.dono == kp).sum() == 6                                # o pilar é que fica atrás: bordas partidas
    m2 = portico()                                                    # pórtico plano na frente: viga e pilar no nó
    g = P.geo3d(m2)
    sup = OC.aplicar(P.projetar(g, "lateral"), g, "removidas")
    assert len(sup.contorno) > 0
    iso = P.projetar(g, "iso")
    assert OC.aplicar(iso, g, "removidas") is iso


def test_partir_une_trechos_e_tracejar():
    S = np.array([[[0.0, 0.0], [10.0, 0.0]], [[0.0, 1.0], [10.0, 1.0]]])
    (V, VK), (O, OK) = OC.partir(S, np.array([0, 0, 0]), np.array([0.2, 0.3, 0.7]), np.array([0.4, 0.5, 0.8]))
    assert sorted(map(tuple, O[:, :, 0].round(6))) == [(2.0, 5.0), (7.0, 8.0)] and set(OK) == {0}
    vis0 = sorted(map(tuple, V[VK == 0][:, :, 0].round(6)))
    assert vis0 == [(0.0, 2.0), (5.0, 7.0), (8.0, 10.0)] and (VK == 1).sum() == 1
    t = OC.tracejar(np.array([[[0.0, 0.0], [9.0, 0.0]]]))
    assert len(t) == 3 and np.hypot(*(t[:, 1] - t[:, 0]).T).sum() == pytest.approx(6.0)


def test_gerar_padrao_removidas_com_cache():
    m, pil, vig = _modelo()
    cache = {}
    d = FO.gerar(m, E.novo(), pref={}, cache=cache)
    v = next(v for fo in d.folhas for v in fo.vistas if v.nome == "frontal")
    assert OC.modo(E.novo()) == "removidas" and v.geo.eixos_vis is not None
    d2 = FO.gerar(m, E.novo(), pref={}, cache=cache)
    v2 = next(v for fo in d2.folhas for v in fo.vistas if v.nome == "frontal")
    assert v2.geo is v.geo                                            # do cache
    est = E.novo()
    est["opcoes"]["ocultas"] = "visiveis"
    d3 = FO.gerar(m, est, pref={}, cache=cache)
    assert all(v.geo.eixos_vis is None for fo in d3.folhas for v in fo.vistas)
