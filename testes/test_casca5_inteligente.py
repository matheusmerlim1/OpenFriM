"""Casca-5 (2): análise INTELIGENTE (nucleo/casca_inteligente) — modelo misto: barras no vão, casca nas ligações e
nos trechos mais tensionados; tudo casca, tudo barra e partes escolhidas.

Pórtico em U com mãos-francesas (testes/portico_u_casca5), padrão DEAD, solver interno, 1ª ordem. Medido (29/dez):
longe das ligações os esforços batem com Barras (M3 nas pontas e no meio ≤ 2 %, razões ≤ 1 %); nas ligações ficam
entre Barras e Cascas (M3 da viga no meio do vão: barras 16,70, inteligente 16,95, cascas 17,04 kN·m)."""
import numpy as np
import pytest

from nucleo import casca_config as CC
from nucleo import casca_inteligente as CI
from testes.portico_u_casca5 import portico_u
from testes.test_casca_esforcos_norma import _proj


def _rodar(m, tmp, nome):
    from nucleo.saida_sap import esforcos_colunas
    pj = _proj(m, tmp, nome)
    rod = pj.rodar("DEAD", "1a", "interno")
    est, c = esforcos_colunas(pj.sap, pj.mapa("DEAD"), rod.final)
    fr, x = np.asarray(est["frame"]), np.asarray(est["x"], float)
    M3 = np.asarray(c["M3"], float)
    pontas = {f: (M3[fr == f][0], np.interp(x[fr == f].max() / 2, x[fr == f], M3[fr == f]), M3[fr == f][-1])
              for f in pj.sap.barras}
    v = pj.verificar_aisc("1a", motor="interno", combos=["DEAD"])
    return pj, rod, pontas, {f: v[f]["razao"] for f in v}


def _modo(tmp, modelo, nome, real=None, **cfg):
    from nucleo import casca_ligacoes as CL
    m, n, fs = portico_u()
    CC.definir_modelo(m, modelo)
    if real is not None:
        CL.definir(m, real=real)
    if cfg:
        CI.definir(m, **cfg)
    return (m, n, fs), _rodar(m, tmp, nome)


def test_automatico_ligacoes_em_casca_e_vao_igual_a_barras(tmp_path):
    (m, n, fs), (_, _, pb, rb) = _modo(tmp_path, "barras", "b")
    (_, _, _), (_, _, _, rc) = _modo(tmp_path, "cascas", "c", real=True)
    (_, _, _), (pj, rod, pi, ri) = _modo(tmp_path, "inteligente", "i")
    assert CI.ligacoes(m) == set(n.values())                      # 4 cantos/mãos-francesas + 2 bases engastadas
    mc = pj.__dict__["_sap_casca"]
    assert mc.casca_partes and all(any(t == "barra" for *_, t, _ in v) for v in mc.casca_partes.values())
    assert any("Inteligente: 8 ligação" in a for a in rod.avisos)
    for f in m.barras:
        L = np.linalg.norm(m.juntas[m.barras[f]["j"]] - m.juntas[m.barras[f]["i"]])
        escala = max(abs(x) for x in pb[f]) + 1e-9
        if L >= 3000:                                             # longe das ligações: como em barras
            assert np.allclose(pi[f], pb[f], atol=0.02 * escala), (f, pi[f], pb[f])
            assert ri[f] == pytest.approx(rb[f], rel=0.015, abs=1e-3)
        else:                                                     # barra curta, toda na ligação: como em cascas
            assert ri[f] == pytest.approx(rc[f], rel=0.03, abs=1e-3)


def test_automatico_pega_o_trecho_mais_tensionado(tmp_path):
    (m, n, fs), (pj, rod, _, _) = _modo(tmp_path, "inteligente", "i", limite=0.5)
    av = next(a for a in rod.avisos if a.startswith("Inteligente:"))
    assert "razão de tensão" in av and "barra" in av.split(":", 2)[2]
    x = np.linspace(0, 4400, 23)                                  # razão com pico no meio do vão: trecho no meio
    tr, porque = CI.trechos_tensao(m, {fs[5]: (x, 0.9 - np.abs(x - 2200) / 4400)}, 0.8)
    c = CI.comprimento(m, fs[5])
    assert tr == {fs[5]: [(2200 - c, 2200 + c)]} and "x = 2200" in porque[0]
    mc = CI.converter_misto(m, tr)
    assert [t for *_, t, _ in mc.casca_partes[fs[5]]] == ["barra", "casca", "barra"]


