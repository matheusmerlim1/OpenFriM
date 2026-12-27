"""Print da janela sem mostrá-la (`OpenFriM.exe modelo.$2k --print saída.png`): no modelo grande as abas pesadas do
editor ficam para quando aparecem (isVisible); o print não mostra a janela e a aba Nós saía vazia (17/dez). O print
preenche só a aba atual — as outras continuam adiadas (contagem, não segundos)."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from testes.test_tempo_abrir_grande import _grande  # noqa: E402


@pytest.fixture()
def j():
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    yield j
    j.modificado = False
    j.close()


def test_print_preenche_a_aba_atual(j, tmp_path):
    j.abrir(str(_grande(tmp_path)))
    for _ in range(3):                         # r53: eventos adiados da abertura antes do estado de partida
        QtWidgets.QApplication.processEvents()
    ed = j.editor
    ed.abas.setCurrentIndex(0)
    assert ed.abas.tabText(0) == "Nós" and "Nós" in ed._pendentes and ed.t_nos.rowCount() == 0, (
        sorted(ed._pendentes), ed.t_nos.rowCount(), ed.isVisible())
    saida = tmp_path / "janela.png"
    assert j.print_janela(str(saida)) == str(saida) and saida.exists()
    assert "Nós" not in ed._pendentes and ed.t_nos.rowCount() == len(j.proj.sap.juntas), (
        sorted(ed._pendentes), ed.t_nos.rowCount(), ed.isVisibleTo(j))
    assert {"Barras", "Cargas"} <= set(ed._pendentes), sorted(ed._pendentes)   # só a aba que sai no print


def test_imprimir_linha_de_comando(tmp_path):
    """O mesmo caminho do exe (`_imprimir`): a aba Nós do print não fica vazia."""
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface import app
    criadas = []
    orig = app.Janela

    class Espia(orig):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            criadas.append(self)
    app.Janela = Espia
    try:
        arq = _grande(tmp_path, 500)
        app._imprimir([str(arq)], {}, False, str(tmp_path / "p.png"))
    finally:
        app.Janela = orig
    j = criadas[0]
    try:
        ed = j.editor
        atual = ed.abas.tabText(ed.abas.currentIndex())
        assert atual not in ed._pendentes, (atual, sorted(ed._pendentes), ed.isVisibleTo(j))
        if atual == "Nós":
            assert ed.t_nos.rowCount() == len(j.proj.sap.juntas)
    finally:
        j.modificado = False
        j.close()
