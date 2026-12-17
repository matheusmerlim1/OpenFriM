"""Aba Resultados mais rápida (rodada 3 de tempo, 17/dez; andaime de 17 000 barras): tabela sobre modelo de dados
em vez de ~400 000 QTableWidgetItem (troca de combinação 2,2 → 0,7 s), painel não refeito igual (depois de rodar
era preenchido 3× — 6,6 → 1,7 s) e, no modelo grande, preenchido só quando a aba aparece. Conferido contra uma cópia
da tabela antiga (mesmo valor e destaque por célula, mesma ordem) e por contagem de preenchimentos."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QAbstractItemView, QTableWidget, QTableWidgetItem  # noqa: E402

from interface.tabela_resultados import TabelaResultados  # noqa: E402
from nucleo import tubos_soltos as TS  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402
from testes import modelos_grandes as MG  # noqa: E402


class _TabAntiga(QTableWidget):
    """A tabela de antes (resultados_painel._Tab até 17/dez), copiada para comparar."""

    def __init__(self, colunas):
        super().__init__(0, len(colunas))
        self.setHorizontalHeaderLabels(colunas)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSortingEnabled(True)

    def preencher(self, linhas, destaque=None):
        self.setSortingEnabled(False)
        self.setRowCount(len(linhas))
        for i, ln in enumerate(linhas):
            for j, v in enumerate(ln):
                it = QTableWidgetItem()
                if isinstance(v, (int, float, np.floating)) and not isinstance(v, bool):
                    it.setData(Qt.DisplayRole, v if isinstance(v, int) else float(f"{float(v):.6g}"))
                else:
                    it.setText(str(v))
                if destaque and destaque(i, j):
                    it.setForeground(Qt.red)
                self.setItem(i, j, it)
        self.setSortingEnabled(True)


def _celulas(t):
    out = []
    for i in range(t.rowCount()):
        lin = []
        for k in range(t.columnCount()):
            it = t.item(i, k)
            cor = it.data(Qt.ForegroundRole)
            lin.append((it.data(Qt.DisplayRole), cor is not None and cor.color() == Qt.red))
        out.append(lin)
    return out


@pytest.fixture()
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def painel_cheio(app, tmp_path):
    from interface.resultados_painel import PainelResultados
    TS.limpar()
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", MG.andaime_solto(3, 1, 2, 2))
    rod = p.rodar("C1", "1a", "interno")
    aisc = {f: {"razao": 1.5 if f % 3 == 0 else 0.4} for f in p.sap.barras}     # algumas > 1 (vermelho)
    pn = PainelResultados()
    pn.atualizar(p, rod, -1, aisc, "C1")
    return pn


def test_mesmas_celulas_que_a_tabela_antiga(painel_cheio):
    pn = painel_cheio
    for t in (pn.t_nos, pn.t_barras):
        assert isinstance(t, TabelaResultados) and t.rowCount() > 0
        lin = [list(r) for r in t.modelo.linhas]
        velha = _TabAntiga(t.modelo.colunas)
        velha.preencher(lin, t.modelo.destaque)
        assert _celulas(t) == _celulas(velha)               # valor (int/float 6g/texto), destaque, ordem decrescente
    assert any(v for ln in _celulas(pn.t_barras) for _, v in ln)


def test_ordenar_por_coluna_numerica(painel_cheio):
    t = painel_cheio.t_barras
    k = t.modelo.colunas.index("P (kN)")
    t.sortByColumn(k, Qt.AscendingOrder)
    col = [t.item(i, k).data(Qt.DisplayRole) for i in range(t.rowCount())]
    assert col == sorted(col)
    f = t.item(0, 0).data(Qt.DisplayRole)                    # linha da tela → barra certa (clique)
    assert t.item(0, k).data(Qt.DisplayRole) == min(col) and isinstance(f, int)


def test_rodar_preenche_o_painel_uma_vez(app, tmp_path, monkeypatch):
    from testes.test_simulacoes import analisar
    from interface.app import Janela
    n = {"barras": 0}
    orig = TabelaResultados.preencher

    def conta(self, *a, **k):
        if self.modelo.colunas and self.modelo.colunas[0] == "Barra":
            n["barras"] += 1
        return orig(self, *a, **k)
    monkeypatch.setattr(TabelaResultados, "preencher", conta)
    j = Janela(fora_da_tela=True)
    try:
        j.novo("galpao")
        n["barras"] = 0
        analisar(j, [next(iter(j.proj.sap.combos))])
        assert n["barras"] == 1                              # antes: 3 (troca de combinação, rodada, aba Resultados)
        assert j.res_painel.t_barras.rowCount() == len(j.proj.sap.barras)
        j.res_painel.ck_carregadas.setChecked(True)           # filtro muda a chave: refaz
        assert n["barras"] == 2
    finally:
        j.modificado = False
        j.close()


def test_modelo_grande_preenche_ao_mostrar(app, tmp_path, monkeypatch):
    from interface import editor
    from interface.resultados_painel import PainelResultados
    TS.limpar()
    m = MG.andaime_solto(3, 1, 2, 1)
    monkeypatch.setattr(editor, "LINHAS_GRANDE", 100)       # "grande" para o teste
    assert editor.linhas_modelo(m) > editor.LINHAS_GRANDE
    p = Projeto(tmp_path / "g.$2k", tmp_path / "t", m)
    rod = p.rodar(next(iter(p.combos)), "1a", "interno")
    pn = PainelResultados()                                  # fora da tela
    pn.atualizar(p, rod, -1, None, "x")
    assert pn._pendente and pn.t_barras.rowCount() == 0
    pn.show()
    QtWidgets.QApplication.processEvents()
    assert not pn._pendente and pn.t_barras.rowCount() == len(m.barras)
    pn.close()
