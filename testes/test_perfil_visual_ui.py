"""Perfil pelas cotas (22/dez): botão com ícone ao lado de todo seletor de perfil abre "Escolher perfil" (tabela dos
tamanhos ordenável/filtrável + desenho cotado; OK aplica no seletor de origem — Treliça Montantes e Membro
estrutural) e o perfil DESENHADO no Editar perfil (esboço 2D com cotas, contorno aberto/fechado, região, seção nova
com A certo e sólido 3D). Sem texto cortado nos temas claro e escuro."""
import numpy as np
import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox

from interface import seletor_grupos as G
from interface.seletor_perfil import SeletorPerfil
from nucleo import modelador as M
from testes.test_chapas import app, j  # noqa: F401
from testes.test_seletor_perfil import _abrir


def test_botao_ao_lado_dos_seletores(app):  # noqa: F811
    from interface.campo_perfil import CampoPerfil
    for sel in (SeletorPerfil(G.grupos_por_tipo(), "Pipe50STD"),
                SeletorPerfil(G.grupos_por_tipo(), "W250X32.7", rotulos=("Norma", "Tipo"), forma="form")):
        assert sel.bt_escolher.parent() is sel and not sel.bt_escolher.icon().isNull()
        d = sel.abrir_escolha(exec_=False)
        assert d.atual() == sel.text() and d.cb_sub.currentText() == sel.cb_sub.currentText()
        d.reject()
        assert d.escolhido is None
    c = CampoPerfil("W200X26.6")
    d = c.abrir_escolha(exec_=False)
    assert d.cb_sub.currentText() == "W (AISC)" and d.atual() == "W200X26.6"


def test_filtrar_ordenar_e_trocar_linha_atualiza_o_desenho(app):  # noqa: F811
    from interface.escolher_perfil_ui import escolher
    d = escolher(None, G.grupos_por_tipo(), "Pipe50STD", exec_=False)
    cab = [d.tab.horizontalHeaderItem(i).text() for i in range(d.tab.columnCount())]
    assert cab[:3] == ["Perfil", "D (mm)", "t (mm)"] and "A (cm²)" in cab and "Massa (kg/m)" in cab
    n = d.tab.rowCount()
    assert n > 20 and d.desenho.forma == "Pipe" and d.desenho.v["d"] == pytest.approx(60.3)
    d.cb_col.setCurrentText("D (mm)")
    d.sp_min.setValue(100)
    d.sp_max.setValue(200)
    vis = [d.tab.item(i, 1).x for i in range(n) if not d.tab.isRowHidden(i)]
    assert vis and all(100 <= x <= 200 for x in vis) and d.lb_n.text().startswith(f"{len(vis)} de")
    d.sp_min.setValue(0)
    d.sp_max.setValue(0)
    d.tab.sortItems(1, Qt.DescendingOrder)
    xs = [d.tab.item(i, 1).x for i in range(n)]
    assert xs == sorted(xs, reverse=True)
    d.tab.setCurrentCell(0, 0)
    d0 = d.desenho.v["d"]
    d.tab.setFocus()
    QTest.keyClick(d.tab, Qt.Key_Down)                                   # setas do teclado trocam a linha
    assert d.tab.currentRow() == 1 and d.desenho.v["d"] <= d0 and d.atual() == d.tab.item(1, 0).text()
    assert d.props.item(0, 0).text() not in ("", "—")
    d.cb_grupo.setCurrentText(G.I)                                       # trocar forma/família na própria caixa
    d.cb_sub.setCurrentText("W (AISC)")
    cab = [d.tab.horizontalHeaderItem(i).text() for i in range(d.tab.columnCount())]
    assert cab[1:6] == ["d (mm)", "b (mm)", "tf (mm)", "tw (mm)", "r (mm)"]
    assert d.selecionar("W200X26.6") and d.desenho.forma == "I" and d.desenho.v["r"] > 0 and d.desenho.rs
    d._ok()
    assert d.escolhido == "W200X26.6"


