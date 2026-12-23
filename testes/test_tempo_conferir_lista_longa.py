"""Rodada 11 de tempo (23/dez): Conferir entradas / Verificar modelo com lista longa (andaime de 17 mil barras: 27 mil
itens, ~6 s só para criar os botões e medir as linhas) — botão "Corrigir…" e altura pelo texto só nas linhas que
aparecem e nas que vão aparecendo ao rolar; lista curta como sempre (todas de uma vez)."""
from PySide6.QtWidgets import QApplication

from interface.janela import conferir_entradas as JC
from testes.test_conferir_entradas_ui import _modelo_com_problemas
from testes.test_interface_solidworks import app, j  # noqa: F401


def _itens(n):
    return [{"nivel": "aviso" if k % 3 else "erro", "tipo": "carga", "nos": [], "barras": [],
             "texto": f"item {k} " + "texto longo que quebra em várias linhas " * (k % 4)} for k in range(n)]


def _abrir(j, monkeypatch, n):
    itens = _itens(n)
    monkeypatch.setattr(JC.DialogoConferir, "conferir", lambda self: itens)
    d = JC.abrir_conferir(j)
    QApplication.processEvents()
    return d


def test_lista_longa_so_as_linhas_visiveis(j, tmp_path, monkeypatch):  # noqa: F811
    _modelo_com_problemas(j, tmp_path)
    n = 5000
    d = _abrir(j, monkeypatch, n)
    assert d.tab.rowCount() == n == len(d.itens)
    assert d.tab.item(n - 1, 2).text().startswith(f"item {n - 1}")           # todos os textos estão na tabela
    com = [r for r in range(n) if d.tab.cellWidget(r, 3) is not None]
    assert com and com[0] == 0 and len(com) < 400                              # botões só no começo
    for r in com:                                                              # e cada linha à vista inteira
        assert d.tab.rowHeight(r) >= d.tab.sizeHintForRow(r)
    d.tab.scrollToBottom()
    QApplication.processEvents()
    assert d.tab.cellWidget(n - 1, 3) is not None                              # rolou: botões das que aparecem
    assert d.tab.rowHeight(n - 1) >= d.tab.sizeHintForRow(n - 1)
    assert "Ir para" in d.tab.cellWidget(n - 1, 3).toolTip() or not d.tab.cellWidget(n - 1, 3).isEnabled()
    # de novo com lista curta: todas as linhas com botão (como antes)
    curta = _itens(12)
    monkeypatch.setattr(JC.DialogoConferir, "conferir", lambda self: curta)
    d.atualizar()
    QApplication.processEvents()
    assert d.tab.rowCount() == 12 and all(d.tab.cellWidget(r, 3) is not None for r in range(12))
    d.close()
