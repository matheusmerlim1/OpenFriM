"""Tabela "Pendurais" do painel Mão francesa (pedido de 18/dez: "ajustar a posição de cada pendural, não dá pra
colocar coordenadas"): uma linha por pendural (os iguais também), editar distância ou coordenada move o pendural,
+/−/Iguais, aviso de ponto longe do eixo, "Escolher na vista" (nó ou ponto da viga), texto antigo continua valendo e
nada cortado no painel. Print do painel em OPENFRIM_FOTO_DIR, se definido."""
import os

import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import mao_francesa as MF
from testes.test_andaime_ui import _cliques
from testes.test_chapas import app, j  # noqa: F401


def _abrir(j, **vals):
    j.ac_mao.trigger()
    e = j.esb
    for k, v in vals.items():
        e.pfs.definir(k, v)
    return e, e.tabela_pend()


def _linhas(w):
    return [[w.tab.item(i, c).text() for c in range(4)] for i in range(w.tab.rowCount())]


def _editar(w, i, c, txt):
    w.tab.item(i, c).setText(txt)                                # = digitar na célula (itemChanged)


def test_tabela_mostra_os_iguais_com_coordenadas(j):
    e, w = _abrir(j, mf_comp=3000.0, mf_pendurais=2, mf_ox=100.0, mf_oy=200.0, mf_oz=4000.0, mf_dir=90.0)
    assert not w.isHidden() and w.tab.columnCount() == 4
    f = e.pfs.form                                               # logo abaixo do campo de texto das posições
    assert f.getWidgetPosition(w)[0] == f.getWidgetPosition(e.pfs.campos["mf_pend_pos"])[0] + 1
    assert _linhas(w) == [["1000", "100", "1200", "4000"], ["2000", "100", "2200", "4000"]]
    assert e.pfs.valores()["mf_pend_pos"] == ""                 # só mostrar não grava nada


def test_editar_distancia_e_coordenada_grava_mm(j):
    e, w = _abrir(j, mf_comp=3000.0, mf_pendurais=2)
    _editar(w, 0, 0, "800")
    assert e.pfs.valores()["mf_pend_pos"] == "800; 2000"
    assert not e.pfs.campos["mf_pendurais"].isEnabled()
    assert MF.resumo(e.segmentos_previa())["pendural"] == 2 * 2
    _editar(w, 1, 1, "2500")                                     # X global da 2ª linha → 2500 mm da torre
    assert e.pfs.valores()["mf_pend_pos"] == "800; 2500"
    assert _linhas(w)[1][:2] == ["2500", "2500"] and w.lb_aviso.isHidden()
    _editar(w, 0, 3, "400")                                      # Z fora do eixo: projeção + aviso com o desvio
    assert e.pfs.valores()["mf_pend_pos"] == "800; 2500"
    assert not w.lb_aviso.isHidden() and "400 mm do eixo" in w.lb_aviso.text()
    assert _linhas(w)[0] == ["800", "800", "0", "0"]             # a tabela volta ao ponto no eixo
    _editar(w, 0, 0, "abc")
    assert "não é número" in w.lb_aviso.text() and e.pfs.valores()["mf_pend_pos"] == "800; 2500"


def test_mais_menos_iguais(j):
    e, w = _abrir(j, mf_comp=3000.0, mf_pendurais=1)
    w.bt_mais.click()
    assert e.pfs.valores()["mf_pend_pos"] == "1500; 2250" and w.tab.rowCount() == 2
    w.tab.setCurrentCell(0, 0)
    w.bt_menos.click()
    assert e.pfs.valores()["mf_pend_pos"] == "2250" and w.tab.rowCount() == 1
    w.bt_iguais.click()
    assert e.pfs.valores()["mf_pend_pos"] == "" and e.pfs.campos["mf_pendurais"].isEnabled()
    assert _linhas(w) == [["1500", "1500", "0", "0"]]


def test_texto_com_coordenada_e_aviso(j):
    e, w = _abrir(j, mf_comp=3000.0)
    e.pfs.definir("mf_pend_pos", "600; (1500, -200, 0); 2400")
    assert [r[0] for r in _linhas(w)] == ["600", "1500", "2400"]
    assert "200 mm do eixo" in w.lb_aviso.text()
    assert MF.resumo(e.segmentos_previa())["pendural"] == 3 * 2


def test_modelo_antigo_abre_na_tabela(j):
    """Feature gravada com o texto antigo (mm) reabre com a tabela certa e o texto intacto."""
    m = j.proj.sap
    e, w = _abrir(j, mf_comp=3000.0, mf_qtd=1, mf_pend_pos="600;1200")
    j.canto._ok()
    t = S.esboco_do_modelo(m)["trelicas"][-1]
    assert t["mf_pend_pos"] == "600;1200"
    j.esb._editar_feature(t)
    w = j.esb.tabela_pend()
    assert not w.isHidden() and [r[0] for r in _linhas(w)] == ["600", "1200"]
    assert j.esb.pfs.valores()["mf_pend_pos"] == "600;1200"