def test_ok_aplica_na_trelica_montantes(j, monkeypatch):  # noqa: F811
    esb = _abrir(j, monkeypatch)
    w = esb.pfs.campos["p_montante"]
    mudou = []
    esb.pfs.mudou.connect(lambda: mudou.append(1))
    d = w.abrir_escolha(exec_=False)
    d.cb_grupo.setCurrentText(G.TUBO)
    d.cb_sub.setCurrentText("PIPE (AISC)")
    assert d.selecionar("Pipe40STD")
    d.reject()
    w.aplicar_escolha(d)                                                 # Cancelar: nada muda
    assert esb.pfs.valores()["p_montante"] != "Pipe40STD" and not mudou
    d = w.abrir_escolha(exec_=False)
    d.cb_grupo.setCurrentText(G.TUBO)
    d.cb_sub.setCurrentText("PIPE (AISC)")
    d.selecionar("Pipe40STD")
    d._ok()
    w.aplicar_escolha(d)
    assert esb.pfs.valores()["p_montante"] == "Pipe40STD" and w.cb_sub.currentText() == "PIPE (AISC)" and mudou
    esb.cancelar_pm("solda")


def test_ok_aplica_no_membro_estrutural(j):  # noqa: F811
    j.esb.abrir_membro("W250X32.7")
    pmb = j.esb.pmb
    d = pmb.sel.abrir_escolha(exec_=False)
    assert d.atual() == "W250X32.7"
    d.selecionar("W610X101")
    d._ok()
    pmb.sel.aplicar_escolha(d)
    assert pmb.cb_perfil.currentText() == "W610X101"
    j.esb.fechar_membro()


def _dlg_desenho(pai=None):
    from interface.perfil_editar_ui import DialogoEditarPerfil
    d = DialogoEditarPerfil(pai, M.secao_catalogo("W250X32.7", "A36"), "W250X32.7", "A36")
    d.show()
    d.bt_criar.click()
    return d, d.painel.esboco


def _clique(es, x, y):
    QTest.mouseClick(es, Qt.LeftButton, Qt.NoModifier, es.T(x, y).toPoint())


def _tubo_pelo_mouse(es):
    es.grade = 5.0
    es.esc, es.centro = 2.5, np.array([50.0, 50.0])
    for x, y in ((0, 0), (100, 100), (5, 5), (95, 95)):                  # ferramenta Retângulo (a padrão)
        _clique(es, x, y)


def test_desenhar_tubo_quadrado_cotar_e_ok(app):  # noqa: F811
    d, es = _dlg_desenho()
    assert d.forma() == "Desenhado" and not d.g_dim.isVisible() and d.painel.isVisible()
    assert d.nova is None and not d.bts.button(QDialogButtonBox.Ok).isEnabled()
    _tubo_pelo_mouse(es)
    assert len(es.e["linhas"]) == 8 and es.estado["fechado"]
    assert d.nova["Area"] == pytest.approx(1900) and d.nova["I33"] == pytest.approx((100 ** 4 - 90 ** 4) / 12)
    d.painel.modo("cota")                                                # cota na base externa: clique + fora
    es.pedir_valor = lambda titulo, atual: 100.0
    _clique(es, 50, 0)
    _clique(es, 50, -20)
    assert len(es.e["cotas"]) == 1
    d.grab()
    r, k = es._caixas[0]                                                 # clicar no valor da cota e digitar
    es.pedir_valor = lambda titulo, atual: 120.0
    QTest.mouseClick(es, Qt.LeftButton, Qt.NoModifier, r.center().toPoint())
    assert es.e["cotas"][0]["valor"] == 120 and d.nova["Area"] == pytest.approx(120 * 100 - 90 * 90)
    assert es.desfazer() and d.nova["Area"] == pytest.approx(1900)
    d.painel.modo("regiao")                                              # miolo entra: perfil cheio
    _clique(es, 50, 50)
    assert d.nova["Area"] == pytest.approx(100 * 100)
    _clique(es, 50, 50)
    d.ed_nome.setText("TQ-DESENHO")
    d._ok()
    assert d.resultado[0] == "TQ-DESENHO" and d.resultado[1]["Desenho"] and d.resultado[1]["Area"] == 1900


