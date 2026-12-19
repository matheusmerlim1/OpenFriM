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


def test_legenda_arrastavel_guarda_a_posicao(j):
    """Legenda (escala de cores) arrastável na vista como no SOLIDWORKS: a posição solta fica salva e é reusada."""
    j.novo("viga")
    analisar(j, [next(iter(j.proj.sap.combos))])
    j.mostrar_resultado("Tensão de von Mises")
    j.desenhar()
    j.mover_legenda(0.05, 0.1, 0.1, 0.6)
    barra = j._legenda_info[1]
    assert barra.GetPosition() == pytest.approx((0.05, 0.1)) and barra.GetPosition2() == pytest.approx((0.1, 0.6))
    import vtk                                     # vista fora da tela não tem mouse: interactor próprio no teste
    iren = vtk.vtkRenderWindowInteractor()
    iren.SetRenderWindow(j.vista.ren_win)
    j._legenda_arrastavel(j.vista, barra, iren)
    w = j._w_legenda
    assert w is not None and w.GetEnabled() and w.GetRepositionable() and w.GetResizable()
    # soltar o widget (EndInteractionEvent) grava onde ele ficou
    rep = j._w_legenda.GetScalarBarRepresentation()
    rep.SetPosition(0.3, 0.2)
    rep.SetPosition2(0.12, 0.5)
    j._w_legenda.InvokeEvent("EndInteractionEvent")
    assert j._pos_legenda() == pytest.approx((0.3, 0.2, 0.12, 0.5))
    j._soltar_legenda()
    j.pg.legenda_padrao.emit()
    assert j._pos_legenda() is None
    assert "Máx.:" in j._legenda_info[0]


def test_limite_marcado_na_legenda(j):
    j.novo("viga")
    analisar(j, [next(iter(j.proj.sap.combos))])
    from nucleo.grafico import EstiloResultado
    j.grafico = j.grafico.com_estilo("Tensão normal", EstiloResultado(modo="limite", pct=120))
    j.mostrar_resultado("Tensão normal")
    j.desenhar()
    barra = j._legenda_info[1]
    lut = barra.GetLookupTable()
    textos = [lut.GetAnnotation(k) for k in range(lut.GetNumberOfAnnotatedValues())]
    assert any(t.startswith("fy = ") for t in textos)                     # fy marcado na barra
    assert all("." not in t for t in textos)                              # números com vírgula
    assert barra.GetDrawAnnotations()


def test_painel_cabe_estreito(j):
    """Regressão (09/dez): no painel lateral o texto da direita ficava cortado (campos forçavam largura)."""
    j.novo("viga")
    analisar(j, [next(iter(j.proj.sap.combos))])
    j.abrir_propriedades("Tensão normal")
    assert j.pg.minimumSizeHint().width() <= 260


def test_cor_da_legenda_separada_e_mapa_de_cores(j):
    """Cor dos valores ≠ cor da legenda; mapa de cores da escala escolhido no painel."""
    j.novo("viga")
    analisar(j, [next(iter(j.proj.sap.combos))])
    j.abrir_propriedades("Tensão normal")
    pg = j.pg
    pg._cor("texto", "#ff0000")
    pg._cor("legenda", "#00aa00")
    pg.cb_mapa.setCurrentIndex(pg.cb_mapa.findData("viridis"))
    e = j.grafico.estilo("Tensão normal")
    assert (e.cor_texto, e.cor_legenda, e.mapa) == ("#ff0000", "#00aa00", "viridis")
    j.mostrar_resultado("Tensão normal")
    j.desenhar()
    barra = j._legenda_info[1]
    import pyvista as pv
    assert barra.GetTitleTextProperty().GetColor() == pytest.approx(pv.Color("#00aa00").float_rgb, abs=0.01)
    lut = barra.GetLookupTable()
    assert lut.GetTableValue(0)[:3] == pytest.approx(pv.LookupTable("viridis").GetTableValue(0)[:3], abs=0.02)
    pg.aplicar_a_todos()
    assert j.grafico.estilo("Deformada").mapa == "viridis" and j.grafico.estilo("Deformada").cor_legenda == "#00aa00"


def test_fator_0_a_1_como_o_sap(j):
    """Pedido (09/dez): mostrar como o SAP, fator 0 a 1 = valor ÷ limite de cada barra (fy, esforço de escoamento,
    flecha admissível); legenda com as marcas 0; 0,5; 0,7; 0,9; 1,0 e acima de 1 em cor própria."""
    from nucleo.grafico import fatores, limites_por_elemento
    j.novo("viga")
    analisar(j, [next(iter(j.proj.sap.combos))])
    m = j.proj.sap
    f = next(iter(m.barras))
    fy = m.materiais[m.secoes[m.barras[f]["secao"]]["Material"]]["Fy"]
    o = OpcoesGrafico()
    lim = limites_por_elemento(m, "Tensão normal", [f, f], o)
    assert lim == pytest.approx([fy, fy])
    assert fatores([-fy / 2, 2 * fy], lim) == pytest.approx([0.5, 2.0])
    assert fatores([1.0], [np.nan]) == pytest.approx([0.0])                    # sem limite: 0
    j.grafico = j.grafico.com_estilo("Tensão normal", EstiloResultado(modo="fator"))
    assert j.grafico.faixa_resultado("Tensão normal", [5.0, 900.0], None) == (0.0, 1.0)
    j.mostrar_resultado("Tensão normal")
    j.desenhar()
    cab = j.vista.renderer.actors["cabecalho"].GetInput().replace("\n", " ")
    barra = j._legenda_info[1]
    lut = barra.GetLookupTable()
    textos = {lut.GetAnnotation(k) for k in range(lut.GetNumberOfAnnotatedValues())}
    assert {"0", "0,50", "0,70", "0,90", "1,00"} <= textos
    assert "fator = valor ÷ limite" in cab
    assert barra.GetDrawAboveRangeSwatch()
    assert lut.GetRange() == pytest.approx((0.0, 1.0))
    # o painel de propriedades oferece o modo
    j.abrir_propriedades("Tensão normal")
    assert j.pg._modo() == "fator"


