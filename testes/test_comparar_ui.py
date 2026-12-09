"""Tela da comparação entre normas: resultado numa faixa, resumo por norma, razão por barra; detalhes no botão."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from nucleo.comparacao import parecer, tabela_comparativa  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _res(razoes):
    """razoes = {norma: {barra: razão}} → resultado no formato de nucleo.comparacao.verificar_normas."""
    normas = {n: {"barras": {f: {"razao": r, "secao": "W250X32.7", "combo": "C1", "eq": "H1-1"}
                             for f, r in rb.items()}, "combos": ["C1"], "fonte": "norma", "avisos": [],
                  "metodo": "ASD"} for n, rb in razoes.items()}
    try:
        txt = parecer(normas)
    except Exception:  # noqa: BLE001 — o texto não importa aqui
        txt = ["detalhes"]
    return {"normas": normas, "tabela": tabela_comparativa(normas), "parecer": txt}


@pytest.mark.parametrize("razoes,palavra", [
    ({"AISC 360-16": {1: 0.5, 2: 0.7}, "NBR 8800:2008": {1: 0.6, 2: 0.9}}, "APROVADA"),
    ({"AISC 360-16": {1: 0.5, 2: 1.2}, "NBR 8800:2008": {1: 0.6, 2: 0.9}}, "DEPENDE"),
    ({"AISC 360-16": {1: 1.5}, "NBR 8800:2008": {1: 1.1}}, "REPROVADA")])
def test_faixa_do_resultado(app, razoes, palavra):
    from interface.comparar_ui import DialogoParecer
    d = DialogoParecer(None, _res(razoes))
    assert palavra in d.lb_resultado.text()


def test_resumo_e_cores(app):
    from PySide6.QtGui import QColor
    from interface.comparar_ui import DialogoParecer
    d = DialogoParecer(None, _res({"AISC 360-16": {1: 0.5, 2: 1.2}, "NBR 8800:2008": {1: 0.6, 2: 0.9}}))
    assert d.resumo.rowCount() == 2
    assert d.resumo.item(0, 1).text() == "1,200" and d.resumo.item(0, 2).text() == "2"
    assert d.resumo.item(0, 3).text() == "1" and d.resumo.item(1, 3).text() == "0"
    assert d.tabela.item(0, 0).text() == "2"                                   # pior barra primeiro
    assert d.tabela.item(0, 2).background().color() == QColor(DialogoParecer.FUNDO_FALHA)
    assert d.tabela.item(0, 3).background().color() == QColor(DialogoParecer.FUNDO_OK)
    assert d.tabela.item(0, 2).font().bold() and not d.tabela.item(0, 3).font().bold()   # governa em negrito
    assert d.texto.isHidden()
    d.mostrar_detalhes(True)
    assert not d.texto.isHidden()
    d.mostrar_detalhes(False)
    assert d.texto.isHidden() and "Mostrar" in d.bt_detalhes.text()
