"""Erros r50 (8): Relatório — personalizar: a janela tinha 666 px de altura mínima (aba Identificação com os 5 campos
um embaixo do outro) e, numa tela de 1280×720, Gerar/Cancelar ficavam atrás da barra de tarefas. Agora o título
ocupa a linha toda e Autor/Verificador, Aprovador/Data ficam lado a lado; os campos continuam os mesmos."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_cabe_em_720_e_campos_iguais(app):
    from interface.relatorio_abas import CAMPOS_ID
    from interface.relatorio_ui import DialogoRelatorio
    d = DialogoRelatorio(None, ["C1"], ["Deformada"], ".", "x", dados={"elaborado": "A", "aprovado": "B"},
                         normas=[])
    d.show()
    app.processEvents()
    try:
        assert d.abas.widget(0).minimumSizeHint().height() <= 480
        assert d.minimumSizeHint().height() <= 640
        assert all(k in d.ed for k, _ in CAMPOS_ID)
        assert d.ed["elaborado"].text() == "A" and d.ed["aprovado"].text() == "B"
        assert d.dados()["elaborado"] == "A"
        ys = {k: d.ed[k].mapTo(d, d.ed[k].rect().topLeft()).y() for k in ("elaborado", "verificado", "aprovado")}
        assert ys["elaborado"] == ys["verificado"] < ys["aprovado"]
        assert d.dt_data.mapTo(d, d.dt_data.rect().topLeft()).y() == ys["aprovado"]
    finally:
        d.close()
