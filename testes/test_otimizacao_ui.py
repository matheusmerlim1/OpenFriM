"""Análise otimizada e Salvar como — interface (pedido de 22/dez): na aba 6 o Rodar virou Analisar, o Relatório saiu
(fica só na aba 7, com ▾ Salvar como) e a Análise otimizada entrou depois do Analisar, com balão animado; a barra
de faixa atualiza o texto e o total; a janela lista as variáveis; as variantes enchem a tabela; Aplicar com Ctrl+Z;
relatório comparativo; textos sem corte no tema claro e no escuro."""
import json

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractButton, QApplication, QLabel

from interface.janela import salvar_como as SC
from testes.test_interface_solidworks import app, j  # noqa: F401
from testes.test_otimizacao_nucleo import BANZO, H0, trelica_pequena

ABA5, ABA6 = "6 Análise e ajustes", "7 Resultados"


@pytest.fixture
def jt(j, tmp_path):  # noqa: F811
    j._carregar(trelica_pequena(tmp_path))
    return j


def test_aba5_analisar_otimizada_sem_relatorio(j):  # noqa: F811
    from interface import dica_animada as DA
    bots = j.cm.paginas[ABA5].botoes
    nomes = list(bots)
    assert "Rodar" not in bots and "Relatório" not in bots
    assert nomes.index("Análise otimizada") == nomes.index("Analisar") + 1
    assert j.ac_rodar.text() == "Analisar" and j.ac_rodar.shortcut().toString() == "F5"
    assert DA.chave_de(bots["Analisar"]) == "rodar" and DA.chave_de(bots["Análise otimizada"]) == "otimizada"
    assert not bots["Análise otimizada"].icon().isNull()
    from interface import dica_cenas as C
    assert C.tem_cena("otimizada") and C.tem_cena("salvar_como")


def test_aba6_relatorio_com_salvar_como(j, monkeypatch):  # noqa: F811
    bt = j.cm.paginas[ABA6].botoes["Relatório"]
    assert bt.defaultAction() is j.ac_relatorio and j.ac_relatorio.text() == "Relatório"
    menu = [a.text() for a in bt.menu().actions()]
    assert menu[0] == "Salvar resultados como…" and "Só Word (.docx)…" in menu
    assert "Só Memória do andaime (SMath)…" in menu
    chamados = []
    monkeypatch.setattr(j, "relatorio", lambda f=None: chamados.append(f))
    j.cfg.remove(SC.CHAVE)
    j.ac_relatorio.trigger()                                      # sem escolha gravada: Word + SMath + PowerPoint
    assert chamados[-1] == ["word", "smath", "pptx"]
    r = SC.salvar_como(j, escolher=lambda d: (d.ck["pptx"].setChecked(False), d.ck["excel"].setChecked(True),
                                              True)[-1])
    assert r == {"formatos": ["word", "smath", "excel"]}
    assert json.loads(j.cfg.value(SC.CHAVE)) == ["word", "smath", "excel"]        # lembra a escolha
    assert SC.formatos_salvos(j.cfg) == ["word", "smath", "excel"]
    j.cfg.remove(SC.CHAVE)


def test_salvar_resultados_como_nao_repete_o_salvar_como_do_arquivo(j):  # noqa: F811
    """Decisão de 23/dez: o "Salvar como…" da aba 7 (Resultados) virou "Salvar resultados como…" — antes aparecia duas vezes na
    tabela de atalhos e no Procurar comando, junto com Arquivo › Salvar como (Ctrl+Shift+S)."""
    from interface.atalhos import coletar
    from interface.procurar_comando import ProcurarComando
    from nucleo import idioma as I
    nomes = [c.nome for c in coletar(j)]
    assert nomes.count("Salvar como") == 1 and nomes.count("Salvar resultados como") == 1
    d = ProcurarComando(j)
    achados = [c.nome for c in d.encontrados("salvar")]
    assert achados.count("Salvar como") <= 1 and "Salvar resultados como" in achados
    d.close()
    sc = SC.DialogoSalvarComo(j)
    assert sc.windowTitle() == "Salvar resultados como"
    sc.close()
    for cod, esperado in (("en", "Save results as…"), ("es", "Guardar resultados como…")):
        tr = I._ler(cod)
        assert tr.t("Salvar resultados como…") == esperado
        assert "results" in tr.t(j.ac_relatorio.toolTip()) or "resultados" in tr.t(j.ac_relatorio.toolTip())


def test_janela_lista_variaveis_e_faixa_atualiza(jt):
    from interface.janela.otimizada import abrir
    d = abrir(jt)
    chaves = [ln.var["chave"] for ln in d.linhas]
    assert H0 in chaves and BANZO in chaves
    ln = d.linhas[chaves.index(H0)]
    assert d.total() == 1 and "só o modelo atual" in d.lb_total.text()
    ln.ck.setChecked(True)
    ln.sp_passo.setValue(100)
    ln.barra.definir(2, 3)
    assert ln.valores() == [400.0, 500.0, 600.0, 700.0, 800.0, 900.0]
    assert ln.lb.text() == "400, 500, 600, 700, 800, 900 mm (6 valores)"
    lb = d.linhas[chaves.index(BANZO)]
    lb.ck.setChecked(True)
    lb.barra.definir(1, 1)
    assert d.total() == 18 and d.lb_total.text().startswith("Total: 18 rodadas (6 × 3)")
    ln.barra.definir(10, 10)
    lb.barra.definir(10, 10)
    assert d.total() > 200 and "limite" in d.lb_total.text()
    d.close()


