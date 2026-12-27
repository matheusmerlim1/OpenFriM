"""Rodada 48: a largura própria das tabelas (interface/tabela_largura, r40) pedia delegado.displayText e dava
AttributeError (ERROR na suíte, test_ir_para_correcao) quando o delegado da tabela não era um QStyledItemDelegate —
itemDelegate() é None depois que o delegado foi destruído (a tabela ainda pede a largura no fechamento) e um
delegado próprio pode não ter displayText. Agora: sem delegado, −1 (o cabeçalho decide; o QTableView do Qt,
nesse caso, lê memória solta e derruba o programa); delegado próprio, a largura do Qt."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QCoreApplication, QEvent, QSize  # noqa: E402
from PySide6.QtWidgets import QAbstractItemDelegate, QApplication, QStyledItemDelegate, QTableView  # noqa: E402

from interface.resultados_painel import COL_BARRAS  # noqa: E402
from interface.tabela_largura import largura_coluna  # noqa: E402
from interface.tabela_resultados import TabelaResultados  # noqa: E402
from testes.test_tempo_tabela_largura import _editor, _linhas  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


class _SemTexto(QAbstractItemDelegate):
    """Delegado próprio sem displayText (só sizeHint/paint)."""

    def paint(self, *a):
        pass

    def sizeHint(self, opc, ix):  # noqa: N802 — nome do Qt
        return QSize(37 + ix.column(), 10)


def _qt(t):
    return [QTableView.sizeHintForColumn(t, c) for c in range(t.columnCount())]


def _tabelas():
    t = TabelaResultados(COL_BARRAS)
    t.preencher(_linhas(300, 4))
    return [t, _editor(400)]


def test_delegado_destruido_sem_erro(app):
    for t in _tabelas():
        d = QStyledItemDelegate()
        t.setItemDelegate(d)
        d.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        assert t.itemDelegate() is None
        assert [t.sizeHintForColumn(c) for c in range(t.columnCount())] == [-1] * t.columnCount()
        t.resizeColumnsToContents()                     # fica a largura do cabeçalho (o do Qt aqui cai)
        assert all(t.columnWidth(c) >= t.horizontalHeader().sectionSizeHint(c) for c in range(t.columnCount()))


def test_delegado_sem_display_text_usa_a_do_qt(app):
    for t in _tabelas():
        d = _SemTexto(t)
        t.setItemDelegate(d)
        assert [t.sizeHintForColumn(c) for c in range(t.columnCount())] == _qt(t)
        t.resizeColumnsToContents()                     # o caminho do ajuste também não quebra


def test_delegado_normal_continua_na_conta_propria(app):
    t = _tabelas()[0]
    assert largura_coluna(t, 2, t.modelo.valor) == QTableView.sizeHintForColumn(t, 2)