def test_contorno_aberto_avisa_onde(app):  # noqa: F811
    d, es = _dlg_desenho()
    d.painel.modo("linha")
    es.esc, es.centro = 2.0, np.array([50.0, 50.0])
    for x, y in ((0, 0), (100, 0), (100, 60)):
        _clique(es, x, y)
    assert len(es.estado["soltas"]) == 2 and "ABERTO" in d.painel.lb.text() and "(0, 0)" in d.painel.lb.text()
    assert d.nova is None and "ABERTO" in d.lb_erro.text()
    _clique(es, 0, 60)
    _clique(es, 0, 0)                                                    # clicar no 1º ponto fecha
    assert es.estado["fechado"] and d.nova["Area"] == pytest.approx(6000)
    d.painel.modo("apagar")
    _clique(es, 50, 0)
    assert len(es.e["linhas"]) == 3 and d.nova is None


def test_ok_cria_secao_e_solido_3d_e_reabre(j):  # noqa: F811
    from nucleo import perfil_3d as P3
    m = j.proj.sap
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 2000, 0, 0)
    f = M.adicionar_barra(m, a, b, M.secao_para(m, "W250X32.7", "A36"))

    def editar(pai, sec, nome, mat, cat, gama):
        d, es = _dlg_desenho(pai)
        _tubo_pelo_mouse(es)
        d.ed_nome.setText("TQ-DES")
        d._ok()
        return d.resultado
    novo = j.editar_perfil(None, editar=editar)
    s = m.secoes[novo]
    assert m.barras[f]["secao"] == novo and s["Area"] == pytest.approx(1900) and s["Desenho"]
    aneis, eixo = P3.solido(m, f)
    assert len(aneis) == 2 and np.ptp(np.vstack(aneis)[:, 1]) == pytest.approx(100, abs=0.5)
    from interface.perfil_editar_ui import DialogoEditarPerfil
    d = DialogoEditarPerfil(j, s, novo, "A36")                         # reabre no desenho, editável
    assert d.forma() == "Desenhado" and len(d.painel.esboco.e["linhas"]) == 8 and d.nova["Area"] == 1900


@pytest.mark.parametrize("escuro", [False, True])
def test_sem_texto_cortado(app, escuro):  # noqa: F811
    from PySide6.QtWidgets import QAbstractButton, QApplication, QLabel
    from interface import tema
    from interface.escolher_perfil_ui import escolher
    tema.aplicar_qt(QApplication.instance(), "escuro" if escuro else "claro")
    try:
        d, es = _dlg_desenho()
        e = escolher(None, G.grupos_por_tipo(), "W200X26.6", exec_=False)
        e.show()
        QApplication.processEvents()
        for w in d.painel.findChildren(QAbstractButton) + e.findChildren(QAbstractButton):
            if w.isVisible() and w.text():
                assert w.width() >= w.fontMetrics().horizontalAdvance(w.text().replace("&", "")) + 4, w.text()
        for w in e.findChildren(QLabel):
            if w.isVisible() and w.text() and not w.wordWrap():
                assert w.width() >= w.fontMetrics().horizontalAdvance(w.text()) - 1, w.text()
        es.grab()
        e.grab()
    finally:
        tema.aplicar_qt(QApplication.instance(), "claro")


def test_ponto_snap_na_grade_e_pontas(app):  # noqa: F811
    d, es = _dlg_desenho()
    es.esc, es.centro, es.grade = 2.0, np.array([0.0, 0.0]), 10.0
    assert np.allclose(es.snap(es.T(13, 27)), [10, 30])
    es.clicar((0, 0))
    es.clicar((40, 20))
    assert np.allclose(es.snap(es.T(41.5, 19)), [40, 20])                 # ponta atrai antes da grade
    assert np.allclose(es.mundo(QPointF(es.T(7, 9))), [7, 9])