def test_barra_clique_e_arraste(jt):
    from interface.otimizada_faixa import MAX, BarraFaixa
    b = BarraFaixa(2, 2)
    b.resize(420, 30)
    vistos = []
    b.mudou.connect(lambda a, c: vistos.append((a, c)))
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest
    QTest.mouseClick(b, Qt.LeftButton, Qt.NoModifier, QPoint(int(b._x(5)), 15))      # clique à direita: 5 acima
    assert (b.menos, b.mais) == (2, 5)
    QTest.mousePress(b, Qt.LeftButton, Qt.NoModifier, QPoint(int(b._x(-2)), 15))
    QTest.mouseMove(b, QPoint(int(b._x(-MAX)), 15))
    QTest.mouseRelease(b, Qt.LeftButton, Qt.NoModifier, QPoint(int(b._x(-MAX)), 15))
    assert b.menos == MAX and vistos[-1] == (MAX, 5)


def test_rodar_preenche_tabela_aplicar_e_desfazer(jt, tmp_path):
    from interface.janela.otimizada import abrir
    d = abrir(jt)
    for n, ck in d.ck_normas.items():
        ck.setChecked(n == "AISC 360-16")
    ln = next(x for x in d.linhas if x.var["chave"] == H0)
    ln.ck.setChecked(True)
    ln.barra.definir(1, 1)
    d.cb_motor.setCurrentIndex(max(0, d.cb_motor.findData("interno")))
    res = d.rodar(sincrono=True)
    assert len(res) == 3 and d.tabela.rowCount() == 3 and d.abas.currentIndex() == 1
    assert d.tabela.horizontalHeaderItem(1).text().endswith("altura da seção (h)")
    i = d.tabela.i_otimo
    assert i is not None and "ótima" in d.tabela.item(next(r for r in range(3) if d.tabela.item(r, 0).data(
        Qt.UserRole) == i), 0).text()
    assert d.grafico.resultados and "Ótima" in d.lb_resumo.text()
    d.tabela.sortItems(3, Qt.DescendingOrder)                       # ordena pela massa
    alvo = next(k for k, r in enumerate(res) if r["valores"][H0] == 500.0)
    d.tabela.selecionar(alvo)
    assert d.tabela.escolhida() == alvo
    d.aplicar()
    assert jt.proj.sap.esboco["trelicas"][0]["h0"] == 500.0 and "Ctrl+Z" in d.lb_aplicado.text()
    jt.desfazer()
    assert jt.proj.sap.esboco["trelicas"][0]["h0"] == 600.0
    out = d.gerar_relatorio(tmp_path / "comp.docx", ["word", "excel"])
    assert set(out) == {"word", "excel"} and all(a.exists() for a in out.values())
    d.close()


@pytest.mark.parametrize("escuro", [False, True])
def test_textos_sem_corte(jt, escuro):
    from interface import tema
    from interface.janela.otimizada import abrir
    tema.aplicar_qt(QApplication.instance(), "escuro" if escuro else "claro")
    try:
        d = abrir(jt)
        d.resize(1150, 760)
        for ln in d.linhas:
            ln.ck.setChecked(True)
        d.rodar(sincrono=True)
        for k in (0, 1):
            d.abas.setCurrentIndex(k)
            QApplication.processEvents()
            for w in d.findChildren(QAbstractButton):
                if w.isVisible() and w.text():
                    assert w.width() >= w.fontMetrics().horizontalAdvance(w.text().replace("&", "")) + 4, w.text()
            for w in d.findChildren(QLabel):
                if w.isVisible() and w.text() and not w.wordWrap():
                    assert w.width() >= w.fontMetrics().horizontalAdvance(w.text()) - 1, w.text()
        d.grab()
        d.close()
    finally:
        tema.aplicar_qt(QApplication.instance(), "claro")


def test_dicas_animadas_dos_campos(jt):
    from interface.dica_campos import conteudo
    from interface.dicas_campos_textos import dica
    from interface.janela.otimizada import abrir
    for rot in ("Passo da cota", "Ordem dos perfis", "Mesma série", "Fator de utilização máximo",
                "Motor da análise", "Combinações das normas", "Faixa de valores"):
        assert dica(rot) is not None, rot
    d = abrir(jt)
    ligados = [w for w in d.findChildren(QLabel) if getattr(w, "_ofm_dica", None) is not None]
    assert any(conteudo(w)[1] == "faixa" for w in ligados)
    from PySide6.QtGui import QImage, QPainter
    from interface.dica_campo_anim import desenhar
    img = QImage(260, 140, QImage.Format_ARGB32)
    p = QPainter(img)
    assert desenhar(p, 260, 140, "campo:faixa", 1.0) == "faixa"
    p.end()
    d.close()
