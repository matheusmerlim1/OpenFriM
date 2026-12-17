"""Detalhes da verificação na interface (pedido de 17/dez): na vista Razão (norma), clique na barra → botão
"Detalhes da verificação…" do painel Barra selecionada ou botão direito → janela com o perfil, as parcelas que somam
a razão, os valores de entrada e a razão de cada combinação; abas do tubo (EN 12811-1 (9)) e das abraçadeiras. Texto
sem corte nos temas claro e escuro."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtGui import QFontMetrics  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from testes.test_detalhes_verificacao import _portico  # noqa: E402
from testes.test_simulacoes import _Clique, app, j  # noqa: E402,F401

PRINTS = os.environ.get("OPENFRIM_PRINTS")                # pasta para salvar as imagens (opcional)


def _aberto(j, tmp_path):
    j._carregar(_portico(tmp_path))
    j.vista.ren_win.SetSize(1000, 700)
    j.aisc = j.proj.verificar_aisc("1a", motor="interno")
    j.cb_vista.setCurrentText("Razão (norma)")
    j.camera("xz")
    j.desenhar()


def _sem_corte(d):
    for w in d.findChildren(QLabel):
        if w.text() and w.isVisible():
            fm = QFontMetrics(w.font())
            if w.wordWrap():
                assert fm.boundingRect(0, 0, w.width(), 10000, 0x1000, w.text()).height() <= w.height() + 1, w.text()
            else:
                assert fm.horizontalAdvance(w.text()) <= w.width(), w.text()
    for t in d.findChildren(QtWidgets.QTableWidget):
        if not t.isVisible():
            continue
        fm = QFontMetrics(t.font())
        for c in range(t.columnCount() - 1):                 # a última estica até a borda
            for i in range(t.rowCount()):
                it = t.item(i, c)
                if it and it.text():
                    assert QFontMetrics(it.font()).horizontalAdvance(it.text()) + 6 <= t.columnWidth(c), it.text()
            h = t.horizontalHeaderItem(c).text()
            assert fm.horizontalAdvance(h) <= t.columnWidth(c), h


def test_botao_e_menu_direito_abrem_os_detalhes(j, tmp_path):
    _aberto(j, tmp_path)
    f = max(j.aisc, key=lambda k: j.aisc[k]["razao"])
    r = j.aisc[f]
    assert not j.bt_detalhes.isEnabled()
    j.selecionar(f)
    assert j.bt_detalhes.isEnabled()
    menu = j.menu_barra(f)
    ac = menu.actions()[0]
    assert ac.text().startswith("Detalhes da verificação")
    assert any(a.text().startswith("Remover perfil") for a in menu.actions())       # o que já existia continua
    ac.trigger()
    d = j.dlg_detalhes
    assert d.isVisible() and d.windowTitle().endswith(f"barra {f}")
    assert "W" in d.lb_info.text() and r["combo"] in d.lb_info.text() and r["eq"] in d.lb_info.text()
    pn = d.painel_norma
    tot = f"{r['razao']:.3f}".replace(".", ",")
    assert pn.lb_eq.text().endswith(tot) and r["eq"] in pn.lb_eq.text()
    t = pn.t_termos
    assert t.rowCount() == 4 and t.item(3, 0).text() == "Total (razão)" and t.item(3, 2).text() == tot
    soma = sum(float(t.item(i, 2).text().replace(",", ".")) for i in range(3))
    assert soma == pytest.approx(r["razao"], abs=2e-3)
    assert pn.barra.total == pytest.approx(r["razao"])
    assert d.t_combos.rowCount() == len(j.proj.combos_aco())
    k = next(i for i in range(d.t_combos.rowCount()) if d.t_combos.item(i, 0).text() != r["combo"])
    d.t_combos.setCurrentCell(k, 0)                                                # outra combinação: as parcelas dela
    assert pn.lb_eq.text().startswith(d.t_combos.item(k, 0).text())
    d.close()
    j.dlg_detalhes = None
    j.bt_detalhes.click()                                                          # o botão do painel
    assert j.dlg_detalhes.isVisible()


def test_botao_direito_na_vista(j, tmp_path):
    """Botão direito sobre a barra na vista 3D (sem arrastar) seleciona e abre o menu com Detalhes."""
    import numpy as np
    _aberto(j, tmp_path)
    f = next(iter(j.aisc))
    b = j.proj.sap.barras[f]
    meio = (np.asarray(j.proj.sap.juntas[b["i"]], float) + np.asarray(j.proj.sap.juntas[b["j"]], float)) / 2
    xy = j._na_tela(meio)
    menus = []
    import interface.janela.barra_unica as BU
    orig = BU.BarraUnicaMixin.menu_barra

    def espia(self, fr):
        m = orig(self, fr)
        menus.append((fr, m))
        return m
    BU.BarraUnicaMixin.menu_barra = espia
    try:
        j._direito_apertou(_Clique(*xy))
        j._direito_soltou(_Clique(*xy))
    finally:
        BU.BarraUnicaMixin.menu_barra = orig
    assert menus and menus[0][0] == f and j.barra_sel == f
    assert menus[0][1].actions()[0].text().startswith("Detalhes da verificação")
    menus[0][1].close()


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_sem_texto_cortado(j, tmp_path, tema):
    _aberto(j, tmp_path)
    antes = j.tema
    j.definir_tema(tema)
    try:
        from interface.janela.detalhes_verif import abrir_detalhes
        f = max(j.aisc, key=lambda k: j.aisc[k]["razao"])
        d = abrir_detalhes(j, f)
        QApplication.processEvents()
        _sem_corte(d)
        if PRINTS:
            os.makedirs(PRINTS, exist_ok=True)
            d.grab().save(os.path.join(PRINTS, f"detalhes_norma_{tema}.png"))
        d.close()
    finally:
        j.definir_tema(antes)                       # o tema fica salvo: não contaminar os testes seguintes


def test_andaime_abas_tubo_e_abracadeiras(j, tmp_path):
    from testes.test_abracadeiras import _contrav
    p, _ = _contrav(tmp_path)
    p.salvar(tmp_path / "c.$2k")
    j.abrir(str(tmp_path / "c.$2k"))
    j._em_segundo_plano = lambda func, fim, *a, **k: fim(func(*a, **k))

    def escolher(d):
        d.marcar(["W"])
        return True
    j.abracadeiras(escolher)
    te = j.abrac_res["tubos_en"]["tubos"]
    x = max(te, key=lambda t: t["razao"])
    from interface.janela.detalhes_verif import abrir_detalhes, tem_detalhes
    assert tem_detalhes(j, x["barra"])
    d = abrir_detalhes(j, x["barra"])
    nomes = [d.abas.tabText(i) for i in range(d.abas.count())]
    assert any(n.startswith("Tubo — EN 12811-1") for n in nomes) and any(n.startswith("Abraçadeiras") for n in nomes)
    tubo = d.abas.widget(next(i for i, n in enumerate(nomes) if n.startswith("Tubo"))).widget()
    tt = tubo.t_termos
    tot = float(tt.item(tt.rowCount() - 1, 2).text().replace(",", "."))
    assert tot == pytest.approx(x["razao"], abs=1e-3)
    d.abas.setCurrentIndex(next(i for i, n in enumerate(nomes) if n.startswith("Abraçadeiras")))
    QApplication.processEvents()
    _sem_corte(d)
    if PRINTS:
        d.grab().save(os.path.join(PRINTS, "detalhes_abracadeiras.png"))
        d.abas.setCurrentIndex(next(i for i, n in enumerate(nomes) if n.startswith("Tubo")))
        QApplication.processEvents()
        d.grab().save(os.path.join(PRINTS, "detalhes_tubo_en12811.png"))
    d.close()
