"""Chumbador na interface (19/dez): opção "Chumbador (base em concreto)" no painel de fixação, janela dos dados
(vale para todos os nós selecionados, textos sem corte), árvore, e depois da análise o log, a tabela Chumbadores
(Ctrl+T) e o rótulo colorido no apoio da vista 3D."""
import os
from pathlib import Path

import pytest

from nucleo import chumbadores as CH
from nucleo import modelador as M

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def j(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.projeto import Projeto
    m = M.novo_modelo()
    m.secoes["W"] = dict(M.secao_catalogo("W310X38.7", "A36"), SectionName="W")
    pes = [M.adicionar_no(m, x, 0, 0) for x in (0, 4000)]
    topo = [M.adicionar_no(m, x, 0, 3000) for x in (0, 4000)]
    for a, b in zip(pes, topo):
        M.adicionar_barra(m, a, b, "W")
    M.adicionar_barra(m, topo[0], topo[1], "W")
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["DEAD"].tipo = "Dead"
    M.carga_nodal(m, "DEAD", topo[0], (15e3, 0, 10e3, 0, 0, 0))
    M.definir_combinacao(m, "C1", [("DEAD", 1.0)])
    m.arquivo = str(tmp_path / "portico.$2k")
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto(Path(m.arquivo), tmp_path / "trab", m))
    j.logs = []
    j.log = lambda t: j.logs.append(t)
    j.pes = pes
    yield j
    j.modificado = False
    j.close()


def _sem_corte(w):
    """Rótulos e caixas de seleção da janela cabem no texto (sem corte)."""
    from PySide6.QtGui import QFontMetrics
    from PySide6.QtWidgets import QCheckBox, QLabel
    w.adjustSize()
    for lb in w.findChildren(QLabel):
        if lb.isVisibleTo(w) and lb.text() and not lb.wordWrap():
            assert lb.width() >= QFontMetrics(lb.font()).horizontalAdvance(lb.text()) - 1, lb.text()
    for ck in w.findChildren(QCheckBox):
        assert ck.width() >= QFontMetrics(ck.font()).horizontalAdvance(ck.text()) + 16, ck.text()


def test_chumbador_no_painel_de_fixacao_e_resultado(j):
    m = j.proj.sap
    j.abrir_carga_clique("apoio")
    j.cc_definir_selecao(j.pes)
    j.pcc.definir("apoio", "Engaste")
    assert getattr(j, "w_cc_chumb", None) is None or not j.w_cc_chumb.isVisibleTo(j.pcc)
    j.pcc.definir("chumbador", "sim")
    assert j.w_cc_chumb.isVisibleTo(j.pcc) and "4 × M16" in j.lb_cc_chumb.text()
    dlg = j.cc_chumb_editar(executar=False)
    _sem_corte(dlg)
    assert dlg.sp_np.isEnabled()                                        # pós-instalado (padrão): Np ligado
    dlg.cb_tipo.setCurrentIndex(dlg.cb_tipo.findData("pre"))
    assert not dlg.sp_np.isEnabled()
    dlg.cb_d.setCurrentIndex(dlg.cb_d.findData("M20"))
    dlg.sp_hef.setValue(250.0)
    dlg.sp_sx.setValue(300.0)
    dlg.sp_sy.setValue(300.0)
    dlg.sp_borda.setValue(60.0)
    assert "borda 60 mm" in dlg.lb_aviso.text()                         # mínimo da N-0134 avisado na hora
    dlg.sp_borda.setValue(0.0)
    assert dlg.lb_aviso.text() == "" and dlg.valores()["borda"] is None
    j.cc_chumb_definir(dlg.valores())
    assert "4 × M20" in j.lb_cc_chumb.text() and "pré-concretado" in j.lb_cc_chumb.text()
    assert j.cc_aplicar()
    assert set(m.chumbadores) == set(j.pes) and all(c["d"] == "M20" and c["hef"] == 250.0
                                                    for c in m.chumbadores.values())
    assert any("chumbador 4 × M20" in t for t in j.logs)
    # editar pela árvore volta com o chumbador
    j.abrir_carga_clique(editando=("fixacao", j.pes[0]))
    assert j.pcc.valores()["chumbador"] == "sim" and "4 × M20" in j.lb_cc_chumb.text()
    j.cc_fechar()
    # análise: log, tabela e rótulo no apoio
    j.logs.clear()
    rod = j.proj.rodar("C1", "1a", "interno")
    j._rodou(rod)
    assert sum(t.startswith("Chumbador no apoio") for t in j.logs) == 2
    tabs = {t[0]: t for t in j.tabelas_resultados()}
    nome, cols, lin = tabs["Chumbadores"]
    assert len(lin) == 2 and all(len(r) == len(cols) for r in lin) and "Razão" in cols
    assert j._desenhar_chumbadores(j.vista, rod) == 2
    res = CH.resultados(j.proj, [rod])
    assert all(r["razao"] <= 1.0 and r["fator"] == pytest.approx(1.6) for r in res)


