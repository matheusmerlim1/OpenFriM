"""Diálogo do perfil composto (18/dez) e Meus perfis: modelo pronto preenche as partes, propriedades e prévia mudam
a cada campo, sobreposição bloqueia o OK, salvar/reabrir em Meus perfis (arquivo temporário) e nada de texto cortado."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QFontMetrics  # noqa: E402

from nucleo import modelador as M  # noqa: E402

L1 = 'L 1.1/2"x1/8"'


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_CONFIG", str(tmp_path / "cfg.ini"))       # Meus perfis num arquivo temporário
    M.catalogo.cache_clear()
    yield QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    M.catalogo.cache_clear()


def _dlg(**kw):
    from interface.perfil_composto_ui import DialogoPerfilComposto
    return DialogoPerfilComposto(None, **kw)


def _area(d):
    return float(d.props.item(0, 0).text().replace(",", ""))


def test_modelo_pronto_preenche_e_calcula(app):
    d = _dlg()
    assert d.aplicar_modelo("2 cantoneiras pelas pontas (U)", L1)
    assert d.tab.rowCount() == 2 and d.tab.item(0, 0).text() == L1
    assert d.nova["Area"] == pytest.approx(463.7, abs=0.1) and _area(d) == pytest.approx(4.637, abs=1e-3)
    assert d.bts.button(QtWidgets.QDialogButtonBox.Ok).isEnabled() and not d.lb_erro.text()
    d.grab()                                                                    # prévia pinta sem erro
    assert d.aplicar_modelo("2 cantoneiras costas com costas (2L)", L1, g=8)
    assert d.sp_g.isVisible() or not d.isVisible()
    assert d.nova["t2"] == pytest.approx(84.2) and "sem contato" in d.lb_aviso.text()


def test_editar_parte_recalcula_e_sobreposicao_bloqueia(app):
    d = _dlg()
    d.aplicar_modelo("2 cantoneiras pelas pontas (U)", L1)
    i22 = d.nova["I22"]
    d.tab.item(1, 1).setText("40")                                              # afasta a 2ª cantoneira
    assert d.nova["I22"] > i22 and "sem contato" in d.lb_aviso.text()
    d.tab.item(1, 1).setText("0")                                               # em cima da 1ª
    assert d.nova is None and "sobrepõem" in d.lb_erro.text()
    assert not d.bts.button(QtWidgets.QDialogButtonBox.Ok).isEnabled()
    d.tab.item(1, 1).setText("19.05")
    d.tab.cellWidget(1, 3).setValue(180)                                        # 180°: outra seção, ainda válida
    assert d.nova is not None
    d.mais_parte({"forma": "R", "dims": {"d": 6, "bf": 76.2}, "x": 0, "y": -22.05})   # chapa embaixo
    assert d.tab.rowCount() == 3 and d.tab.item(2, 0).text().startswith("[R]")
    d.menos_parte()
    assert d.tab.rowCount() == 2


def test_salvar_em_meus_perfis_e_reabrir(app, tmp_path):
    from interface.meus_perfis_ui import DialogoMeusPerfis
    from nucleo import perfis_usuario as PU

    def preencher(dlg):
        dlg.aplicar_modelo("2 cantoneiras pelas pontas (U)", L1)
        dlg.ed_nome.setText("U-2L-38")
        dlg._ok()
        return True
    mp = DialogoMeusPerfis()
    assert mp.novo_composto(preencher=preencher) == "U-2L-38"
    assert PU.arquivo().parent == tmp_path and PU.carregar()["U-2L-38"]["familia"] == "Composto (Meus perfis)"
    assert "U-2L-38" in M.catalogo() and any("U-2L-38" in mp.lista.item(k).text() for k in range(mp.lista.count()))
    mp.lista.setCurrentRow(PU.nomes().index("U-2L-38"))
    vistos = {}

    def reabrir(dlg):
        vistos["linhas"] = dlg.tab.rowCount()
        dlg.tab.item(1, 2).setText("0")
        dlg._ok()                                                               # mesmo nome: permitido
        return True
    assert mp.editar_sel(preencher=reabrir) == "U-2L-38" and vistos["linhas"] == 2
    d = _dlg()                                                                  # outro perfil com o mesmo nome: não
    d.ed_nome.setText("U-2L-38")
    d._ok()
    assert d.resultado is None and "Já existe" in d.lb_erro.text()


def test_editar_composto_da_secao_do_modelo(app):
    from interface.perfil_composto_ui import editar_composto
    from nucleo import perfil_composto as PC
    s = PC.secao("UX", "A36", [{"perfil": L1, "x": -19.05, "espelho": True}, {"perfil": L1, "x": 19.05}])
    d = editar_composto(None, s, "UX", "A36", exec_=False)
    assert d.tab.rowCount() == 2 and not d.ck_catalogo.isChecked()
    assert d.tab.item(0, 4).checkState() == Qt.Checked and d.nova["Area"] == pytest.approx(s["Area"])
    d._ok()
    assert d.resultado[0] == "UX" and d.resultado[1]["Composto"] == s["Composto"]


def test_textos_nao_cortados(app):
    d = _dlg()
    d.show()
    QtWidgets.QApplication.processEvents()
    for w in d.findChildren(QtWidgets.QLabel) + d.findChildren(QtWidgets.QPushButton) + \
            d.findChildren(QtWidgets.QCheckBox):
        if not w.isVisible() or not w.text() or (isinstance(w, QtWidgets.QLabel) and w.wordWrap()):
            continue
        extra = 16 if isinstance(w, QtWidgets.QCheckBox) else 0
        assert w.width() >= QFontMetrics(w.font()).horizontalAdvance(w.text().replace("&", "")) + extra, w.text()
    for c in range(d.tab.columnCount()):                                        # cabeçalhos da tabela de partes
        txt = d.tab.horizontalHeaderItem(c).text()
        assert d.tab.columnWidth(c) >= QFontMetrics(d.tab.font()).horizontalAdvance(txt), txt
    d.close()


def test_angulo_livre_solda_continua_e_modelo_u_mais_cantoneira(app):
    """20/dez: ângulo em graus livres, opção de seção fechada (Bredt), formado a frio e x0/y0; salvar e reabrir."""
    from nucleo import perfis_usuario as PU
    d = _dlg()
    assert d.aplicar_modelo("U + cantoneira por cima (vértice para cima)", 'U 3"x1/8" + L 1.1/2"x1/8"')
    assert d.tab.cellWidget(1, 3).value() == pytest.approx(135) and d.nova is not None
    J_aberto = d.nova["TorsConst"]
    assert "Solda contínua" in d.lb_aviso.text()                               # o aviso indica a opção
    d.ck_solda.setChecked(True)
    assert d.nova["TorsConst"] > 20 * J_aberto and "Seção fechada" in d.lb_aviso.text()
    d.ck_frio.setChecked(True)
    d.ed_y0.setText("15")
    assert d.nova["CompostoDados"]["formado_frio"] and d.nova["CompostoDados"]["y0"] == 15
    d.ed_y0.setText("x")
    assert d.nova is None and "y0" in d.lb_erro.text()
    d.ed_y0.setText("")
    sp = d.tab.cellWidget(1, 3)
    sp.setValue(137.5)                                                          # qualquer ângulo
    assert d.partes()[1]["rot"] == pytest.approx(137.5)
    sp.setValue(135)
    d.ed_nome.setText("BANZO-UL")
    d._ok()
    assert d.resultado and PU.carregar()["BANZO-UL"]["secao"]["CompostoDados"]["solda_continua"]
    from interface.perfil_composto_ui import editar_composto
    d2 = editar_composto(None, d.resultado[1], "BANZO-UL", "A36", exec_=False)
    assert d2.ck_solda.isChecked() and d2.ck_frio.isChecked() and d2.ed_y0.text() == ""
    assert d2.nova["TorsConst"] == pytest.approx(d.nova["TorsConst"])
    d2.show()
    QtWidgets.QApplication.processEvents()
    for w in (d2.ck_solda, d2.ck_frio):
        assert w.width() >= QFontMetrics(w.font()).horizontalAdvance(w.text()) + 16, w.text()
    d2.close()


def test_arquivo_antigo_com_rotacao_inteira_abre_igual(app):
    from interface.perfil_composto_ui import editar_composto
    from nucleo import perfil_composto as PC
    s = PC.secao("UX", "A36", [{"perfil": L1, "x": -19.05, "espelho": True, "rot": 0},
                               {"perfil": L1, "x": 19.05, "rot": 90}][:1])
    d = editar_composto(None, s, "UX", "A36", exec_=False)
    assert d.tab.cellWidget(0, 3).value() == 0 and not d.ck_solda.isChecked()
    assert d.nova["Area"] == pytest.approx(s["Area"])
