"""Girar perfil na interface (19/dez): botão da faixa 2 Perfil e botão direito sobre o perfil abrem o painel com as
barras marcadas, atalhos +90/−90/180, prévia laranja na vista sem mexer no modelo, ✓ aplica, Ctrl+Z desfaz e
Ctrl+Y refaz, barra de treliça mantém o giro ao refazer a feature, e nenhum texto do painel cortado."""
import os

import pytest

from nucleo import esboco as S
from nucleo import trelica3d as T3

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def j(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.projeto import Projeto
    from testes.test_projeto import S2K
    arq = tmp_path / "p.$2k"
    arq.write_text(S2K, encoding="utf-8")
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    j.logs = []
    j.log = lambda t: j.logs.append(t)
    yield j
    j.modificado = False
    j.close()


def _ang(j, f):
    return float(j.proj.sap.barras[f].get("ang", 0.0) or 0.0)


def test_botao_da_faixa_abre_com_a_barra_marcada_e_previa_nao_muda_o_modelo(j):
    f = sorted(j.proj.sap.barras)[0]
    j.selecionar(f)
    bt = j.cm.paginas["2 Perfil"].botoes["Girar perfil"]
    assert bt.isEnabled()
    bt.defaultAction().trigger()
    pm = j.pm
    assert j.pm_ativo and pm.modo == "girar" and pm.sel == [f]
    assert not pm.g_mat.isVisibleTo(pm) and pm.g_gir.isVisibleTo(pm)
    pm.atalho_girar(90.0)
    pm.atalho_girar(90.0)
    pm.atalho_girar(-90.0)
    assert pm.sp_gir.value() == 90.0 and "90°" in pm.lb_gir.text()
    j.desenhar()
    assert "previa_giro" in j.vista.actors                             # prévia laranja na vista
    assert _ang(j, f) == 0.0                                           # o modelo só muda no ✓
    assert j._pm_ok()
    assert _ang(j, f) == 90.0 and not j.pm_ativo and any("Girar perfil" in t for t in j.logs)
    j.desfazer()
    assert _ang(j, f) == 0.0
    j.refazer()
    assert _ang(j, f) == 90.0


def test_angulo_final_e_insercao(j):
    fs = sorted(j.proj.sap.barras)
    from interface.estudo_pm.pm_girar import abrir_girar
    abrir_girar(j, fs)
    pm = j.pm
    pm.rb_gir_final.setChecked(True)
    pm.sp_gir.setValue(30.0)
    pm.atalho_girar(-90.0)                                             # final: fica entre 0 e 360
    assert pm.sp_gir.value() == 300.0
    pm.cb_gir_card.setCurrentIndex(pm.cb_gir_card.findData(8))
    assert pm.parametros_girar() == {"ang": 300.0, "cardinal": 8}
    assert j._pm_ok()
    assert all(_ang(j, f) == 300.0 and j.proj.sap.barras[f]["cardinal"] == 8 for f in fs)


def test_botao_direito_no_perfil_tem_girar(j):
    f = sorted(j.proj.sap.barras)[1]
    mn = j.menu_barra(f)
    ac = next(a for a in mn.actions() if a.text().startswith("Girar perfil"))
    ac.trigger()
    assert j.pm_ativo and j.pm.modo == "girar" and j.pm.sel == [f]
    j.fechar_pm()
    assert not j.pm_ativo and _ang(j, f) == 0.0                        # ✗: nada muda


def test_barra_de_trelica_girada_fica_ao_refazer_a_feature(j):
    m = j.proj.sap
    ln = S.nova_linha(S.esboco_do_modelo(m), (0, 0, 5000), (3000, 0, 5000))
    t = T3.nova(m, "linha", [ln["id"]], tubos=2, h0=400.0, painel=500.0, padrao="warren_m", pontas="nenhuma",
                p_banzo='L 1.1/2"x1/8"', p_montante='L 1.1/2"x1/8"', p_diagonal='L 1.1/2"x1/8"')
    j._modelo_mudou()
    f = next(f for f in t["barras"] if all(abs(m.juntas[m.barras[f][q]][0] - 1000) < 1 for q in ("i", "j")))
    a0 = _ang(j, f)
    from interface.estudo_pm.pm_girar import abrir_girar
    abrir_girar(j, [f])
    assert "feature" in j.pm.lb_gir.text()
    j.pm.atalho_girar(180.0)
    assert j._pm_ok()
    assert any(t["nome"] in s for s in j.logs)
    t = T3.lista(S.esboco_do_modelo(j.proj.sap))[0]
    T3.editar(j.proj.sap, t["nome"], rotuladas=not t["rotuladas"])
    m = j.proj.sap
    g = next(f for f in t["barras"] if all(abs(m.juntas[m.barras[f][q]][0] - 1000) < 1 for q in ("i", "j")))
    assert _ang(j, g) == pytest.approx((a0 + 180.0) % 360.0)


def test_painel_sem_texto_cortado(j):
    from PySide6.QtGui import QFontMetrics
    from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QPushButton, QRadioButton
    j.resize(1400, 800)
    j.show()
    from interface.estudo_pm.pm_girar import abrir_girar
    abrir_girar(j, sorted(j.proj.sap.barras))
    QApplication.processEvents()
    g = j.pm.g_gir
    for w in g.findChildren(QLabel):
        if w.text() and w.isVisible():
            alt = QFontMetrics(w.font()).boundingRect(0, 0, w.width(), 10000, 0x1000, w.text()).height()
            assert alt <= w.height() + 1, w.text()
    for w in g.findChildren(QPushButton) + g.findChildren(QRadioButton):
        assert w.width() >= QFontMetrics(w.font()).horizontalAdvance(w.text()), w.text()
    for cb in g.findChildren(QComboBox):
        larg = QFontMetrics(cb.font()).horizontalAdvance(cb.currentText()) + 30
        assert larg <= cb.width(), (cb.currentText(), cb.width())
    assert g.geometry().right() <= j.pm.width()                         # o painel não passa da borda
    assert j.pm.sp_gir.width() >= QFontMetrics(j.pm.sp_gir.font()).horizontalAdvance("-359,99 °")
