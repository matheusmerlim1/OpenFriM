"""Análise otimizada r1 — interface (pedidos de 29/dez), clicando como o usuário (QTest):
- lista "Gráfico:" acima do gráfico: o massa × razão continua o padrão; as opções em linha (razão, razão por norma,
  maior tensão, deslocamento, reação, eficiência) põem as variantes na ordem da faixa com o nome do perfil no eixo;
- clique num ponto do gráfico escolhe a linha da tabela; o botão diz "Adotar V3 no modelo (…)"; sem escolha,
  "Adotar a ótima (…)"; duplo clique pergunta e adota; "Modelo atualizado para V3 — rode a análise de novo";
  Ctrl+Z desfaz."""
import pytest
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QMessageBox

from testes.test_interface_solidworks import app, j  # noqa: F401
from testes.test_otimizacao_nucleo import BANZO, H0, trelica_pequena


@pytest.fixture
def d(j, tmp_path):  # noqa: F811
    from interface.janela.otimizada import abrir
    j._carregar(trelica_pequena(tmp_path))
    d = abrir(j)
    d.resize(1150, 760)
    for n, ck in d.ck_normas.items():
        ck.setChecked(n in ("AISC 360-16", "NBR 8800:2008"))
    por = {ln.var["chave"]: ln for ln in d.linhas}
    por[H0].ck.setChecked(True)
    por[H0].barra.definir(1, 1)
    por[BANZO].ck.setChecked(True)
    por[BANZO].barra.definir(1, 0)
    d.cb_motor.setCurrentIndex(max(0, d.cb_motor.findData("interno")))
    d.rodar(sincrono=True)
    d.show()
    QApplication.processEvents()
    yield d
    d.close()


def _parado(g):
    g.anim.stop()
    g.t = 1.0
    g.grab()                                    # desenha: guarda os pontos clicáveis


def test_lista_de_graficos_e_padrao(d):
    assert d.normas_rodadas == ["AISC 360-16", "NBR 8800:2008"]
    from nucleo.otimizacao.grafico import MODOS
    assert [d.cb_grafico.itemData(k) for k in range(d.cb_grafico.count())] == list(MODOS)
    assert d.cb_grafico.currentData() == "massa_razao" and d.grafico.modo == "massa_razao"   # o padrão continua
    _parado(d.grafico)
    n = len(d.resultados)
    assert n == 6 and len(d.grafico._pontos) == n
    for modo in MODOS:
        d.cb_grafico.setCurrentIndex(d.cb_grafico.findData(modo))
        assert d.grafico.modo == modo
        _parado(d.grafico)
        esperado = n * (2 if modo == "normas" else 1)
        assert len(d.grafico._pontos) == esperado, modo
    d.cb_grafico.setCurrentIndex(d.cb_grafico.findData("tensao"))
    xs = [p.x() for p, _ in sorted(d.grafico._pontos, key=lambda t: t[0].x())]
    assert xs == sorted(xs)
    from nucleo.otimizacao.grafico import serie
    s = serie(d.resultados, "tensao", d.normas_rodadas, d.valores_rodados)
    assert s["x"][0].startswith("500") and "Pipe" in s["x"][0]              # ordem da faixa, perfil no eixo
    assert "unidade de tensão" in d.grafico.toolTip()
    assert d.grafico.unidade() == ("MPa", 1.0)
    cols = [d.tabela.horizontalHeaderItem(c).text() for c in range(d.tabela.columnCount())]
    assert "σmáx (MPa)" in cols


def test_unidade_do_programa_no_grafico_de_tensao(d):
    d.grafico.opc = d.grafico.opc.com_sistema("kN, cm") if d.grafico.opc else None
    assert d.grafico.opc is not None
    d.grafico.definir_modo("tensao")
    un, f = d.grafico.unidade()
    assert un == "kN/cm²" and f == pytest.approx(0.1)


def test_clique_no_ponto_escolhe_a_linha_e_o_botao_diz_qual(d):
    d.cb_grafico.setCurrentIndex(d.cb_grafico.findData("razao"))
    _parado(d.grafico)
    alvo = next(i for i, r in enumerate(d.resultados) if i not in (0, d.tabela.i_otimo))
    q = next(p for p, i in d.grafico._pontos if i == alvo)
    QTest.mouseClick(d.grafico, Qt.LeftButton, Qt.NoModifier, QPoint(int(q.x()), int(q.y())))
    assert d.tabela.escolhida() == alvo and d.grafico.selecionado == alvo
    nome = d.resultados[alvo]["nome"]
    assert d.bt_aplicar.text() == f"Adotar {nome} no modelo ({d.rotulo_variante(alvo)})"
    assert d.bt_aplicar.isEnabled() and "Pipe" in d.bt_aplicar.text()
    d.tabela.clearSelection()
    k = d.tabela.i_otimo
    assert d.bt_aplicar.text().startswith(f"Adotar a ótima ({d.resultados[k]['nome']} — ")
    d.tabela.selecionar(0)
    assert d.bt_aplicar.text() == "Atual é o modelo de hoje" and not d.bt_aplicar.isEnabled()


def _clicar_sim(vistos):
    w = QApplication.activeModalWidget()
    if isinstance(w, QMessageBox):
        vistos.append(w.text())
        QTest.mouseClick(w.button(QMessageBox.Yes), Qt.LeftButton)
    else:
        QTimer.singleShot(20, lambda: _clicar_sim(vistos))