def test_sem_a_opcao_o_chumbador_sai(j):
    m = j.proj.sap
    a = j.pes[0]
    M.definir_apoio(m, a, (True,) * 6)
    CH.definir(m, a, {"d": "M12"})
    j.abrir_carga_clique(editando=("fixacao", a))
    j.pcc.definir("chumbador", "")
    assert not j.w_cc_chumb.isVisibleTo(j.pcc)
    assert j.cc_aplicar() and a not in m.chumbadores and a in m.restricoes


def test_fixacao_titulo_caixa_concreto_e_fc(j):
    """21/dez: o botão Fixação abre o painel com o título "Fixação" (não aplica carga); a base em concreto com
    chumbadores é uma caixa de marcar e, marcada, pede o f'c do concreto (MPa) no próprio painel."""
    from PySide6.QtWidgets import QCheckBox
    m = j.proj.sap
    j.abrir_carga_clique("apoio")
    assert j.pcc.lb_titulo.text() == "Fixação"
    ck, fc = j.pcc.campos["chumbador"], j.pcc.campos["fc"]
    assert isinstance(ck, QCheckBox) and not ck.isChecked()
    assert not fc.isVisibleTo(j.pcc)                                    # f'c só com a caixa marcada
    j.cc_definir_selecao(j.pes)
    ck.setChecked(True)
    assert fc.isVisibleTo(j.pcc) and j.w_cc_chumb.isVisibleTo(j.pcc)
    assert fc.value() == pytest.approx(CH.normalizar(None)["fc"])
    fc.setValue(30.0)
    assert "fc" not in j.cc_parametros() and j.cc_parametros()["chumb"]["fc"] == 30.0
    dlg = j.cc_chumb_editar(executar=False)
    assert dlg.sp_fc.value() == pytest.approx(30.0)                     # a janela abre com o f'c do painel
    dlg.sp_fc.setValue(35.0)
    j.cc_chumb_definir(dlg.valores())
    assert fc.value() == pytest.approx(35.0)                            # e o devolve ao painel
    assert j.cc_aplicar()
    assert all(c["fc"] == 35.0 for c in m.chumbadores.values()) and set(m.chumbadores) == set(j.pes)
    j.abrir_carga_clique(editando=("fixacao", j.pes[0]))
    assert j.pcc.lb_titulo.text() == "Fixação — editar"
    assert j.pcc.campos["chumbador"].isChecked() and j.pcc.campos["fc"].value() == pytest.approx(35.0)
    j.cc_fechar()
    j.abrir_carga_clique("no")
    assert j.pcc.lb_titulo.text() == "Cargas" and "fc" not in j.pcc.campos