def test_imagem_com_titulo_e_legenda_editados(j, tmp_path, monkeypatch):
    """Pedido (09/dez): ao gerar a imagem da tensão, editar o título e o da legenda e escolher se a deformação entra."""
    from interface.titulo_figura import DialogoTituloFigura
    j.novo("viga")
    analisar(j, [next(iter(j.proj.sap.combos))])
    j.mostrar_resultado("Tensão de von Mises")
    j.desenhar()
    tit, dfm, leg = j.titulos_figura()
    assert dfm.startswith("deformada (escala") and dfm not in tit and "\n" not in leg and "MPa" in leg
    d = DialogoTituloFigura(j, tit, dfm, leg)
    d.ed_titulo.setText("Viga — tensões")
    d.ed_legenda.setText("σ von Mises | (MPa)")
    assert d.titulos() == ("Viga — tensões", "σ von Mises\n(MPa)")
    d.ck_def.setChecked(True)
    assert d.titulo() == f"Viga — tensões — {dfm}"
    cabs = []
    orig = j._cabecalho
    monkeypatch.setattr(j, "_cabecalho", lambda pl, cab: (cabs.append((pl is j.vista, cab)), orig(pl, cab)))
    arq = j.salvar_figura(str(tmp_path / "f.png"), titulos=d.titulos(), tamanho=(400, 300))
    assert (False, f"Viga — tensões — {dfm}") in cabs
    assert j._legenda_info[1].GetTitle() == "σ von Mises\n(MPa)"
    assert open(arq, "rb").read(4) == b"\x89PNG"
    # a tela não muda: o título editado vale só para a imagem
    j.desenhar()
    assert cabs[-1][0] and cabs[-1][1] != f"Viga — tensões — {dfm}" and j._titulo_fig is None
    # resultado sem deformada: a opção fica desligada
    d2 = DialogoTituloFigura(j, "x", "", "y")
    assert not d2.ck_def.isEnabled() and d2.titulo() == "x"


def test_botao_estrutura_e_resultados_em_linhas_ou_perfis(j):
    """Pedido (09/dez): botão para trocar entre linhas e perfis — um para a estrutura, outro para os resultados."""
    j.novo("viga")
    b2 = j.cm.paginas["2 Perfil"].botoes
    b5 = j.cm.paginas["6 Resultados"].botoes
    assert "Resultados: perfis" in b5 and "Estrutura: perfis" not in b2      # 16/dez: estrutura na barra de cima
    assert j.ac_perfis in j.tb_principal.actions()
    j.mostrar_resultado("Modelo (seções)")
    j.ck_perfis.setChecked(True)
    j.desenhar()
    assert any("perfil" in k for k in j.vista.renderer.actors)          # sólidos dos perfis
    j.ac_perfis.trigger()                                                # estrutura → linhas
    assert not j.ck_perfis.isChecked() and j.ac_perfis.text() == "Estrutura: linhas"
    assert j.cfg.value("vista/perfis") == "0"
    j.desenhar()
    assert not any("perfil" in k for k in j.vista.renderer.actors)
    # resultados: independente da estrutura
    analisar(j, [next(iter(j.proj.sap.combos))])
    j.mostrar_resultado("Tensão de von Mises")
    chamadas = []
    orig = j.solidos_deformados
    j.solidos_deformados = lambda *a: (chamadas.append(1), orig(*a))[1]
    j.ac_diagrama.setChecked(False)                                       # diagrama desligado: cores nos perfis
    j.ck_perfis_res.setChecked(True)
    j.desenhar()
    assert chamadas                                                       # cores nos sólidos dos perfis
    assert j._perfis_visiveis() and not j.ck_perfis.isChecked()
    j.ac_perfis_res.trigger()
    assert not j.ck_perfis_res.isChecked() and j.ac_perfis_res.text() == "Resultados: linhas"
    assert not j._perfis_visiveis()
    chamadas.clear()
    j.desenhar()
    assert not chamadas                                                   # só nas linhas
    assert j.ac_perfis.text() == "Resultados: linhas"                     # 19/dez: o de cima mostra o que está na tela
    j.ac_perfis.trigger()                                                 # e, com resultado, muda o resultado
    assert j.ck_perfis_res.isChecked() and not j.ck_perfis.isChecked() and j.ac_perfis.text() == "Resultados: perfis"
    j.mostrar_resultado("Modelo (seções)")
    j.ac_perfis.trigger()
    assert j.ck_perfis.isChecked() and j.ac_perfis.text() == "Estrutura: perfis"