def test_escolher_na_vista_no(j, monkeypatch):
    from nucleo import modelador as M
    n = M.adicionar_no(j.proj.sap, 1700.0, 30.0, 0.0)
    e, w = _abrir(j, mf_comp=3000.0, mf_pendurais=1)
    w.bt_vista.setChecked(True)
    _cliques(j, monkeypatch, [0], [n])                            # linha 0 ignorada: com o botão ligado vale o nó
    assert e.clique_trelica(0, 0)
    assert e.pfs.valores()["mf_pend_pos"] == "1500; 1700" and not e._fs.get("linhas")
    n2 = M.adicionar_no(j.proj.sap, 900.0, 0.0, 500.0)
    _cliques(j, monkeypatch, [], [n2])
    assert e.clique_trelica(0, 0) and "500 mm do eixo" in w.lb_aviso.text()
    assert e.pfs.valores()["mf_pend_pos"] == "900; 1500; 1700"
    w.bt_vista.setChecked(False)                                 # desligado: o clique volta a ser o do braço
    _cliques(j, monkeypatch, [], [None, None])
    assert not e.clique_trelica(0, 0)


def test_escolher_na_vista_ponto_da_viga(j, monkeypatch):
    """Sem nó: o raio do clique é projetado no eixo da viga (pixel real do renderizador)."""
    j.vista.ren_win.SetSize(1000, 700)
    e, w = _abrir(j, mf_comp=3000.0, mf_pendurais=1)
    j.desenhar()
    ren = j.vista.renderer
    ren.ResetCamera((-100, 3100, -500, 500, -500, 500))
    j.vista.render()
    ren.SetWorldPoint(2200.0, 0.0, 0.0, 1.0)
    ren.WorldToDisplay()
    px, py, _ = ren.GetDisplayPoint()
    w.bt_vista.setChecked(True)
    _cliques(j, monkeypatch, [], [None])
    assert e.clique_trelica(px, py)
    xs = [float(x) for x in e.pfs.valores()["mf_pend_pos"].split(";")]
    assert xs[0] == pytest.approx(1500) and xs[1] == pytest.approx(2200, abs=5)
    _cliques(j, monkeypatch, [], [None])
    assert not e.clique_trelica(px, py + 200)                    # longe da viga: nada muda
    assert len(e.pfs.valores()["mf_pend_pos"].split(";")) == 2


def test_tabela_some_em_outra_ferramenta(j):
    e, w = _abrir(j)
    j.ac_trelica.trigger()
    assert w.isHidden() and not e.escolhendo_pend()


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_tabela_sem_texto_cortado(j, tema):
    from PySide6.QtWidgets import QApplication, QLabel, QPushButton
    antes = j.tema
    j.definir_tema(tema)
    try:
        j.resize(1366, 768)
        j.show()
        e, w = _abrir(j, mf_comp=3000.0, mf_pendurais=2)
        e.pfs.definir("mf_pend_pos", "600; (1500, -900, 0)")
        QApplication.processEvents()
        assert not w.lb_aviso.isHidden()
        assert e.pfs.width() <= e.area_pfs.viewport().width() + 1   # a tabela não alarga o painel (nada some à direita)
        for lb in w.findChildren(QLabel):
            if lb.isVisible() and lb.text():
                assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1, lb.text()
        for b in w.findChildren(QPushButton):
            assert b.width() >= b.sizeHint().width() - 1, b.text()
        hh, fm = w.tab.horizontalHeader(), w.tab.horizontalHeader().fontMetrics()
        for c in range(w.tab.columnCount()):
            txt = w.tab.horizontalHeaderItem(c).text()
            assert hh.sectionSize(c) >= max(fm.horizontalAdvance(s) for s in txt.split("\n")), txt
        for i in range(w.tab.rowCount()):
            for c in range(4):
                assert w.tab.columnWidth(c) >= fm.horizontalAdvance(w.tab.item(i, c).text()) + 4
        pasta = os.environ.get("OPENFRIM_FOTO_DIR")
        if pasta:
            j.desenhar()
            j.esb.area_pfs.ensureWidgetVisible(w, 0, 120)
            QApplication.processEvents()
            j.grab().save(os.path.join(pasta, f"pendurais_{tema}.png"))
    finally:
        j.definir_tema(antes)


def test_ponto_no_clique_funcao():
    """Sem janela: o eixo mais perto do raio (núcleo usado pelo clique)."""
    from nucleo import mao_francesa_pos as MP
    s, dist = MP.mais_proximo_no_eixo([1000, -10, 50], [1000, 10, -50], np.zeros(3), np.array([1.0, 0, 0]))
    assert s == pytest.approx(1000) and dist < 1e-6