def test_duplo_clique_pergunta_e_adota_e_ctrl_z_desfaz(d, j):  # noqa: F811
    m = j.proj.sap
    alvo = next(i for i, r in enumerate(d.resultados) if r["valores"][H0] == 700.0)
    row = next(r for r in range(d.tabela.rowCount()) if d.tabela.item(r, 0).data(Qt.UserRole) == alvo)
    rect = d.tabela.visualItemRect(d.tabela.item(row, 0))
    vistos = []
    QTimer.singleShot(20, lambda: _clicar_sim(vistos))
    QTest.mouseClick(d.tabela.viewport(), Qt.LeftButton, Qt.NoModifier, rect.center())
    QTest.mouseDClick(d.tabela.viewport(), Qt.LeftButton, Qt.NoModifier, rect.center())
    nome = d.resultados[alvo]["nome"]
    assert vistos and vistos[0].startswith(f"Adotar {nome} no modelo?")
    assert m.esboco["trelicas"][0]["h0"] == 700.0
    assert m.esboco["trelicas"][0]["p_banzo"] == d.resultados[alvo]["valores"][BANZO]
    assert d.lb_aplicado.text().startswith(f"Modelo atualizado para {nome} — rode a análise de novo")
    j.desfazer()
    assert j.proj.sap.esboco["trelicas"][0]["h0"] == 600.0


def test_botao_adotar_sem_corte(d):
    d.abas.setCurrentIndex(1)
    QApplication.processEvents()
    for i in range(len(d.resultados)):
        d.tabela.selecionar(i)
        QApplication.processEvents()
        b = d.bt_aplicar
        assert b.width() >= b.fontMetrics().horizontalAdvance(b.text()) + 4, b.text()


def _no_modal(acao, vistos):
    from interface.otimizada_familias import DialogoFamilias
    w = QApplication.activeModalWidget()
    if isinstance(w, DialogoFamilias):
        vistos.append(w)
        try:
            acao(w)
        except Exception as e:  # noqa: BLE001 — falha no clique: fecha a caixa e o teste acusa
            vistos.append(e)
            w.reject()
    else:
        QTimer.singleShot(20, lambda: _no_modal(acao, vistos))


def test_familias_trocam_w_por_tubo_quadrado(j, tmp_path):  # noqa: F811
    from interface.janela.otimizada import abrir
    j._carregar(trelica_pequena(tmp_path, viga=True))
    d = abrir(j)
    for n, ck in d.ck_normas.items():
        ck.setChecked(n == "AISC 360-16")
    ln = next(x for x in d.linhas if x.var["chave"] == "secao:W200X26.6")
    assert ln.bt_familias.text() == "Famílias…" and ln.bt_familias.isEnabled()

    def marcar_shs(w):
        assert w.escolhidas() == ["W (AISC)"]                          # a família do atual vem marcada
        w.filtro.setText("SHS")
        assert not w.itens["param:SHS"].isHidden() and w.itens["W (AISC)"].isHidden()
        w.marcar("param:SHS")
        QTest.mouseClick(w.bb.button(QDialogButtonBox.Ok), Qt.LeftButton)
    vistos = []
    QTimer.singleShot(20, lambda: _no_modal(marcar_shs, vistos))
    QTest.mouseClick(ln.bt_familias, Qt.LeftButton)
    assert len(vistos) == 1, vistos
    assert ln.familias == ["W (AISC)", "param:SHS"]
    assert ln.bt_familias.text() == "Famílias (2)…" and ln.ck.isChecked() and not ln.ck_serie.isEnabled()
    ln.barra.definir(1, 1)
    vals = ln.valores()
    assert len(vals) == 3 and vals[1] == "W200X26.6"
    ln.barra.definir(10, 0)
    from nucleo.otimizacao import familias as FM
    lista = FM.vizinhos("W200X26.6", ln.familias, 400, 0)            # tubos e W juntos, pela massa por metro
    assert lista[-1] == "W200X26.6" and any(v.startswith("SHS") for v in lista) and ln.valores() == lista[-11:]
    ln.barra.definir(0, 0)
    ln.definir_familias(["param:SHS"])                                  # só tubos (o W fica como referência)
    ln.barra.definir(2, 0)
    assert ln.valores()[:2] == [v for v in ln.valores() if v.startswith("SHS")] and len(ln.valores()) == 3
    res = d.rodar(sincrono=True)
    assert len(res) == 3 and all(r["erro"] is None for r in res)
    alvo = next(i for i, r in enumerate(res) if r["valores"]["secao:W200X26.6"].startswith("SHS"))
    d.tabela.selecionar(alvo)
    assert d.bt_aplicar.text().startswith(f"Adotar {res[alvo]['nome']} no modelo (SHS")
    QTest.mouseClick(d.bt_aplicar, Qt.LeftButton)
    assert any(s.startswith("SHS") for s in (b["secao"] for b in j.proj.sap.barras.values()))
    d.close()


def test_secao_do_modelo_varia_com_familias(app):  # noqa: F811
    from interface.otimizada_faixa import LinhaVariavel
    var = {"chave": "secao:MINHA", "tipo": "perfil", "rotulo": "Seção MINHA (2 barras)", "grupo": "Seções",
           "atual": "MINHA", "unidade": "", "alvo": ("secao", "MINHA"), "barras": [1], "area": 1500.0}
    ln = LinhaVariavel(var)
    assert not ln.ck.isEnabled() and ln.bt_familias.isEnabled()
    ln.definir_familias(["param:SHS"])
    assert ln.ck.isEnabled() and ln.ck.isChecked()
    ln.barra.definir(1, 1)
    v = ln.valores()
    assert v[1] == "MINHA" and v[0].startswith("SHS") and v[2].startswith("SHS")
