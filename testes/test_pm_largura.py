"""Pedido de 15/dez: no PropertyManager de carga, a "Carga segundo a norma" com item de texto longo cortava o painel à
direita e o ✓ sumia — as listas, rótulos e campos não podem alargar o painel além da largura visível. 18/dez: a carga
segundo a norma está no painel de cargas (interface/janela/carga_clique.py)."""
from PySide6.QtWidgets import QApplication, QComboBox
from testes.test_chapas import app, j  # noqa: F401


def test_lista_longa_nao_alarga_o_painel(j):
    j.resize(1400, 800)
    j.show()
    j.abrir_carga_clique("dist")
    pm, g = j.pcc, j.cc_norma
    g.setChecked(True)
    g.cb_carga.addItem("Anexo B, B.5.1 — Sobrecarga em cobertura comum (telhado) com um texto bem comprido " * 2)
    g.cb_carga.setCurrentIndex(g.cb_carga.count() - 1)
    QApplication.processEvents()
    sa = pm.parentWidget().parentWidget()                                      # QScrollArea da rolagem()
    assert pm.width() <= sa.viewport().width() + 1                            # nada passa da borda direita
    assert pm.minimumSizeHint().width() < 520                                 # antes 900 (fonte offscreen ~1,4× maior)
    for cb in pm.findChildren(QComboBox):
        assert cb.sizeAdjustPolicy() == QComboBox.AdjustToMinimumContentsLengthWithIcon, cb.objectName()
    assert g.cb_carga.toolTip().startswith("Anexo B")                         # texto inteiro na dica
    from PySide6.QtCore import QPoint
    cab = pm.layout().itemAt(0).layout()                                      # título, Recarregar, ✓, ✗
    ok = cab.itemAt(cab.count() - 2).widget()
    x = ok.mapTo(sa.viewport(), QPoint(0, 0)).x()
    assert 0 <= x and x + ok.width() <= sa.viewport().width()                # ✓ sempre à vista (pedido de 15/dez)
    j.cc_fechar()


def test_formularios_do_painel_descem_o_campo_quando_nao_cabe(j):
    """Causa da falha de 16/dez (418 > 377 px): "Carga distribuída" (e "Padrão de carga") punham rótulo e lista lado a
    lado sem quebra — rótulo + largura mínima da lista passava da área visível. Todo formulário do PropertyManager
    quebra a linha quando não cabe; a lista da cinta não usa AdjustToContents."""
    from PySide6.QtWidgets import QFormLayout
    j.resize(1400, 800)
    j.show()
    for modo in ("link", "material", "no", "momento", "dist", "ponto", "apoio"):   # 18/dez: cargas/fixação no painel
        abrir = j.abrir_pm if modo in ("link", "material") else j.abrir_carga_clique
        abrir(modo)
        QApplication.processEvents()
        pm = j.pm if modo in ("link", "material") else j.pcc
        for f in pm.findChildren(QFormLayout):
            assert f.rowWrapPolicy() != QFormLayout.DontWrapRows, (modo, f.parentWidget().objectName())
        sa = pm.parentWidget().parentWidget()
        assert pm.minimumSizeHint().width() <= sa.viewport().width() + 1, modo
        pm.cancelar.emit()
