"""Aba Nós do editor sobre modelo de dados (rodada 3 de tempo, 17/dez): 17 000 nós eram 85 000 QTableWidgetItem e
51 000 textos formatados ao abrir o modelo grande (~0,5 s); agora o texto sai só da célula mostrada. Conferido
contra o texto da tabela antiga (fmt(x, 1)) em todas as linhas, e por contagem de caixas."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtWidgets import QComboBox  # noqa: E402

from nucleo.modelador import escrever_s2k  # noqa: E402
from testes.test_tempo_abrir_grande import _grande  # noqa: E402


@pytest.fixture()
def j():
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    yield j
    j.modificado = False
    j.close()


def _textos_antigos(m):
    """O que a aba Nós antiga (QTableWidget) escrevia em cada linha."""
    from interface.editor_abas.util import fmt
    from nucleo import modelador as M
    out = []
    for n, p in sorted(m.juntas.items()):
        r = tuple(m.restricoes.get(n, (False,) * 6))
        nome = next((k for k, v in M.APOIOS.items() if v == r), None)
        if nome is None:
            nome = "Restrito: " + " ".join(g for g, x in zip(("U1", "U2", "U3", "R1", "R2", "R3"), r) if x)
        out.append([str(n), fmt(p[0], 1), fmt(p[1], 1), fmt(p[2], 1), nome])
    return out


def test_aba_nos_mesmo_texto_e_sem_caixas(j, tmp_path):
    from interface.editor_abas.tabela_modelo import TabelaModelo
    j.abrir(str(_grande(tmp_path, 50)))
    j.show()
    j.mostrar_aba("Nós")
    t = j.editor.t_nos
    assert isinstance(t, TabelaModelo) and t.rowCount() == len(j.proj.sap.juntas)
    assert sum(isinstance(t.cellWidget(i, 4), QComboBox) for i in range(t.rowCount())) == 0   # caixas adiadas
    novo = [[t.texto(i, k) for k in range(5)] for i in range(t.rowCount())]
    assert novo == _textos_antigos(j.proj.sap)


def test_editar_no_e_apoio_modelo_pequeno(j, tmp_path):
    from testes.modelos_grandes import portico
    j.abrir(str(escrever_s2k(portico(), tmp_path / "p.$2k")))
    t, m = j.editor.t_nos, j.proj.sap
    assert [[t.texto(i, k) for k in range(5)] for i in range(t.rowCount())] == _textos_antigos(m)
    n = int(t.texto(1, 0))
    assert t.cellWidget(1, 4) is None                              # só consulta (22/dez): sem caixa na tabela
    t.doubleClicked.emit(t.model().index(1, 0))                    # duplo clique: painel Nós à esquerda
    p = j.editor.paineis["Nós"]
    p.campos["z"].setValue(1234.5)                                 # Z do 2º nó
    p.campos["apoio"].setCurrentIndex(p.campos["apoio"].findData("Engaste"))
    assert j.editor.aplicar_edicao()
    assert m.juntas[n][2] == pytest.approx(1234.5) and all(m.restricoes[n])
    assert t.texto(1, 3) == "1234,5"