def test_analisar_chumbador_na_aba_resultados(j):
    """21/dez: botão "Analisar chumbador" da aba 6 Resultados — sem chumbador / sem análise avisa o que fazer; com
    análise mostra por apoio o chumbador, a razão e ATENDE / NÃO ATENDE (vermelho), e o automático acha o mínimo."""
    from interface.janela import chumbador_res as JR
    m = j.proj.sap
    assert j.ac_chumbador.text() == "Analisar chumbador"
    assert "Nenhum apoio com chumbador" in JR.analisar_chumbador(j, executar=False)
    for a in j.pes:
        M.definir_apoio(m, a, (True,) * 6)
        CH.definir(m, a, {"d": "M12", "hef": 60.0, "fc": 20.0})
    assert "Rode a análise" in JR.analisar_chumbador(j, executar=False)
    j._rodou(j.proj.rodar("C1", "1a", "interno"))
    dlg = JR.analisar_chumbador(j, executar=False)
    tb = dlg.tabela
    assert tb.rowCount() == 2 and tb.columnCount() == len(JR.COLUNAS)
    sit = [tb.item(i, 7).text() for i in range(2)]
    assert "NÃO ATENDE" in sit and "NÃO ATENDE" in dlg.lb_resumo.text()         # M12 hef 60 não aguenta 15 kN
    assert tb.item(sit.index("NÃO ATENDE"), 7).background().color() == JR.VERMELHO
    for a in j.pes:                                                             # automático: mínimo que passa
        CH.definir(m, a, {"d": "M12", "hef": 60.0, "fc": 20.0, "auto": True, "tipo": "pre"})
    m.padroes["DEAD"].nos[:] = [(k, F * 0.02) for k, F in m.padroes["DEAD"].nos]            # carga pequena
    j._rodou(j.proj.rodar("C1", "1a", "interno"))
    dlg = JR.analisar_chumbador(j, executar=False)
    assert all(dlg.tabela.item(i, 7).text() == "ATENDE" for i in range(2)), dlg.lb_resumo.text()
    assert "automático" in dlg.tabela.item(0, 1).text() and "todos ATENDEM" in dlg.lb_resumo.text()


def test_tipo_de_chumbador_produto_de_catalogo(j):
    """21/dez: na janela, "Tipo de chumbador" genérico (ACI 318-19) ou produto de catálogo (Hilti HIT-HY 200 + HAS-D,
    EN 1992-4 + ETA): no produto a lista mostra só os tamanhos dele, a hef vem do ETA (sem editar), tipo/material/Np/
    graute somem e o automático acha o menor tamanho que passa; o painel e o resultado dão o nome do produto."""
    from interface.janela import chumbador_res as JR
    from nucleo import chumbadores_dados as D
    j.abrir_carga_clique("apoio")
    j.cc_definir_selecao(j.pes)
    j.pcc.definir("apoio", "Engaste")
    j.pcc.definir("chumbador", "sim")
    dlg = j.cc_chumb_editar(executar=False)
    assert dlg.cb_prod.currentText() == D.GENERICO and dlg.cb_d.count() == len(D.DIAMETROS)
    dlg.cb_prod.setCurrentIndex(dlg.cb_prod.findData("hilti-has-d"))
    assert [dlg.cb_d.itemData(i) for i in range(dlg.cb_d.count())] == ["M12", "M16", "M20"]
    assert dlg.cb_d.currentData() == "M16" and dlg.sp_hef.value() == 125.0 and not dlg.sp_hef.isEnabled()
    assert not dlg.cb_mat.isVisibleTo(dlg) and not dlg.sp_np.isVisibleTo(dlg) and not dlg.cb_tipo.isVisibleTo(dlg)
    assert "tamanho do produto" in dlg.ck_auto.text() and "EN 1992-4" in dlg.lb_nota.text()
    _sem_corte(dlg)
    dlg.cb_d.setCurrentIndex(dlg.cb_d.findData("M20"))
    assert dlg.sp_hef.value() == 170.0
    dlg.sp_borda.setValue(40.0)
    assert "cmin = 80 mm" in dlg.lb_aviso.text()                                # mínimo do ETA avisado na hora
    dlg.sp_borda.setValue(0.0)
    dlg.cb_prod.setCurrentIndex(dlg.cb_prod.findData(""))                       # volta ao genérico
    assert dlg.cb_d.count() == len(D.DIAMETROS) and dlg.sp_hef.isEnabled() and dlg.cb_mat.isVisibleTo(dlg)
    dlg.cb_prod.setCurrentIndex(dlg.cb_prod.findData("hilti-has-d"))
    dlg.cb_d.setCurrentIndex(dlg.cb_d.findData("M12"))
    dlg.ck_auto.setChecked(True)
    v = dlg.valores()
    assert v["produto"] == "hilti-has-d" and v["d"] == "M12" and v["hef"] == 100.0
    j.cc_chumb_definir(v)
    assert "4 × Hilti HAS-D M12 (HIT-HY 200), hef 100 mm" in j.lb_cc_chumb.text()
    assert j.cc_aplicar()
    assert all(c["produto"] == "hilti-has-d" for c in j.proj.sap.chumbadores.values())
    j._rodou(j.proj.rodar("C1", "1a", "interno"))
    dlg = JR.analisar_chumbador(j, executar=False)
    tb = dlg.tabela
    assert all("Hilti HAS-D" in tb.item(i, 1).text() and "automático" in tb.item(i, 1).text() for i in range(2))
    assert "EN 1992-4" in dlg.windowTitle()
    falha = [i for i in range(2) if tb.item(i, 7).text() == "NÃO ATENDE"]       # engaste com momento: nada passa
    assert falha and all("M20" in tb.item(i, 1).text() for i in falha)          # → o maior tamanho
    assert all(tb.item(i, 6).text() not in ("", "–") for i in range(2))       # verificação que governa (EN)
    assert "NÃO ATENDE" in dlg.lb_resumo.text()


