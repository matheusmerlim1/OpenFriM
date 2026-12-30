"""Comprimento de corte da lista de detalhamento (nucleo/detalhe/comprimento_corte): a barra é aparada na face da
peça em que ela chega (tubo no tubo pela fibra mais longa, perfil I pela face plana), emenda colinear e diagonais que
só se encontram não aparam; a opção "eixo" volta ao comprimento entre nós e a Lista de material não muda."""
import math

import numpy as np
import pytest

from nucleo import lista_material as LM, modelador as MD
from nucleo.detalhe import comprimento_corte as CC, estado as E, folha as FO, tabela as TB
from nucleo.detalhe.lista import NOTA, NOTA_EIXO, lista_corte
from nucleo.edicao.secoes import secao_parametrica
from testes.detalhe_modelos import portico


def _modelo(sec_col, sec_vig, dir_vig=(1.0, 0.0, 0.0)):
    """Pilar contínuo (2 barras) de sec_col e uma viga de 1000 mm de sec_vig que termina no meio dele."""
    m = MD.novo_modelo()
    m.secoes["T100"] = secao_parametrica("T100", "Pipe", "A36", 100.0, tw=5.0)
    m.secoes["T50"] = secao_parametrica("T50", "Pipe", "A36", 50.0, tw=3.0)
    m.secoes["I200"] = secao_parametrica("I200", "I", "A36", 200, 100, 8, 5)
    a, b, c = (MD.adicionar_no(m, 0.0, 0.0, z) for z in (0.0, 1500.0, 3000.0))
    MD.adicionar_barra(m, a, b, sec_col)
    MD.adicionar_barra(m, b, c, sec_col)
    d = MD.adicionar_no(m, *(1000.0 * np.array(dir_vig) + [0.0, 0.0, 1500.0]))
    vig = MD.adicionar_barra(m, b, d, sec_vig)
    return m, vig


def _recuo_da(m, f):
    pcs = LM.pecas(m, "continuo")
    k = next(i for i, g in enumerate(pcs) if f in g)
    return CC.recuos(m, pcs)[k]


def test_tubo_no_tubo_pela_fibra_mais_longa():
    m, vig = _modelo("T100", "T50")
    r = _recuo_da(m, vig)
    assert 40.0 < r <= math.sqrt(50.0 ** 2 - 25.0 ** 2) + 0.01         # cilindro: √(R² − r²); polígono: um pouco menos


def test_perfil_i_pela_face_plana():
    m, vig = _modelo("I200", "T50")                                    # pilar vertical: eixo 2 = X (alma ao longo de X)
    assert _recuo_da(m, vig) == pytest.approx(100.0, abs=0.01)         # metade da altura
    m, vig = _modelo("I200", "T50", (0.0, 1.0, 0.0))
    assert _recuo_da(m, vig) == pytest.approx(50.0, abs=0.01)          # metade da mesa


def test_emenda_colinear_e_pontas_que_so_se_encontram_nao_aparam():
    m = MD.novo_modelo()
    m.secoes["T50"] = secao_parametrica("T50", "Pipe", "A36", 50.0, tw=3.0)
    m.secoes["T60"] = secao_parametrica("T60", "Pipe", "A36", 60.0, tw=3.0)
    a, b, c, e = (MD.adicionar_no(m, x, 0.0, 0.0) for x in (0.0, 1000.0, 2000.0, 3000.0))
    banzo = [MD.adicionar_barra(m, a, b, "T60"), MD.adicionar_barra(m, b, c, "T60")]
    emenda = MD.adicionar_barra(m, c, e, "T50")                         # emenda de topo
    d = MD.adicionar_no(m, 1500.0, 0.0, 800.0)
    dg = [MD.adicionar_barra(m, b, d, "T50"), MD.adicionar_barra(m, d, c, "T50")]   # V invertido: só se encontram em d
    pcs = LM.pecas(m, "continuo")
    rs = {g[0]: r for g, r in zip(pcs, CC.recuos(m, pcs))}
    assert rs[banzo[0]] == 0.0 and rs[emenda] == 0.0
    assert rs[dg[0]] == pytest.approx(rs[dg[1]]) and rs[dg[0]] > 0.0   # só no banzo (em b e em c), não em d
    so_banzo = CC.recuos(m, [[f] for f in dg])                          # sem o banzo: nada apara as diagonais
    assert so_banzo == [0.0, 0.0]
    r3 = CC.recuo(np.array([[0.0, 0.0], [0.0, 30.0]]), np.array([1.0, 0.0]),
                  np.array([[1.0, 0.0], [0.0, 1.0], [-1.0, 0.0], [0.0, -1.0]]), np.full(4, 10.0))
    assert r3 == pytest.approx(10.0)                                    # fibra ao lado: plano da face prolongado


def test_lista_corte_e_eixo():
    m = portico()
    eixo, corte = lista_corte(m, eixo=True), lista_corte(m)
    Ls = sorted(round(it.comprimento) for it in corte.itens)
    assert 2900 in Ls and 6800 in Ls and 3000 in Ls                     # pilar do meio sob a viga; vigas nos cantos
    assert corte.massa_total < eixo.massa_total
    for it in corte.itens:                                              # massa na proporção do comprimento
        b = next(e for e in eixo.itens if set(it.barras) & set(e.barras))
        assert it.massa == pytest.approx(b.massa * it.comprimento / b.comprimento)
    lm = LM.lista(m, juntar="continuo")                                 # a Lista de material das outras abas não muda
    assert sorted(round(it["L"]) for it in lm["itens"] if it["tipo"] == "perfil") == \
        sorted(round(it.comprimento) for it in eixo.itens)


def test_rodape_da_lista_conforme_a_opcao():
    m = portico()
    d = FO.gerar(m, E.novo(), pref={})
    assert TB.rodape(d.linhas).endswith(NOTA)
    est = E.novo()
    est["opcoes"]["eixo"] = True
    d2 = FO.gerar(m, est, pref={})
    assert TB.rodape(d2.linhas).endswith(NOTA_EIXO) and d2.lista.massa_total > d.lista.massa_total


def test_eixos_em_lote_iguais_aos_do_perfil_3d():
    from nucleo.perfil_3d import eixos_barra
    m = portico()
    m.barras[1]["ang"] = 30.0
    ex = CC.eixos(m, m.barras)
    for f, b in m.barras.items():
        ref = eixos_barra(m.juntas[b["i"]], m.juntas[b["j"]], float(b.get("ang", 0.0) or 0.0))
        assert all(np.allclose(a, c) for a, c in zip(ref, ex[f]))
