"""Botão "Lista de material" (aba 7, logo ao lado do Relatório — 25/dez): corpo = janela não modal com a lista
(ordenável, Copiar, Exportar para Excel/CSV); seta = Mostrar lista de material e Exportar para Excel… (salva sem abrir
a janela). Funciona sem análise. Em inglês/espanhol nada em português na janela."""
import os
import re

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from testes.test_lista_material import _portico  # noqa: E402

PT = ("Lista de material", "Quantidade", "Especificação", "Título", "Comprimento", "Massa", "Pilar", "Viga",
      "Chapa", "Juntar", "Copiar", "Exportar para", "Fechar", "peça", "pintura")


IGUAL_ES = ("Pilar", "Viga", "Copiar", "Título", "pintura")              # iguais em espanhol


@pytest.fixture()
def j(tmp_path):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.projeto import Projeto
    w = Janela(fora_da_tela=True)
    pr = Projeto.novo(tmp_path)
    pr.sap, _, _ = _portico()
    w._carregar(pr)
    yield w
    d = getattr(w, "_dlg_lista_material", None)
    if d is not None:
        d.close()
    w.modificado = False
    w.close()


def test_botao_logo_ao_lado_do_relatorio_com_menu(j):
    pag = j.cm.paginas["7 Resultados"]
    nomes = list(pag.botoes)
    assert nomes.index("Lista de material") == nomes.index("Relatório") + 1
    b = pag.botoes["Lista de material"]
    assert b.menu() is not None
    assert [a.text() for a in b.menu().actions()] == ["Mostrar lista de material",
                                                      "Exportar lista de material para Excel…"]
    assert "Lista de material" in j._acoes_cm                     # Procurar comando e Personalizar atalhos
    from interface import dica_animada as DA
    assert DA.chave_de(b) == "lista_material"


def test_janela_sem_analise_ordenavel_e_copia(j):
    assert not j.proj.rodadas
    j.cm.paginas["7 Resultados"].botoes["Lista de material"].defaultAction().trigger()
    d = j._dlg_lista_material
    assert d.isVisible() and not d.isModal()
    t = d.tabelas[0]
    assert t.isSortingEnabled() and t.rowCount() == 5                  # 4 itens + total
    cols = [t.horizontalHeaderItem(c).text() for c in range(t.columnCount())]
    assert cols[:4] == ["Item", "Quantidade", "Especificação", "Título"]
    assert t.item(0, 3).text() == "Pilar I200" and t.item(0, 4).text() == "3000,0"
    assert "kg" in d.lb.text()
    txt = d.copiar()
    assert txt.splitlines()[0].startswith("Item\tQuantidade") and len(txt.splitlines()) == 6
    assert QtWidgets.QApplication.clipboard().text() == txt
    d.ck_juntar.setChecked(False)                                     # viga em 2 trechos: 2 peças de 2 m
    assert any(t.item(r, 3).text() == "Viga I200" and t.item(r, 1).text() == "2" for r in range(t.rowCount()))
    from interface.janela import lista_material as JL
    assert JL.mostrar(j) is d                                        # 2º clique: a mesma janela, refeita


def test_exporta_xlsx_e_csv(j, tmp_path):
    from openpyxl import load_workbook
    from interface.janela import lista_material as JL
    d = JL.mostrar(j)
    x = d.exportar_excel(str(tmp_path / "a.xlsx"))
    wb = load_workbook(x)
    assert len(wb.sheetnames) == 2
    ws = wb[wb.sheetnames[0]]
    assert [c.value for c in ws[2]][:4] == ["Item", "Quantidade", "Especificação", "Título"]
    c = d.exportar_csv(str(tmp_path / "a.csv"))
    linhas = c.read_text(encoding="utf-8-sig").splitlines()
    assert linhas[1].startswith("Item;Quantidade") and len(linhas) == 7
    d.close()
    y = JL.exportar_excel(j, str(tmp_path / "direto.xlsx"))          # seta ▾ Exportar: sem abrir a janela
    assert y.exists() and len(load_workbook(y).sheetnames) == 2


def test_modelo_vazio_avisa(tmp_path, monkeypatch):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from interface.janela import lista_material as JL
    from nucleo.projeto import Projeto
    w = Janela(fora_da_tela=True)
    w._carregar(Projeto.novo(tmp_path))
    avisos = []
    monkeypatch.setattr(JL.QMessageBox, "information", lambda *a: avisos.append(a[2]))
    assert JL.mostrar(w) is None and JL.exportar_excel(w, str(tmp_path / "x.xlsx")) is None
    assert len(avisos) == 2
    w.modificado = False
    w.close()


@pytest.mark.parametrize("cod", ["en", "es"])
def test_ingles_espanhol_sem_portugues(j, cod):
    """Com os ganchos do Qt ligados (como o programa em en/es): o que está NA TELA (idioma_qt.exibido)."""
    from interface import idioma_qt
    from interface.idioma_qt import exibido
    from interface.lista_material_ui import JanelaLista
    from nucleo import idioma as I
    velho = os.environ.get("OPENFRIM_IDIOMA")
    os.environ["OPENFRIM_IDIOMA"] = cod
    idioma_qt.iniciar()
    try:
        d = JanelaLista(j, j.proj.sap)
        textos = [exibido(d, "windowTitle"), exibido(d.lb, "text")]
        textos += [exibido(w, "text") for w in (d.ck_juntar, d.bt_copiar, d.bt_excel, d.bt_csv)]
        textos += [exibido(d.abas, "tabText", k) for k in range(2)]
        for t in d.tabelas:
            textos += [exibido(t.horizontalHeaderItem(c), "text") for c in range(t.columnCount())]
            textos += [exibido(t.item(r, c), "text") for r in range(t.rowCount()) for c in (2, 3) if t.item(r, c)]
        junto = " | ".join(textos)
        for pt in PT:
            if cod == "es" and pt in IGUAL_ES:
                continue
            assert not re.search(rf"\b{pt}\b", junto), (cod, pt, junto)
        assert I.decimal() == ("." if cod == "en" else ",")
        assert ("3000.0" if cod == "en" else "3000,0") in exibido(d.tabelas[0].item(0, 4), "text")
        d.close()
    finally:
        os.environ.pop("OPENFRIM_IDIOMA", None)
        if velho:
            os.environ["OPENFRIM_IDIOMA"] = velho
        idioma_qt.desinstalar()