def test_automatico_todos_os_produtos_e_produto_de_carga_admissivel(j):
    """21/dez (tarde): lista de produtos agrupada (químicos, depois mecânicos, cada um com o tipo no nome),
    "Automático — todos os produtos" (critério do mínimo e filtro químico/mecânico; o resultado diz o escolhido) e
    produto Âncora pela carga admissível do fabricante (tipo de carga → Fs; tamanhos com o embutimento)."""
    from interface.janela import chumbador_res as JR
    from nucleo import chumbadores_catalogo as K
    from nucleo import chumbadores_dados as D
    j.abrir_carga_clique("apoio")
    j.cc_definir_selecao(j.pes)
    j.pcc.definir("apoio", "Engaste")
    j.pcc.definir("chumbador", "sim")
    dlg = j.cc_chumb_editar(executar=False)
    cb = dlg.cb_prod
    textos = [cb.itemText(i) for i in range(cb.count())]
    assert textos[:2] == [D.GENERICO, D.TEXTO_TODOS] and "Hilti HIT-HY 200 + HAS-D — químico (ETA-18/0972)" in textos
    tipos = [K.familia(cb.itemData(i))["tipo"] for i in range(cb.count()) if cb.itemData(i) in K.familias()]
    assert tipos == sorted(tipos, key=lambda t: t != "químico") and set(tipos) == {"químico", "mecânico"}
    cb.setCurrentIndex(cb.findData("ancora-pba"))
    assert dlg.cb_d.itemText(0) == '1/4" hef 35' and dlg.cb_fs.isVisibleTo(dlg) and not dlg.cb_crit.isVisibleTo(dlg)
    dlg.cb_d.setCurrentIndex(dlg.cb_d.findData("1/2h80"))
    assert dlg.sp_hef.value() == 80.0 and "CARGA ADMISSÍVEL" in dlg.lb_nota.text()
    _sem_corte(dlg)
    cb.setCurrentIndex(cb.findData(D.TODOS))
    assert dlg.ck_auto.isChecked() and not dlg.ck_auto.isEnabled() and "todos os produtos" in dlg.ck_auto.text()
    assert dlg.cb_crit.isVisibleTo(dlg) and dlg.cb_tipos.isVisibleTo(dlg) and dlg.cb_mat.isVisibleTo(dlg)
    assert dlg.cb_d.currentData() in D.DIAMETROS and dlg.sp_hef.isEnabled()
    _sem_corte(dlg)
    dlg.cb_tipos.setCurrentIndex(dlg.cb_tipos.findData("mecânico"))
    dlg.cb_crit.setCurrentIndex(dlg.cb_crit.findData("hef"))
    v = dlg.valores()
    assert (v["produto"], v["auto_tipos"], v["auto_criterio"], v["auto"]) == (D.TODOS, "mecânico", "hef", True)
    j.cc_chumb_definir(v)
    assert j.lb_cc_chumb.text().startswith("4 × automático entre todos os produtos (só chumbadores mecânicos)")
    assert j.cc_aplicar()
    j._rodou(j.proj.rodar("C1", "1a", "interno"))
    dlg = JR.analisar_chumbador(j, executar=False)
    tb = dlg.tabela
    assert all("automático entre todos os produtos" in tb.item(i, 1).text() and "mecânico" in tb.item(i, 1).text()
               for i in range(2))
    assert "carga admissível" in dlg.windowTitle()
    dlg = j.cc_chumb_editar(executar=False)                                       # reabrir com "todos" gravado
    assert dlg.cb_prod.currentData() == D.TODOS and dlg.cb_tipos.currentData() == "mecânico"
