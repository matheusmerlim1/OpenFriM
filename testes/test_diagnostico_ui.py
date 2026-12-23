"""Diagnóstico na interface (pedido de 18/dez): botão "Diagnóstico" da aba 7 Resultados → janela com o texto (o que
falha e o que fazer) e a tabela dos itens acima do limite; clicar numa linha seleciona a barra na vista 3D e
"Detalhes da verificação…" abre as parcelas da razão dela. Sem análise: aviso. Log depois de verificar."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtGui import QFontMetrics  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from interface.janela import diagnostico as JD  # noqa: E402
from testes.test_diagnostico import _balanco  # noqa: E402
from testes.test_simulacoes import app, j  # noqa: E402,F401


def _aberto(j, tmp_path):
    j._carregar(_balanco(tmp_path))
    j.aisc = j.proj.verificar_aisc("1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C1"])


def test_botao_da_aba_resultados_abre_o_diagnostico(j, tmp_path):
    _aberto(j, tmp_path)
    assert "Diagnóstico" in j._acoes_cm and j._acoes_cm["Diagnóstico"] is j.ac_diagnostico
    j._acoes_cm["Diagnóstico"].trigger()
    d = j.dlg_diagnostico
    assert d.isVisible() and d.diag and not d.diag["ok"]
    txt = d.txt.toPlainText()
    assert "NÃO ATENDE" in txt and "Onde a estrutura falha e o que fazer" in txt and "trocar S por W" in txt
    assert d.tab.rowCount() == len(d.diag["falhas"]) >= 2
    assert d.tab.item(0, 2).text().count(",") == 1                   # razão com vírgula
    # clique numa linha de barra: seleciona na vista 3D e libera os detalhes da verificação
    lin = next(k for k, x in enumerate(d.diag["falhas"]) if x["tipo"] == "barra")
    d.tab.setCurrentCell(lin, 0)
    assert j.barra_sel == d.diag["falhas"][lin]["barra"] and d.bt_det.isEnabled()
    det = d.detalhes()
    assert det is j.dlg_detalhes and det.isVisible()
    det.close()
    d.bt_copiar.click()
    assert "RESUMO" in QApplication.clipboard().text()
    assert any("Diagnóstico: A estrutura NÃO ATENDE" in ln for ln in j.txt_log.toPlainText().splitlines())
    # texto sem corte no rótulo de cima
    d.resize(1000, 760)
    QApplication.processEvents()
    for w in d.findChildren(QLabel):
        if w.text() and w.isVisible():
            fm = QFontMetrics(w.font())
            assert fm.boundingRect(0, 0, w.width(), 10000, 0x1000, w.text()).height() <= w.height() + 1, w.text()
    # abrir de novo reaproveita a janela e atualiza
    assert JD.abrir_diagnostico(j) is d
    d.close()


def test_estrutura_que_atende_sem_tabela(j, tmp_path):
    j._carregar(_balanco(tmp_path, P=-500.0))
    j.aisc = j.proj.verificar_aisc("1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C1"])
    d = JD.abrir_diagnostico(j)
    assert d.diag["ok"] and "ATENDE" in d.txt.toPlainText() and not d.tab.isVisibleTo(d)
    assert not d.bt_det.isEnabled()
    d.close()


def test_sem_analise_avisa(j, monkeypatch):
    avisos = []
    monkeypatch.setattr(JD.QMessageBox, "information", lambda *a: avisos.append(a[2]))
    assert JD.abrir_diagnostico(j) is None
    assert avisos and "Rode a análise" in avisos[0]


def test_log_depois_de_verificar_aponta_o_diagnostico(j, tmp_path):
    _aberto(j, tmp_path)
    j._verificou(j.aisc)
    assert "botão Diagnóstico" in j.txt_log.toPlainText()
