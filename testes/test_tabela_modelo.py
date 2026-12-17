"""Tabela do editor sobre modelo de dados (17/dez, rodada 2 de tempo): as cargas ficam como números crus e o texto
só é formatado para a célula que aparece. Conferido por contagem (formatações, itens), não por segundos, e contra a
formatação antiga (texto de todas as células na hora)."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtWidgets import QComboBox, QTableWidgetItem  # noqa: E402

from interface.editor_abas.tabela_modelo import TabelaModelo  # noqa: E402
from interface.editor_abas.util import LIMITE_COMBOS, ComboAdiado, fmt  # noqa: E402


@pytest.fixture(autouse=True)
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _tabela(n, contador):
    def kn(v):
        contador.append(v)
        return fmt(v / 1e3)
    t = TabelaModelo(["Padrão", "Nó", "Fz (kN)"], formatos={2: kn})
    t.preencher([[ComboAdiado(["DEAD", "LIVE"], "LIVE"), k, -1000.0 * k] for k in range(n)])
    return t


def test_formata_so_o_que_aparece():
    n = 20000
    feitos = []
    t = _tabela(n, feitos)
    t.resize(600, 300)
    t.show()
    QtWidgets.QApplication.processEvents()
    assert t.rowCount() == n
    assert len(feitos) < n // 10                                # antigo: n textos formatados ao preencher
    assert t.texto(n - 1, 2) == fmt(-(n - 1) * 1.0)             # pedido explícito formata na hora
    t.close()


def test_mesmo_texto_que_a_tabela_antiga():
    """Texto de cada célula = o que a Tabela (QTableWidget) mostrava: fmt do valor convertido."""
    t = _tabela(50, [])
    for k in range(50):
        assert t.texto(k, 0) == "LIVE" and t.texto(k, 1) == str(k) and t.texto(k, 2) == fmt(-1000.0 * k / 1e3)


def test_caixas_adiadas_em_tabela_grande():
    t = _tabela(LIMITE_COMBOS + 1, [])
    assert t.cellWidget(0, 0) is None and t.cellWidget(LIMITE_COMBOS, 0) is None
    t.setCurrentCell(7, 0)
    assert isinstance(t.cellWidget(7, 0), QComboBox) and t.texto(7, 0) == "LIVE"
    assert t.cellWidget(8, 0) is None
    p = _tabela(5, [])                                          # pequena: caixas na hora (como a Tabela)
    assert all(isinstance(p.cellWidget(i, 0), QComboBox) for i in range(5))


def test_editar_remover_e_sinais():
    t = _tabela(LIMITE_COMBOS + 10, [])
    mud = []
    t.cellChanged.connect(lambda i, j: mud.append((i, j)))
    t.item(3, 2).setText("-7")
    assert mud == [(3, 2)] and t.texto(3, 2) == "-7"
    t.setItem(4, 1, QTableWidgetItem("99"))
    assert t.texto(4, 1) == "99" and mud[-1] == (4, 1)
    t.setCurrentCell(6, 0)
    t.removeRow(5)
    assert t.rowCount() == LIMITE_COMBOS + 9
    assert isinstance(t.cellWidget(5, 0), QComboBox)            # a caixa da antiga linha 6 desce junto
    t.setCurrentCell(9, 0)                                      # adiada da antiga linha 10, já renumerada
    assert t.texto(9, 1) == "10"
    assert t.horizontalHeaderItem(2).text() == "Fz (kN)"
    t.selectRow(2)
    assert t.linhas_selecionadas() == [2]