def test_tudo_casca_igual_ao_modo_cascas(tmp_path):
    _, (_, _, pc, rc) = _modo(tmp_path, "cascas", "c", real=True)     # a mesma geometria de ligação
    _, (_, _, pt, rt) = _modo(tmp_path, "inteligente", "t", modo="casca")
    for f in rc:
        assert rt[f] == rc[f]
        assert np.array_equal(pt[f], pc[f])


def test_tudo_barra_igual_ao_modo_barras(tmp_path):
    _, (_, _, pb, rb) = _modo(tmp_path, "barras", "b")
    (m, _, _), (pj, _, pt, rt) = _modo(tmp_path, "inteligente", "t", modo="barra")
    assert not CC.em_cascas(m) and CI.so_barras(m)
    assert rt == rb
    for f in rb:
        assert np.array_equal(pt[f], pb[f])


def test_manual_casca_e_inverso(tmp_path):
    _, _, fs = portico_u()
    (m, n, fs), (pj, _, pm, _) = _modo(tmp_path, "inteligente", "m", modo="manual",
                                       partes={"barras": {str(fs[5]): [[0, 600]]}})
    mc = pj.__dict__["_sap_casca"]
    assert list(mc.casca_partes) == [fs[5]]
    assert [(round(a), round(b), t) for _, a, b, t, _ in mc.casca_partes[fs[5]]] == [(0, 600, "casca"),
                                                                                     (600, 4400, "barra")]
    (m2, _, fs2), (pj2, _, _, _) = _modo(tmp_path, "inteligente", "v", modo="manual",
                                         partes={"barras": {str(fs[5]): [[0, None]]}, "inverso": True})
    mc2 = pj2.__dict__["_sap_casca"]
    assert fs2[5] in mc2.barras and fs2[5] not in mc2.casca_mapa      # a escolhida ficou barra
    assert len(mc2.casca_mapa) == len(m2.barras) - 1                   # o resto virou casca


def test_manual_por_junta():
    m, n, fs = portico_u()
    tr = CI.plano_manual(m, {"juntas": [n[2]]})
    assert set(tr) == {fs[4], fs[2]}                                   # as duas barras que chegam no canto
    c4, c2 = CI.comprimento(m, fs[4], n[2]), CI.comprimento(m, fs[2], n[2])
    assert tr[fs[4]] == [(800 - c4, 800)] and tr[fs[2]] == [(0, c2)]


def test_configuracao():
    m, _, _ = portico_u()
    assert CI.config(m)["modo"] == "auto" and CI.config(m)["limite"] == 0.8
    CI.definir(m, modo="manual", limite=0.6, trecho=300, iteracoes=2)
    c = CI.config(m)
    assert (c["modo"], c["limite"], c["trecho"], c["iter"]) == ("manual", 0.6, 300.0, 2)
    CI.definir(m, modo="auto", trecho=0)
    assert CI.K_MODO not in m.verificacao and CI.K_TRECHO not in m.verificacao
    for kw in ({"modo": "x"}, {"limite": 0}, {"trecho": -1}):
        with pytest.raises(ValueError):
            CI.definir(m, **kw)


def test_comprimento_da_ligacao():
    m, n, fs = portico_u()
    assert CI.comprimento(m, fs[5]) == pytest.approx(max(1.5 * 157, 150))
    CI.definir(m, trecho=2000)
    assert CI.comprimento(m, fs[4]) == pytest.approx(0.45 * 800)       # nunca passa de 45 % da barra
    CI.definir(m, trecho=0, trecho_junta={str(n[6]): 400})
    assert CI.comprimento(m, fs[5], n[6]) == 400


def test_orcamento_da_malha_so_conta_as_barras_em_casca():
    """O tamanho automático da malha no Inteligente olha só as barras que viram casca (as que ficam barra não pesam)."""
    from nucleo import casca_malha_auto as CMA
    m, _, fs = portico_u()
    assert len(CMA._barras(m, so={fs[2]})) == 1
    assert len(CMA._barras(m)) == len(m.barras)
    assert CMA.ajuste(m, 1e9, so={fs[2]})["cascas"] < CMA.ajuste(m, 1e9)["cascas"]


def test_modelo_inteligente_grava_e_volta(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m, _, fs = portico_u()
    CC.definir_modelo(m, "inteligente")
    CI.definir(m, modo="manual", partes={"barras": {str(fs[5]): [[0, 600]]}})
    m2 = ler_sap(escrever_s2k(m, tmp_path / "i.$2k"))
    assert CC.modelo(m2) == "inteligente" and CI.config(m2)["partes"]["barras"] == {str(fs[5]): [[0, 600]]}
