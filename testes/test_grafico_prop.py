"""Propriedades do gráfico (09/dez): clique num resultado abre o painel (como o SOLIDWORKS Simulation) com forma
deformada (sem deformação, 1×, 2×…), escala de cores pelo limite (% de fy, da flecha admissível, do esforço de
escoamento, da razão 1,0), texto (fonte, tamanho, cor) e "Aplicar a todos"."""
import numpy as np
import pytest

from testes.test_simulacoes import analisar, app, j  # noqa: F401
from nucleo.grafico import (EstiloResultado, OpcoesGrafico, capacidade_secao, flecha_admissivel,
                            limite_resultado)


def test_faixa_pelo_limite_e_definida():
    o = OpcoesGrafico().com_estilo("Tensão de von Mises", EstiloResultado(modo="limite", pct=80))
    assert o.faixa_resultado("Tensão de von Mises", [10, 150], 250.0) == (0.0, pytest.approx(200.0))
    assert o.faixa_resultado("Tensão de von Mises", [-10, 150], 250.0) == (pytest.approx(-200.0), pytest.approx(200.0))
    assert o.faixa_resultado("Tensão de von Mises", [10, 150], None) == (10.0, 150.0)     # sem limite: automática
    o = o.com_estilo("Esforço M3", EstiloResultado(modo="definida", vmin=-5, vmax=5))
    assert o.faixa_resultado("Esforço M3", [1, 2], 100) == (-5.0, 5.0)
    assert o.faixa_resultado("Deformada", [1, 3], 10) == (1.0, 3.0)                     # padrão = automática
    with pytest.raises(ValueError):
        EstiloResultado(modo="definida", vmin=2, vmax=1).validar()
    with pytest.raises(ValueError):
        EstiloResultado(fonte="Comic").validar()


def test_aplicar_a_todos_copia_modo_pct_e_texto_nao_a_faixa():
    vistas = ["Deformada", "Esforço M3", "Tensão normal"]
    o = OpcoesGrafico().com_estilo("Esforço M3", EstiloResultado(modo="definida", vmin=-3, vmax=3))
    o = o.com_estilo("Tensão normal", EstiloResultado(modo="limite", pct=80, fonte="Times", tam_fonte=14,
                                                      cor_texto="#ff0000", n_cores=8))
    o = o.aplicar_a_todos("Tensão normal", vistas)
    for v in vistas:
        e = o.estilo(v)
        assert (e.modo, e.pct, e.fonte, e.tam_fonte, e.cor_texto, e.n_cores) == ("limite", 80, "Times", 14, "#ff0000", 8)
    assert (o.estilo("Esforço M3").vmin, o.estilo("Esforço M3").vmax) == (-3, 3)        # faixa própria fica
    # faixa definida não se espalha (unidades diferentes)
    o2 = o.com_estilo("Esforço M3", EstiloResultado(modo="definida", vmin=-3, vmax=3)).aplicar_a_todos("Esforço M3", vistas)
    assert o2.estilo("Deformada").modo == "limite"
    # gravação e leitura
    o3 = OpcoesGrafico.de_texto(o.para_texto())
    assert o3.estilo("Deformada") == o.estilo("Deformada")


def test_limites_fy_flecha_e_esforco(j):
    j.novo("viga")
    m = j.proj.sap
    f = next(iter(m.barras))
    s = m.secoes[m.barras[f]["secao"]]
    fy = m.materiais[s["Material"]]["Fy"]
    o = OpcoesGrafico()
    lim, txt = limite_resultado(m, "Tensão de von Mises", [1.0], [f], o)
    assert lim == pytest.approx(fy) and "fy" in txt
    lim, _ = limite_resultado(m, "Esforço M3", [1.0], [f], o)
    assert lim == pytest.approx(fy * float(s.get("Z33") or 0) / 1e6) and lim > 0           # kN·m
    lim, _ = limite_resultado(m, "Esforço P", [1.0], [f], o)
    assert lim == pytest.approx(capacidade_secao(s, fy, "P") / 1e3)
    L = max(float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]])) for b in m.barras.values())
    assert flecha_admissivel(m, 250)[0] == pytest.approx(L / 250)
    lim, txt = limite_resultado(m, "Deformada", [1.0], [f], o)
    assert lim == pytest.approx(L / 250) and "L/250" in txt
    assert limite_resultado(m, "Razão (norma)", [0.5], [f], o)[0] == 1.0


def test_clique_no_resultado_abre_propriedades_e_ajusta(j):
    j.novo("portico")
    analisar(j, [next(iter(j.proj.sap.combos))])
    j._arvore_escolheu(("resultado", "Tensão de von Mises"))
    pg = j.pg
    assert j.pilha.currentIndex() == j._i_pg and pg.vista == "Tensão de von Mises"
    assert j.cb_vista.currentText() == "Tensão de von Mises"
    pg.rb["limite"].setChecked(True)
    pg.sp_pct.setValue(80)
    est = j.grafico.estilo("Tensão de von Mises")                       # prévia já aplicada
    assert est.modo == "limite" and est.pct == 80
    assert "80" in pg.lb_limite.text() and "fy" in pg.lb_limite.text()
    cab = j._desenhar(j.vista, "Tensão de von Mises", j.cb_combo.currentText(), j.rodada(), -1)
    assert "80 % do limite" in cab
    pg.cb_fonte.setCurrentText("Courier")
    pg.sp_tam.setValue(16)
    pg.aplicar_a_todos()
    assert all(j.grafico.estilo(v).modo == "limite" and j.grafico.estilo(v).fonte == "Courier"
               for v in j.vistas_resultado())
    pg.bt_ok.click()
    assert j.pilha.currentIndex() == 0
    assert OpcoesGrafico.de_texto(j.cfg.value("grafico/opcoes")).estilo("Deformada").fonte == "Courier"


def test_cancelar_desfaz(j):
    j.novo("viga")
    analisar(j, [next(iter(j.proj.sap.combos))])
    antes = j.grafico
    j.abrir_propriedades("Deformada")
    j.pg.rb["limite"].setChecked(True)
    assert j.grafico.estilo("Deformada").modo == "limite"
    j.pg.bt_x.click()
    assert j.grafico == antes and j.pilha.currentIndex() == 0


def test_sem_deformacao_e_escala_real(j):
    """SOLIDWORKS: forma deformada sem deformação / escala real / 2× …; cores do resultado continuam."""
    j.novo("viga")
    analisar(j, [next(iter(j.proj.sap.combos))])
    j.abrir_propriedades("Deformada")
    pg = j.pg
    pg.cb_def.setCurrentIndex(pg.cb_def.findData(0.0))
    assert j.grafico.escala == 0 and not j.grafico.escala_auto and j.sp_escala.value() == 0
    cab = j._desenhar(j.vista, "Deformada", j.cb_combo.currentText(), j.rodada(), -1)
    assert "sem deformação" in cab
    cab = j._desenhar(j.vista, "Tensão normal", j.cb_combo.currentText(), j.rodada(), -1)
    assert "σ" in cab or "Tensão" in cab or "tensão" in cab.lower()
    pg.cb_def.setCurrentIndex(pg.cb_def.findData(2.0))
    assert j.grafico.escala == 2.0
    cab = j._desenhar(j.vista, "Deformada", j.cb_combo.currentText(), j.rodada(), -1)
    assert "escala 2×" in cab
    pg.cb_def.setCurrentIndex(pg.cb_def.findData("def"))
    pg.sp_def.setValue(7.5)
    assert j.grafico.escala == 7.5
    pg.cb_def.setCurrentIndex(pg.cb_def.findData("auto"))
    assert j.grafico.escala_auto
