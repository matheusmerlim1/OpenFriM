"""Pedido de 15/dez: no PropertyManager de carga, a "Carga segundo a norma" com item de texto longo cortava o painel à
direita e o ✓ sumia — as listas, rótulos e campos não podem alargar o painel além da largura visível."""
from PySide6.QtWidgets import QApplication, QComboBox
from testes.test_chapas import app, j  # noqa: F401


def test_lista_longa_nao_alarga_o_painel(j):
    j.resize(1400, 800)
    j.show()
    j.abrir_pm("dist")
    pm = j.pm
    pm.g_norma.setChecked(True)
    pm.cb_cn_carga.addItem("Anexo B, B.5.1 — Sobrecarga em cobertura comum (telhado) com um texto bem comprido " * 2)
    pm.cb_cn_carga.setCurrentIndex(pm.cb_cn_carga.count() - 1)
    QApplication.processEvents()
    sa = pm.parentWidget().parentWidget()                                      # QScrollArea da rolagem()
    assert pm.width() <= sa.viewport().width() + 1                            # nada passa da borda direita
    assert pm.minimumSizeHint().width() < 520                                 # antes 900 (fonte offscreen ~1,4× maior)
    for cb in pm.findChildren(QComboBox):
        assert cb.sizeAdjustPolicy() == QComboBox.AdjustToMinimumContentsLengthWithIcon, cb.objectName()
    assert pm.cb_cn_carga.toolTip().startswith("Anexo B")                     # texto inteiro na dica
    from PySide6.QtCore import QPoint
    x = pm.bt_ok.mapTo(sa.viewport(), QPoint(0, 0)).x()
    assert 0 <= x and x + pm.bt_ok.width() <= sa.viewport().width()          # ✓ sempre à vista (pedido de 15/dez)


def test_formularios_do_painel_descem_o_campo_quando_nao_cabe(j):
    """Causa da falha de 16/dez (418 > 377 px): "Carga distribuída" (e "Padrão de carga") punham rótulo e lista lado a
    lado sem quebra — rótulo + largura mínima da lista passava da área visível. Todo formulário do PropertyManager
    quebra a linha quando não cabe; a lista da cinta não usa AdjustToContents."""
    from PySide6.QtWidgets import QFormLayout
    j.resize(1400, 800)
    j.show()
    for modo in ("dist", "nodal", "fixacao", "link"):
        j.abrir_pm(modo)
        QApplication.processEvents()
        pm = j.pm
        for f in pm.findChildren(QFormLayout):
            assert f.rowWrapPolicy() != QFormLayout.DontWrapRows, (modo, f.parentWidget().objectName())
        sa = pm.parentWidget().parentWidget()
        assert pm.minimumSizeHint().width() <= sa.viewport().width() + 1, modo
        pm.cancelar.emit()
