"""Rodada 40 de tempo: largura pelo conteúdo da tabela de resultados (interface/tabela_largura) igual à do
QTableView::sizeHintForColumn do Qt — mesmas linhas examinadas (visíveis, depois alternando acima/abaixo, até
resizeContentsPrecision), linhas ocultas, ordenação, rolagem, casas das Opções do gráfico, idioma — e mais rápida."""
from __future__ import annotations

import math
import os
import random
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication, QTableView  # noqa: E402

from interface.resultados_painel import COL_BARRAS  # noqa: E402
from interface.tabela_largura import linhas_amostra  # noqa: E402
from interface.tabela_resultados import TabelaResultados  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _linhas(n: int, semente: int = 1) -> list:
    rnd = random.Random(semente)
    esp = [0.0, -0.0, float("nan"), float("inf"), -1e-9, 123456789.0, "", "–", "W310X52 longo", 7]
    out = []
    for i in range(n):
        lin = [i + 1, rnd.choice(["W310X52", "Pipe65XS", "L 2 x 1/8"]), rnd.uniform(0, 9000), "", "x" * rnd.randint(0, 9)]
        lin += [rnd.choice(esp) if rnd.random() < 0.05 else rnd.uniform(-10 ** rnd.randint(0, 5), 10 ** rnd.randint(0, 5))
                for _ in range(6)]
        lin.append(rnd.uniform(0, 1.3))
        out.append(lin)
    return out


def _qt(t) -> list[int]:
    return [QTableView.sizeHintForColumn(t, c) for c in range(t.columnCount())]


def _nova(t) -> list[int]:
    return [t.sizeHintForColumn(c) for c in range(t.columnCount())]


@pytest.mark.parametrize("n", [0, 1, 37, 1500])
def test_igual_ao_qt_escondida(app, n):
    t = TabelaResultados(COL_BARRAS)
    t.preencher(_linhas(n))
    assert _nova(t) == _qt(t)


def test_igual_ao_qt_visivel_rolada_oculta_ordenada(app):
    t = TabelaResultados(COL_BARRAS)
    t.resize(700, 300)
    t.show()
    t.preencher(_linhas(3000, 7))
    assert _nova(t) == _qt(t)
    t.verticalScrollBar().setValue(t.verticalScrollBar().maximum() // 2)   # visíveis no meio: alterna acima/abaixo
    app.processEvents()
    assert _nova(t) == _qt(t)
    t.horizontalHeader().setResizeContentsPrecision(40)
    assert _nova(t) == _qt(t)
    for r in range(1400, 1500, 3):
        t.setRowHidden(r, True)
    t.verticalHeader().moveSection(5, 1490)
    assert _nova(t) == _qt(t)
    t.horizontalHeader().setResizeContentsPrecision(-1)                    # todas as linhas
    assert _nova(t) == _qt(t)
    t.horizontalHeader().setResizeContentsPrecision(0)                     # só as visíveis
    assert _nova(t) == _qt(t)
    t.sortByColumn(6, t.horizontalHeader().sortIndicatorOrder())
    assert _nova(t) == _qt(t)
    t.close()


@pytest.mark.parametrize("decimais,cientifico,idioma", [(2, False, "pt"), (0, False, "en"), (4, True, "es")])
def test_igual_ao_qt_com_opcoes_e_idioma(app, decimais, cientifico, idioma):
    from nucleo import idioma as I
    from nucleo.grafico import OpcoesGrafico
    antes = I.atual()
    I.definir(idioma)
    try:
        t = TabelaResultados(COL_BARRAS)
        t.opc = OpcoesGrafico(decimais=decimais, cientifico=cientifico)
        t.preencher(_linhas(1200, 3))
        assert _nova(t) == _qt(t)
    finally:
        I.definir(antes)


def test_amostra_como_o_qt_sem_mover(app):
    t = TabelaResultados(COL_BARRAS)
    t.preencher(_linhas(2500))
    assert linhas_amostra(t) == list(range(1000))


def test_texto_nao_cortado_depois_do_ajuste(app):
    """A coluna ajustada cabe o texto mais largo das linhas examinadas (nada cortado)."""
    from PySide6.QtGui import QFontMetrics
    t = TabelaResultados(COL_BARRAS)
    t.preencher(_linhas(800, 5))
    fm = QFontMetrics(t.font())
    d = t.itemDelegate()
    from PySide6.QtCore import QLocale
    for c in range(t.columnCount()):
        maior = max(fm.horizontalAdvance(d.displayText(t.modelo.valor(r, c), QLocale())) for r in range(800))
        assert t.columnWidth(c) >= min(maior, t._largura_max) or t.columnWidth(c) == t._largura_max


def test_mais_rapido_que_o_qt(app):
    t = TabelaResultados(COL_BARRAS)
    t.preencher(_linhas(3000, 9))
    melhor_qt = melhor_novo = math.inf
    for _ in range(3):
        t0 = time.perf_counter()
        _qt(t)
        melhor_qt = min(melhor_qt, time.perf_counter() - t0)
        t0 = time.perf_counter()
        _nova(t)
        melhor_novo = min(melhor_novo, time.perf_counter() - t0)
    assert melhor_novo < 0.8 * melhor_qt, (melhor_novo, melhor_qt)


def _editor(n: int, semente: int = 2):
    from interface.editor_abas.tabela_modelo import TabelaModelo
    from interface.editor_abas.util import ComboAdiado
    rnd = random.Random(semente)
    t = TabelaModelo(["Barra", "Nó I", "Seção", "Rótula", "X (mm)"], formatos={4: lambda v: f"{v:.1f}"})
    t.preencher([[str(i + 1), rnd.randint(1, 99999), rnd.choice(["W310X52", "TUBO 1-1/2 longo", ""]),
                  ComboAdiado(["Nenhuma", "M2 e M3"], rnd.choice(["Nenhuma", "M2 e M3"])), rnd.uniform(-1e5, 1e5)]
                 for i in range(n)])
    return t


@pytest.mark.parametrize("n", [0, 3, 2500])
def test_editor_igual_ao_qt(app, n):
    """Tabela do editor (r40): sem caixas, a conta própria; com caixas nas células (tabela pequena), a do Qt."""
    t = _editor(n)
    assert t._com_widgets == (0 < n <= 200)
    assert _nova(t) == _qt(t)


def test_editor_caixa_criada_ao_entrar_volta_ao_qt(app):
    t = _editor(1500)
    assert not t._com_widgets and _nova(t) == _qt(t)
    t.setCurrentCell(7, 3)                                  # caixa criada ao entrar na célula
    assert t._com_widgets and _nova(t) == _qt(t)
    t.preencher([["1", 2, "W310X52", "Nenhuma", 1.0]] * 300)   # preencher de novo: sem caixas
    assert not t._com_widgets and _nova(t) == _qt(t)
